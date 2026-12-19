"""Optional same-case cERT-only versus cERT plus LRT research comparison."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.special import logsumexp

from ascend.layer3.history import FractionEvent, FractionHistory
from ascend.core.provenance import canonical_hash

from .course import _event_delivery_times
from .mlq import mlq_effect


SCHEMA_VERSION = "ASCEND-L3.1B-incremental-LRT-v1"


def _unavailable(enabled: bool, reason: str) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "enabled": enabled,
        "status": "BLOCKED" if enabled else "NOT_ASSESSED",
        "calculation_status": "blocked" if enabled else "not_run",
        "applicability_status": "BLOCKED" if enabled else "NOT_ASSESSED",
        "interpretation_status": "not_interpretable",
        "reason": reason,
        "blocking_reasons": [reason] if enabled else [],
        "arms": {}, "comparison": {}, "peripheral_target_coverage": None,
    }


def _masked_slice_dose(events: list[FractionEvent], plane: int, mask: np.ndarray) -> np.ndarray:
    total = np.zeros(int(np.count_nonzero(mask)), dtype=np.float64)
    for event in events:
        total += np.asarray(event.combined_fraction_dose_field[plane][mask], dtype=np.float64) * event.multiplicity
    return total


def _dose_summary(statistics: dict[str, float]) -> dict[str, float]:
    return {
        "dose_min_gy": statistics["minimum"],
        "dose_mean_gy": statistics["sum"] / statistics["count"],
        "dose_max_gy": statistics["maximum"],
    }


def _accumulate_dose(statistics: dict[str, float], values: np.ndarray) -> None:
    if values.size:
        statistics["count"] += int(values.size)
        statistics["sum"] += float(np.sum(values))
        statistics["minimum"] = min(statistics["minimum"], float(np.min(values)))
        statistics["maximum"] = max(statistics["maximum"], float(np.max(values)))


def compare_incremental_lrt(
    case: Any,
    history: FractionHistory | None,
    tumour_state: dict[str, Any] | None,
    layer1: dict[str, Any],
    masks: dict[str, np.ndarray],
) -> dict[str, Any]:
    """Compare two arms on one validated GTV without another full-volume map.

    Sequential event effects are accumulated separately. The cERT-only arm is
    a modelled counterfactual, not a second observed treatment or an outcome.
    """
    if not case.configuration.layer31_incremental_lrt_enabled:
        return _unavailable(False, "INCREMENTAL_LRT_COMPARISON_DISABLED")
    if history is None or tumour_state is None:
        return _unavailable(True, "VALID_SEQUENTIAL_TUMOUR_RESPONSE_REQUIRED")
    if history.treatment_approach != "LRT_SEQUENTIAL_CERT" or history.component_grouping != "biologically_separate_fraction_events":
        return _unavailable(True, "SEPARATE_SEQUENTIAL_LRT_AND_CERT_EVENTS_REQUIRED")
    if tumour_state["result"].get("applicability_status") != "APPLICABLE":
        return _unavailable(True, "VALID_TUMOUR_RESPONSE_REQUIRED")
    cert_events = [event for event in history.events if tuple(component.upper() for component in event.physical_components) == ("CERT",)]
    lrt_events = [event for event in history.events if tuple(component.upper() for component in event.physical_components) == ("LRT",)]
    if not cert_events or not lrt_events or len(cert_events) + len(lrt_events) != len(history.events):
        return _unavailable(True, "EXACTLY_LRT_AND_CERT_COMPONENTS_REQUIRED")
    cert_dose_uids = {uid for event in cert_events for uid in event.source_dose_identifiers}
    lrt_dose_uids = {uid for event in lrt_events for uid in event.source_dose_identifiers}
    cert_plan_uids = {uid for event in cert_events for uid in event.source_plan_identifiers}
    lrt_plan_uids = {uid for event in lrt_events for uid in event.source_plan_identifiers}
    if not cert_dose_uids or not lrt_dose_uids or cert_dose_uids & lrt_dose_uids or not cert_plan_uids or not lrt_plan_uids or cert_plan_uids & lrt_plan_uids:
        return _unavailable(True, "DISTINCT_CERT_AND_LRT_DOSE_PLAN_IDENTITIES_REQUIRED")
    cert_fraction_hashes = {event.metadata()["dose_field"]["sha256"] for event in cert_events}
    lrt_fraction_hashes = {event.metadata()["dose_field"]["sha256"] for event in lrt_events}
    if cert_fraction_hashes & lrt_fraction_hashes:
        return _unavailable(True, "CERT_AND_LRT_FRACTION_DOSE_FIELDS_DUPLICATED")
    gtv = np.asarray(tumour_state["gtv_mask"], dtype=bool)
    if not gtv.any() or any(event.combined_fraction_dose_field.shape != gtv.shape for event in history.events):
        return _unavailable(True, "COMMON_VALIDATED_GTV_GEOMETRY_REQUIRED")
    parameters = tumour_state["parameters"]
    coverage: dict[str, Any] | None = None
    coverage_reason = "VERIFIED_T_L_MASK_AND_CERT_PRESCRIPTION_REQUIRED"
    peripheral_key, peripheral_mask, rx = _peripheral_reference(case, layer1, masks, gtv)
    try:
        times, delivery_evidence = _event_delivery_times(history, parameters)
        cert_times = [(event, time) for event, time in zip(history.events, times)
                      if tuple(component.upper() for component in event.physical_components) == ("CERT",)]
        cert_statistics, combined_statistics, cert_covered, combined_covered, log_cert_sf = _accumulate_planes(gtv, cert_times, parameters, cert_events, lrt_events, peripheral_mask, rx)
        log_combined_sf = float(tumour_state["result"]["log_mean_tumour_survival"])
        if not math.isfinite(log_cert_sf) or not math.isfinite(log_combined_sf):
            raise ValueError("NONFINITE_TUMOUR_SURVIVAL")
        if log_combined_sf > log_cert_sf + 1.0e-9:
            raise ValueError("COMBINED_SURVIVAL_EXCEEDS_CERT_ONLY")
    except (ValueError, TypeError, KeyError) as exc:
        return _unavailable(True, f"INCREMENTAL_LRT_COMPARISON_FAILED: {exc}")
    if peripheral_mask is not None:
        count = int(peripheral_mask.sum())
        cert_v95 = 100.0 * cert_covered / count
        combined_v95 = 100.0 * combined_covered / count
        coverage = {
            "roi_role": "T_L", "roi_key": peripheral_key, "reference_component": "cERT",
            "reference_prescription_gy": rx, "v95_threshold_gy": 0.95 * rx,
            "voxel_count": count,
            "cert_only_v95_pct": cert_v95,
            "cert_plus_lrt_v95_pct": combined_v95,
            "v95_difference_percentage_points": combined_v95 - cert_v95,
            "interpretation": "Physical T_L coverage on the primary validated mask; not an independently validated Module 2 composite DVH.",
        }
        coverage_reason = None
    result = _comparison_measures(log_cert_sf, log_combined_sf, cert_events, lrt_events, cert_statistics, combined_statistics)
    result.update({
        "peripheral_target_coverage": coverage,
        "peripheral_target_coverage_reason": coverage_reason,
        "provenance": {
            "fraction_history_hash": history.history_hash,
            "tumour_result_id": tumour_state["result"].get("result_id"),
            "tumour_parameter_hash": parameters["parameter_hash"],
            "gtv_mask_hash": tumour_state["result"].get("mask_hash"),
            "cert_dose_uids": sorted(cert_dose_uids), "lrt_dose_uids": sorted(lrt_dose_uids),
            "cert_fraction_dose_hashes": sorted(cert_fraction_hashes),
            "lrt_fraction_dose_hashes": sorted(lrt_fraction_hashes),
            "cert_plan_uids": sorted(cert_plan_uids), "lrt_plan_uids": sorted(lrt_plan_uids),
            "delivery_time_provenance": delivery_evidence,
            "geometry_reference": history.geometry_reference,
            "input_hash": canonical_hash({
                "history": history.history_hash, "parameter": parameters["parameter_hash"],
                "mask": tumour_state["result"].get("mask_hash"), "enabled": True,
            }),
        },
        "limitations": [
            "research_model", "counterfactual_not_observed_course", "not_tcp",
            "not_clinical_benefit", "not_patient_specific_radiosensitivity",
        ],
    })
    return result


def _comparison_measures(log_cert_sf, log_combined_sf, cert_events, lrt_events, cert_statistics, combined_statistics):
    """Report both arms from log survival, retaining precision for small differences."""
    cert_sf = float(math.exp(max(log_cert_sf, math.log(np.finfo(np.float64).tiny))))
    combined_sf = float(math.exp(max(log_combined_sf, math.log(np.finfo(np.float64).tiny))))
    result = {
        "schema_version": SCHEMA_VERSION, "enabled": True,
        "status": "WARN", "calculation_status": "completed_with_warnings",
        "applicability_status": "APPLICABLE", "interpretation_status": "provisional",
        "comparison_scope": "modelled_incremental_LRT_on_same_validated_GTV",
        "reason": None, "blocking_reasons": [],
        "arms": {
            "cert_only": {
                "mean_tumour_survival_fraction": cert_sf, "log_mean_tumour_survival": log_cert_sf,
                "equivalent_log_survival_effect": -log_cert_sf,
                "fraction_count": sum(event.multiplicity for event in cert_events),
                "gtv_physical_dose": _dose_summary(cert_statistics),
            },
            "cert_plus_lrt": {
                "mean_tumour_survival_fraction": combined_sf, "log_mean_tumour_survival": log_combined_sf,
                "equivalent_log_survival_effect": -log_combined_sf,
                "fraction_counts": {
                    "cERT": sum(event.multiplicity for event in cert_events),
                    "LRT": sum(event.multiplicity for event in lrt_events),
                },
                "gtv_physical_dose": _dose_summary(combined_statistics),
            },
        },
        "comparison": {
            "sf_difference_cert_plus_lrt_minus_cert": combined_sf - cert_sf,
            "sf_ratio_cert_plus_lrt_to_cert": float(math.exp(log_combined_sf - log_cert_sf)),
            "relative_sf_reduction_fraction": float(-math.expm1(log_combined_sf - log_cert_sf)),
            "equivalent_log_survival_effect_difference": log_cert_sf - log_combined_sf,
            "gtv_mean_dose_difference_gy": (
                _dose_summary(combined_statistics)["dose_mean_gy"] - _dose_summary(cert_statistics)["dose_mean_gy"]
            ),
        },
    }
    return result


def _peripheral_reference(case, layer1, masks, gtv):
    """Only a verified, aligned T_L mask and positive cERT prescription support coverage."""
    peripheral_key = case.effective_structure_roles.get("T_L")
    cert_rx = next((item.get("prescription_gy") for item in case.configuration.treatment_components
                    if str(item.get("component_id") or "").upper() == "CERT"), None)
    verified_peripheral = _verified_peripheral(layer1, peripheral_key)
    peripheral_mask = None
    rx = None
    if verified_peripheral and peripheral_key in masks and cert_rx is not None:
        peripheral_mask = np.asarray(masks[peripheral_key], dtype=bool)
        try:
            rx = float(cert_rx)
        except (TypeError, ValueError):
            rx = None
        if peripheral_mask.shape != gtv.shape or not peripheral_mask.any() or rx is None or not math.isfinite(rx) or rx <= 0:
            peripheral_mask = None
    return peripheral_key, peripheral_mask, rx


def _accumulate_planes(gtv, cert_times, parameters, cert_events, lrt_events, peripheral_mask, rx):
    """Preserve event order within each plane and reduce survival in log space."""
    cert_statistics = {"count": 0, "sum": 0.0, "minimum": math.inf, "maximum": -math.inf}
    combined_statistics = {"count": 0, "sum": 0.0, "minimum": math.inf, "maximum": -math.inf}
    log_sf_sum = -math.inf
    cert_covered = combined_covered = 0
    for plane in range(gtv.shape[0]):
        gtv_slice = gtv[plane]
        if gtv_slice.any():
            effect = np.zeros(int(gtv_slice.sum()), dtype=np.float64)
            for event, delivery_time in cert_times:
                effect += mlq_effect(event.combined_fraction_dose_field[plane][gtv_slice], parameters,
                                     delivery_time=delivery_time) * event.multiplicity
            log_sf_sum = float(np.logaddexp(log_sf_sum, logsumexp(-effect)))
            cert_dose = _masked_slice_dose(cert_events, plane, gtv_slice)
            combined_dose = cert_dose + _masked_slice_dose(lrt_events, plane, gtv_slice)
            _accumulate_dose(cert_statistics, cert_dose)
            _accumulate_dose(combined_statistics, combined_dose)
        if peripheral_mask is not None:
            peripheral_slice = peripheral_mask[plane]
            if peripheral_slice.any():
                cert_peripheral = _masked_slice_dose(cert_events, plane, peripheral_slice)
                combined_peripheral = cert_peripheral + _masked_slice_dose(lrt_events, plane, peripheral_slice)
                cert_covered += int(np.count_nonzero(cert_peripheral >= 0.95 * rx))
                combined_covered += int(np.count_nonzero(combined_peripheral >= 0.95 * rx))
    log_cert_sf = log_sf_sum - math.log(cert_statistics["count"])
    return cert_statistics, combined_statistics, cert_covered, combined_covered, log_cert_sf


def _verified_peripheral(layer1, peripheral_key) -> bool:
    """A role name alone cannot establish rasterisation or DVH verification."""
    return isinstance(peripheral_key, str) and any(
        item.get("canonical_mapping") == peripheral_key
        and item.get("rasterisation_status") == "rasterised"
        and item.get("dvh_verification_status") == "verified"
        for item in layer1.get("manifest", {}).get("roi_inventory", [])
    )
