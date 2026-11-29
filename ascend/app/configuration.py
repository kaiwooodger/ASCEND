"""Configuration reconciliation and ordered dependency invalidation.

TPS DVH identity gates and managed auxiliary sources remain authoritative. This
module changes application state only; scientific calculations belong to services.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pydicom

from ascend.app.case_management import bindings_from_roles as _bindings_from_roles
from ascend.app.contracts import Invalidate, LogEvent
from ascend.dicom.roi import resolve_name
from ascend.models.case import ASCENDCase
from ascend.models.config import CaseConfiguration
from ascend.validation.dvh_eligibility import (
    DVH_ELIGIBILITY_SCHEMA_VERSION,
    imported_reference_records,
    load_and_bind_dvh_rois,
    verified_identity_keys,
)
from ascend.validation.provenance import canonical_hash
from ascend.workflow.preferences import endpoint_suggestions_from_import, merge_endpoint_suggestions


def _identity_is_verified(value: dict[str, Any], allowed: set[tuple[str, int]]) -> bool:
    """Test the immutable UID/ROI-number pair against the imported DVH eligibility set."""
    return (
        str(value.get("rtstruct_sop_instance_uid", "")),
        int(value.get("roi_number", -1)),
    ) in allowed



def _synchronise_dvh_scope(case: ASCENDCase, configuration: CaseConfiguration, structure: Any) -> None:
    """Make imported TPS DVHs the sole authority for selectable ROI identities."""
    source = configuration.tps_metrics_csv
    if not source:
        configuration.dvh_verified_rois = []
        configuration.layer1_rasterisation_rois = []
        return
    reference = Path(source).expanduser()
    if not reference.exists():
        raise ValueError(f"TPS_DVH_NOT_FOUND: configured TPS DVH reference does not exist: {reference}")
    plan_label = None
    plan_path = case.selected_objects.get("rtplan")
    if isinstance(plan_path, str) and plan_path:
        plan = pydicom.dcmread(plan_path, stop_before_pixels=True)
        plan_label = str(getattr(plan, "RTPlanLabel", "")) or None
    imported, verified = load_and_bind_dvh_rois(
        reference,
        structure,
        structure_roles=configuration.structure_roles,
        expected_patient_id=case.case_id,
        expected_plan=plan_label,
    )
    configuration.dvh_verified_rois = verified
    allowed = verified_identity_keys(verified)
    evidence_by_identity = {
        (str(item["rtstruct_sop_instance_uid"]), int(item["roi_number"])): item
        for item in verified
    }
    configuration.layer1_rasterisation_rois = [
        {
            "rtstruct_sop_instance_uid": item["rtstruct_sop_instance_uid"],
            "roi_number": item["roi_number"],
        }
        for item in verified
    ]

    filtered_roles: dict[str, str | list[str]] = {}
    filtered_bindings: dict[str, dict[str, Any] | list[dict[str, Any]]] = {}
    for role, binding in configuration.structure_bindings.items():
        if isinstance(binding, list):
            retained = [dict(item) for item in binding if _identity_is_verified(item, allowed)]
            if retained:
                filtered_bindings[role] = retained
                filtered_roles[role] = [
                    str(evidence_by_identity[
                        (str(item["rtstruct_sop_instance_uid"]), int(item["roi_number"]))
                    ]["display_name"])
                    for item in retained
                ]
        elif _identity_is_verified(binding, allowed):
            filtered_bindings[role] = dict(binding)
            filtered_roles[role] = str(evidence_by_identity[
                (str(binding["rtstruct_sop_instance_uid"]), int(binding["roi_number"]))
            ]["display_name"])
    configuration.structure_roles = filtered_roles
    configuration.structure_bindings = filtered_bindings
    configuration.validation_structures = [
        dict(item) for item in configuration.validation_structures if _identity_is_verified(item, allowed)
    ]
    configuration.layer21_oar_geometry_rois = [
        dict(item) for item in configuration.layer21_oar_geometry_rois if _identity_is_verified(item, allowed)
    ]
    configuration.layer31c_oar_rois = [
        dict(item) for item in configuration.layer31c_oar_rois if _identity_is_verified(item, allowed)
    ]
    configuration.layer31_roi_parameters = [
        dict(item) for item in configuration.layer31_roi_parameters
        if isinstance(item.get("roi_identity"), dict) and _identity_is_verified(item["roi_identity"], allowed)
    ]
    suggestions, endpoint_summary = endpoint_suggestions_from_import(imported)
    retained_endpoints = [
        dict(item) for item in configuration.protocol_native_endpoints
        if item.get("source") != "eclipse_reference_auto_fill"
    ]
    configuration.protocol_native_endpoints = merge_endpoint_suggestions(retained_endpoints, suggestions)
    configuration.eclipse_endpoint_prefill = {
        **endpoint_summary,
        "dvh_eligibility_schema_version": DVH_ELIGIBILITY_SCHEMA_VERSION,
        "verified_roi_count": len(verified),
        "verified_rois": [dict(item) for item in verified],
        "supplied_records": imported_reference_records(imported),
        "supplied_record_count": len(imported.get("records", [])),
        "issues": list(imported.get("issues", [])),
        "added_endpoint_count": len(configuration.protocol_native_endpoints) - len(retained_endpoints),
    }



def apply_configuration(
    case: ASCENDCase, configuration: CaseConfiguration,
    invalidate: Invalidate, log: LogEvent,
) -> None:
    """Validate, invalidate and persist a staged configuration in the established order.

    Managed component sources override stale GUI rows. Invalid input raises before
    replacing the active configuration. Callbacks preserve controller logging and
    invalidation; case.save retains its existing I/O and failure semantics.
    """
    prepare_configuration(case, configuration)
    old = case.configuration.to_dict()
    new = configuration.to_dict()
    invalidate_configuration_changes(case, old, new, invalidate)
    case.configuration = configuration
    case.configuration_hash = canonical_hash(new)
    log("configuration_saved", "INFO", "configuration", f"Configuration hash {case.configuration_hash}")
    case.save()



def prepare_configuration(case: ASCENDCase, configuration: CaseConfiguration) -> None:
    """Reconcile managed sources, migrate identities and validate staged inputs.

    The staged configuration is mutated; active case configuration is not replaced.
    TPS references remain the sole authority for eligible ROI identities.
    """
    for managed in case.auxiliary_component_doses:
        component_id = str(managed.get("component_id") or "")
        canonical_component = next(
            (item for item in case.configuration.treatment_components
             if str(item.get("component_id")) == component_id),
            None,
        )
        if canonical_component is None:
            continue
        configuration.treatment_components = [
            item for item in configuration.treatment_components
            if str(item.get("component_id")) != component_id
        ] + [dict(canonical_component)]
        configuration.layer31_component_sources = [
            item for item in configuration.layer31_component_sources
            if str(item.get("component_id")) != component_id
        ] + [{
            "component_id": component_id,
            "fraction_dose_model": "identical_fractions",
            "component_dose_result_path": managed["result_path"],
            "fraction_count": managed["fraction_count"],
            "dose_representation": managed["dose_representation"],
            "managed_source": True,
        }]
    if case.auxiliary_component_doses and case.layer1.result_path:
        primary_id = str(case.configuration.selected_treatment_component_id or "")
        primary = next(
            (item for item in case.configuration.treatment_components
             if str(item.get("component_id")) == primary_id),
            None,
        )
        if primary is not None:
            configuration.layer31_component_sources = [{
                "component_id": primary_id,
                "fraction_dose_model": "identical_fractions",
                "layer1_result_path": case.layer1.result_path,
                "fraction_count": primary.get("fraction_count"),
                "dose_representation": "cumulative_course_total",
                "managed_source": True,
            }, *[
                item for item in configuration.layer31_component_sources
                if str(item.get("component_id")) != primary_id
            ]]
    rtstruct = case.selected_objects.get("rtstruct")
    if configuration.structure_roles and not configuration.structure_bindings and rtstruct:
        configuration.structure_bindings = _bindings_from_roles(str(rtstruct), configuration.structure_roles)
    if rtstruct:
        dataset = pydicom.dcmread(str(rtstruct), stop_before_pixels=True)
        configuration.validation_structures = [
            resolve_name(dataset, item) if isinstance(item, str) else item
            for item in configuration.validation_structures
        ]
        # One-time compatibility migration for pre-1.6.5 cases.  The
        # legacy overloaded field never reaches a scientific service.
        if (
            configuration.oar_structures
            and not configuration.layer1_rasterisation_rois
            and not configuration.layer21_oar_geometry_rois
            and not configuration.layer31c_oar_rois
        ):
            migrated: list[tuple[dict[str, Any], dict[str, Any]]] = []
            for item in configuration.oar_structures:
                identity = item.get("roi_identity")
                if not isinstance(identity, dict):
                    identity = resolve_name(dataset, str(item.get("name") or item.get("display_name")))
                migrated.append((item, dict(identity)))
            configuration.layer1_rasterisation_rois = [identity for _item, identity in migrated]
            configuration.layer21_oar_geometry_rois = [
                {**identity, "classification": item.get("classification")}
                for item, identity in migrated
            ]
            # A legacy name-only entry is intentionally not promoted into
            # 3.1C.  Analytical inclusion must be chosen from Layer 1.
            configuration.layer31c_oar_rois = [
                identity for item, identity in migrated
                if isinstance(item.get("roi_identity"), dict)
                and item.get("classification") != "internal_target_structure"
            ]
        _synchronise_dvh_scope(case, configuration, dataset)
    elif configuration.tps_metrics_csv:
        raise ValueError(
            "TPS_DVH_RTSTRUCT_REQUIRED: select an RTSTRUCT before importing and binding TPS DVH structures."
        )
    configuration.validate()


def invalidate_configuration_changes(
    case: ASCENDCase, old: dict[str, Any], new: dict[str, Any], invalidate: Invalidate,
) -> None:
    """Apply dependency-specific invalidation in the original sequence.

    TCP changes mark its stored sub-branch stale before downstream invalidation.
    Repeated callbacks are intentional: their order preserves the existing
    final stale reason when several configuration groups change together.
    """
    # Dependency-specific invalidation preserves unaffected evidence while
    # preventing any result from surviving a changed scientific input.
    if any(old.get(key) != new.get(key) for key in ("structure_bindings", "validation_structures")):
        invalidate(["layer1", "layer2_1", "layer2_2", "layer3_1", "layer3_2"], "canonical structure mapping changed")
    if any(old.get(key) != new.get(key) for key in ("tps_metrics_csv", "dvh_verified_rois")):
        invalidate(["layer1"], "TPS DVH validation reference changed")
    if old.get("layer1_rasterisation_rois") != new.get("layer1_rasterisation_rois"):
        invalidate(
            ["layer1", "layer2_1", "layer2_2", "layer3_1", "layer3_2"],
            "Layer 1 rasterisation ROI configuration changed",
        )
    if old.get("layer21_oar_geometry_rois") != new.get("layer21_oar_geometry_rois"):
        invalidate(["layer2_1"], "Layer 2.1 OAR geometry selection changed")
    if old.get("layer31c_oar_rois") != new.get("layer31c_oar_rois"):
        invalidate(["layer3_1", "layer3_2"], "Layer 3.1C analytical OAR selection changed")
    if old.get("layer32_enabled") != new.get("layer32_enabled"):
        invalidate(["layer3_2"], "Layer 3.2 enable state changed")
    elif any(old.get(key) != new.get(key) for key in (
        "layer32_parameters", "layer32_alpha_beta_mode",
        "layer32_alpha_beta_sensitivity_mode", "layer32_alpha_beta_sensitivity",
    )):
        invalidate(["layer3_2"], "Layer 3.2 model parameters changed")
    if any(old.get(key) != new.get(key) for key in (
        "treatment_approach", "treatment_delivery_mode", "dose_context", "prescription_context",
        "treatment_components", "selected_treatment_component_id", "valley_includes_cert_background",
    )):
        invalidate(["layer2_1", "layer2_2", "layer3_1", "layer3_2"], "treatment context changed")
    if old.get("prescriptions") != new.get("prescriptions"):
        invalidate(["layer2_1", "layer2_2", "layer3_1", "layer3_2"], "prescription changed")
    if old.get("fractionation") != new.get("fractionation"):
        invalidate(["layer3_1", "layer3_2"], "fractionation changed")
    if any(old.get(key) != new.get(key) for key in (
        "layer31_roi_parameters", "layer31_component_sources",
        "layer31_lq_high_dose_warning_gy_per_fraction",
        "layer31_mlq_tumour_parameters", "layer31_mlq_normal_parameters",
        "layer31_tumour_scenario", "layer31_normal_scenario",
        "layer31_tr_reference_schedule",
        "layer31_paired_course_reference_result_path",
        "layer31_tumour_alpha_beta_sensitivity",
    )):
        invalidate(["layer3_1", "layer3_2"], "Layer 3.1 biological configuration changed")
    if old.get("layer31_tcp_parameters") != new.get("layer31_tcp_parameters"):
        branch = (case.layer3_1.result or {}).get("layer3_1d_tumour_control_probability")
        if isinstance(branch, dict):
            branch.update({
                "status": "STALE", "calculation_status": "stale",
                "applicability_status": "NOT_ASSESSED", "interpretation_status": "not_interpretable",
                "reason": "Layer 3.1D TCP parameters changed",
            })
        invalidate(["layer3_2"], "Layer 3.1D TCP configuration changed")
    if any(old.get(key) != new.get(key) for key in ("protocol_context", "protocol_native_endpoints", "valley_definition_source", "valley_overlap_tolerance_pct")):
        invalidate(["layer2_1", "layer3_2"], "protocol or Layer 2.1 configuration changed")
    if any(old.get(key) != new.get(key) for key in (
        "supporting_outputs_enabled", "supporting_output_categories",
        "equal_prescriptions_protocol_confirmed", "partial_volume_only",
    )):
        invalidate(["layer2_1", "layer3_2"], "Layer 2.1 output selection or applicability changed")
