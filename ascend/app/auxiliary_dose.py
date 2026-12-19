"""Register or detach validated auxiliary components in the primary case.

Immutable dose validation remains in Layer 1. This application service records
component provenance, fraction sources, invalidation and user-visible state in
the original order. It does not sum dose or infer biological fraction history.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ascend.app.contracts import Invalidate, LogEvent
from ascend.app.state import ApplicationState
from ascend.core.provenance import canonical_hash
from ascend.layer1.component_dose import (
    ComponentDoseValidationError as ComponentDoseValidationError,
)
from ascend.layer1.component_dose import (
    auxiliary_grid_differences as auxiliary_grid_differences,
)
from ascend.layer1.component_dose import (
    find_referenced_rtplan_in_dose_directory as find_referenced_rtplan_in_dose_directory,
)
from ascend.layer1.component_dose import (
    validate_auxiliary_component_dose,
)
from ascend.models.case import ASCENDCase


def register_auxiliary_dose(
    case: ASCENDCase,
    rtdose_path: str | Path,
    rtplan_path: str | Path,
    *,
    component_id: str = "cERT",
    fraction_count: int | None = None,
    allow_primary_patient_id_mismatch: bool = False,
    patient_identity_attestation: str | None = None,
    resample_to_primary: bool = False,
    allow_roi_scoped_coverage: bool = False,
    allow_frame_of_reference_mismatch: bool = False,
    frame_identity_attestation: str | None = None,
    invalidate: Invalidate, log: LogEvent, state: ApplicationState,
) -> dict[str, Any]:
    """Validate a dose-only component and register it with the primary course."""
    selected_id = case.configuration.selected_treatment_component_id
    primary = next(
        (item for item in case.configuration.treatment_components if item.get("component_id") == selected_id),
        None,
    )
    if primary is None:
        raise ValueError(
            "AUXILIARY_COMPONENT_PRIMARY_COMPONENT_REQUIRED: select the primary LRT treatment component "
            "and its fraction count before adding cERT."
        )
    if str(primary.get("component_id")) == str(component_id):
        raise ValueError("Auxiliary component ID must differ from the selected primary component ID.")
    try:
        primary_fraction_count = int(primary.get("fraction_count"))
    except (TypeError, ValueError) as exc:
        raise ValueError("The selected primary LRT component requires a positive fraction count.") from exc
    if primary_fraction_count <= 0:
        raise ValueError("The selected primary LRT component requires a positive fraction count.")

    payload = validate_auxiliary_component_dose(
        case,
        rtdose_path,
        rtplan_path,
        component_id=component_id,
        fraction_count=fraction_count,
        allow_primary_patient_id_mismatch=allow_primary_patient_id_mismatch,
        patient_identity_attestation=patient_identity_attestation,
        resample_to_primary=resample_to_primary,
        allow_roi_scoped_coverage=allow_roi_scoped_coverage,
        allow_frame_of_reference_mismatch=allow_frame_of_reference_mismatch,
        frame_identity_attestation=frame_identity_attestation,
    )
    manifest = payload["manifest"]
    summary = {
        "component_id": payload["component_id"],
        "run_id": payload["run_id"],
        "status": payload["status"],
        "result_path": payload["result_path"],
        "fraction_count": payload["fraction_count"],
        "dose_representation": payload["dose_representation"],
        "dose_summation_type": payload["dose_summation_type"],
        "prescription_gy": payload.get("prescription_gy"),
        "dose_per_fraction_gy": payload.get("dose_per_fraction_gy"),
        "rtdose_uid": manifest["rtdose_uid"],
        "rtplan_uid": manifest["rtplan_uid"],
        "rtplan_storage_class_uid": manifest["rtplan_storage_class_uid"],
        "rtplan_storage_class_profile": manifest["rtplan_storage_class_profile"],
        "geometry_hash": manifest["geometry_hash"],
        "dose_voxel_sha256": manifest["dose_voxel_sha256"],
        "patient_identity_status": payload["validation"]["patient_identity"],
        "frame_of_reference_status": payload["validation"]["frame_of_reference"],
        "resampling_status": payload["validation"]["resampling"],
        "resampling_qa": payload["provenance"]["resampling_qa"],
    }
    case.auxiliary_component_doses = [
        item for item in case.auxiliary_component_doses
        if str(item.get("component_id")) != str(component_id)
    ] + [summary]

    auxiliary_component = {
        "component_id": str(component_id),
        "component_type": "CERT",
        "dose_object_uid": manifest["rtdose_uid"],
        "plan_uid": manifest["rtplan_uid"],
        "fraction_count": int(payload["fraction_count"]),
        "prescription_gy": payload.get("prescription_gy"),
        "rx_low_gy": payload.get("prescription_gy"),
        "source": "RTPLAN",
        "geometry_hash": manifest["geometry_hash"],
        "prescription_source": "RTPLAN" if payload.get("prescription_gy") is not None else None,
        "provenance": {
            "component_dose_result_path": payload["result_path"],
            "dose_representation": payload["dose_representation"],
            "patient_identity_status": payload["validation"]["patient_identity"],
            "rtplan_storage_class": payload["validation"]["rtplan_storage_class"],
            "resampling_status": payload["validation"]["resampling"],
        },
    }
    case.configuration.treatment_components = [
        item for item in case.configuration.treatment_components
        if str(item.get("component_id")) != str(component_id)
    ] + [auxiliary_component]
    primary_source = {
        "component_id": str(primary["component_id"]),
        "fraction_dose_model": "identical_fractions",
        "layer1_result_path": case.layer1.result_path,
        "fraction_count": primary_fraction_count,
        "dose_representation": "cumulative_course_total",
    }
    auxiliary_source = {
        "component_id": str(component_id),
        "fraction_dose_model": "identical_fractions",
        "component_dose_result_path": payload["result_path"],
        "fraction_count": int(payload["fraction_count"]),
        "dose_representation": payload["dose_representation"],
        "managed_source": True,
    }
    retained_sources = [
        item for item in case.configuration.layer31_component_sources
        if str(item.get("component_id")) not in {str(primary["component_id"]), str(component_id)}
    ]
    case.configuration.layer31_component_sources = [primary_source, auxiliary_source, *retained_sources]
    case.configuration.treatment_approach = "LRT_SEQUENTIAL_CERT"
    case.configuration.treatment_delivery_mode = "sequential_lrt_boost"
    case.configuration.dose_context = "composite_course"
    case.configuration.prescription_context = "composite_course"
    case.configuration.validate()
    case.configuration_hash = canonical_hash(case.configuration.to_dict())
    invalidate(["layer2_1", "layer2_2", "layer3_1", "layer3_2"], "auxiliary component dose changed")
    case.save()
    log(
        "auxiliary_component_validated",
        "WARN" if payload["status"] == "WARN" else "INFO",
        "layer1",
        f"Registered {component_id} from {manifest['rtdose_uid']} with {payload['fraction_count']} fraction(s)",
    )
    message = f"Auxiliary component {component_id} validated and registered"
    if payload["status"] == "WARN":
        message += " with provenance warnings"
    state.update(message=message)
    return payload



def remove_auxiliary_dose(case: ASCENDCase, component_id: str = "cERT", *,
    invalidate: Invalidate, log: LogEvent, state: ApplicationState) -> None:
    """Detach a managed component while retaining its immutable audit artifact."""
    previous = len(case.auxiliary_component_doses)
    case.auxiliary_component_doses = [
        item for item in case.auxiliary_component_doses
        if str(item.get("component_id")) != str(component_id)
    ]
    if len(case.auxiliary_component_doses) == previous:
        raise ValueError(f"No managed auxiliary component {component_id!r} is registered.")
    case.configuration.treatment_components = [
        item for item in case.configuration.treatment_components
        if str(item.get("component_id")) != str(component_id)
    ]
    case.configuration.layer31_component_sources = [
        item for item in case.configuration.layer31_component_sources
        if str(item.get("component_id")) != str(component_id)
    ]
    if not case.auxiliary_component_doses:
        case.configuration.treatment_approach = "LRT_ALONE"
        case.configuration.treatment_delivery_mode = "partial_volume_lrt"
        case.configuration.dose_context = "lrt_component"
        case.configuration.prescription_context = "component_specific"
    case.configuration.validate()
    case.configuration_hash = canonical_hash(case.configuration.to_dict())
    invalidate(["layer2_1", "layer2_2", "layer3_1", "layer3_2"], "auxiliary component dose removed")
    case.save()
    log("auxiliary_component_removed", "INFO", "layer1", f"Detached {component_id}; artifact retained")
    state.update(message=f"Auxiliary component {component_id} removed; validated artifact retained")

