"""Validated fraction-event reconstruction shared by Layer 3.1A, 3.1B and 3.1C.

The engine converts explicit per-fraction sources or a declared repeated-
identical component total into biological fraction events. Integrated
components are summed physically within each fraction before any nonlinear
model is evaluated. Sequential components remain separate events.
"""

# For event f, d_f = sum of coincident component doses (Gy) on one [z,y,x] grid.
# Repeated identical events carry a positive integer multiplicity. Separate events
# never share a quadratic cross term. Missing schedules and incompatible geometry
# block reconstruction. No registration or dose warping is inferred.
# Method and tests: docs/science/SCIENTIFIC_KERNELS.md. Software and verification
# references in paper.bib: ascend2026, ascendvalidation.

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from ascend.core.hashing import byte_hash
import math
from pathlib import Path
from typing import Any

import numpy as np

from ascend.dicom.geometry import DoseGeometryError, validated_dose_geometry_payload
from ascend.layer1.component_dose import dose_voxel_sha256, load_auxiliary_component_dose, same_numeric_dose_grid
from ascend.layer3.layer1_handoff import load_native_dose
from ascend.treatment.models import TreatmentContext
from ascend.core.provenance import canonical_hash, file_hash


FRACTION_HISTORY_SCHEMA_VERSION = "ASCEND-L3.1-fraction-history-v1"
FRACTION_HISTORY_ALGORITHM_VERSION = "ASCEND-L3.1-fraction-events-v1.1"


@dataclass(frozen=True)
class GateResult:
    gate_id: str
    status: str
    reason_code: str | None = None
    explanation: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate_id": self.gate_id, "status": self.status,
            "reason_code": self.reason_code, "explanation": self.explanation,
            "evidence": dict(self.evidence),
        }


@dataclass(frozen=True)
class FractionEvent:
    event_id: str
    temporal_order: int
    biological_fraction_index: int
    physical_components: tuple[str, ...]
    combined_fraction_dose_field: np.ndarray = field(repr=False, compare=False)
    multiplicity: int = 1
    source_plan_identifiers: tuple[str, ...] = ()
    source_dose_identifiers: tuple[str, ...] = ()
    geometry_reference: str = ""
    registration_reference: str = "same_validated_physical_geometry"
    delivery_time: float | None = None
    delivery_time_unit: str | None = None
    repeated_fraction_information: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)

    @cached_property
    def _cached_metadata(self) -> dict[str, Any]:
        dose = np.asarray(self.combined_fraction_dose_field)
        return {
            "event_id": self.event_id,
            "temporal_order": self.temporal_order,
            "biological_fraction_index": self.biological_fraction_index,
            "multiplicity": self.multiplicity,
            "physical_components": list(self.physical_components),
            "source_plan_identifiers": list(self.source_plan_identifiers),
            "source_dose_identifiers": list(self.source_dose_identifiers),
            "geometry_reference": self.geometry_reference,
            "registration_reference": self.registration_reference,
            "delivery_time": self.delivery_time,
            "delivery_time_unit": self.delivery_time_unit,
            "repeated_fraction_information": dict(self.repeated_fraction_information),
            "dose_field": {
                "shape": list(dose.shape), "dtype": str(dose.dtype),
                "minimum_gy": float(np.min(dose)), "maximum_gy": float(np.max(dose)),
                "mean_gy": float(np.mean(dose)),
                "sha256": byte_hash(np.ascontiguousarray(dose).view(np.uint8)),
            },
            "provenance": dict(self.provenance),
        }

    def metadata(self) -> dict[str, Any]:
        """Return immutable event evidence without rescanning the dose volume."""
        return self._cached_metadata


@dataclass(frozen=True)
class FractionHistory:
    treatment_approach: str
    events: tuple[FractionEvent, ...]
    geometry_reference: str
    registration_state: str
    component_grouping: str
    gate_results: tuple[GateResult, ...]
    warnings: tuple[str, ...]
    provenance: dict[str, Any]

    @cached_property
    def history_hash(self) -> str:
        return canonical_hash(self.metadata(include_hash=False))

    @cached_property
    def maximum_fraction_dose_field(self) -> np.ndarray:
        maximum = np.array(self.events[0].combined_fraction_dose_field, dtype=np.float32, copy=True)
        for event in self.events[1:]:
            np.maximum(maximum, np.asarray(event.combined_fraction_dose_field, dtype=np.float32), out=maximum)
        maximum.setflags(write=False)
        return maximum

    def metadata(self, include_hash: bool = True) -> dict[str, Any]:
        result = {
            "schema_version": FRACTION_HISTORY_SCHEMA_VERSION,
            "algorithm_version": FRACTION_HISTORY_ALGORITHM_VERSION,
            "treatment_approach": self.treatment_approach,
            "number_of_biological_fraction_events": sum(event.multiplicity for event in self.events),
            "number_of_stored_dose_fields": len(self.events),
            "geometry_reference": self.geometry_reference,
            "registration_state": self.registration_state,
            "component_grouping": self.component_grouping,
            "events": [event.metadata() for event in self.events],
            "gate_results": [gate.to_dict() for gate in self.gate_results],
            "warnings": list(self.warnings),
            "provenance": dict(self.provenance),
        }
        if include_hash:
            result["fraction_history_hash"] = self.history_hash
        return result


@dataclass(frozen=True)
class FractionHistoryBuild:
    status: str
    reason: str | None
    gate_results: tuple[GateResult, ...]
    history: FractionHistory | None


def _result_directory(value: Any) -> Path:
    source = Path(str(value or ""))
    return source.parent if source.name == "layer1_result.json" else source


def _load_source(value: Any) -> dict[str, Any]:
    source = Path(str(value or "")).expanduser()
    auxiliary_path = (
        source / "component_dose_result.json" if source.is_dir()
        else source if source.name == "component_dose_result.json"
        else None
    )
    if auxiliary_path is not None and auxiliary_path.is_file():
        result, dose = load_auxiliary_component_dose(auxiliary_path)
        result_path = auxiliary_path.resolve()
        representation = str(result.get("dose_representation") or "")
        source_kind = "auxiliary_component"
    else:
        directory = _result_directory(value)
        result_path = directory / "layer1_result.json"
        if not result_path.is_file():
            raise ValueError("BIOLOGICAL_COMPONENT_DOSE_UNAVAILABLE")
        result, dose = load_native_dose(directory)
        representation = "cumulative_course_total"
        source_kind = "layer1"
    manifest = result.get("manifest", {})
    try:
        geometry = validated_dose_geometry_payload(manifest, dose.shape)
    except DoseGeometryError as exc:
        raise ValueError(str(exc)) from exc
    if not np.isfinite(dose).all() or np.any(dose < 0):
        raise ValueError("BIOLOGICAL_COMPONENT_DOSE_INVALID")
    dose_uid = str(manifest.get("rtdose_uid") or "")
    plan_uid = str(manifest.get("rtplan_uid") or "")
    if not dose_uid or not plan_uid:
        raise ValueError("BIOLOGICAL_SOURCE_IDENTIFIERS_UNRESOLVED")
    voxel_hash = dose_voxel_sha256(dose)
    recorded_hash = str(manifest.get("dose_voxel_sha256") or "")
    if recorded_hash and recorded_hash != voxel_hash:
        raise ValueError("BIOLOGICAL_COMPONENT_DOSE_VOXEL_HASH_MISMATCH")
    uid_assumption = (
        auxiliary_path is not None
        and result.get("validation", {}).get("frame_of_reference") in {
            "WARN_PRIMARY_FRAME_UID_ASSUMED", "WARN_PRIMARY_FRAME_UID_IDENTITY_ATTESTED"
        }
        and result.get("provenance", {}).get("frame_uid_assumption", {}).get("scope")
        == "auxiliary_component_dose_intake_only"
    )
    resampling_qa = result.get("provenance", {}).get("resampling_qa") if auxiliary_path is not None else None
    if resampling_qa is not None and (
        result.get("validation", {}).get("resampling") not in {
            "WARN_EXPLICIT_TRILINEAR_RESEARCH", "WARN_EXPLICIT_TRILINEAR_ROI_SCOPED_RESEARCH"
        }
        or resampling_qa.get("target_geometry_hash") != canonical_hash(geometry)
    ):
        raise ValueError("BIOLOGICAL_COMPONENT_RESAMPLING_PROVENANCE_INVALID")
    return {
        "dose": dose, "manifest": manifest,
        "geometry": geometry, "geometry_hash": canonical_hash(geometry),
        "dose_uid": dose_uid, "plan_uid": plan_uid,
        "source_kind": source_kind,
        "dose_voxel_sha256": voxel_hash,
        "frame_uid_assumption": uid_assumption,
        "frame_uid_assumption_details": (
            result.get("provenance", {}).get("frame_uid_assumption", {}) if uid_assumption else {}
        ),
        "result_path": str(result_path), "result_hash": file_hash(result_path),
        "dose_representation": representation,
        "warnings": tuple(str(item) for item in result.get("warnings", []) if str(item).strip()),
        "patient_identity_status": str(result.get("validation", {}).get("patient_identity") or "PASS"),
        "resampling_qa": resampling_qa,
    }


def _positive_fraction_count(value: Any) -> int:
    try:
        numeric = float(value); result = int(numeric)
    except (TypeError, ValueError) as exc:
        raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED") from exc
    if not math.isfinite(numeric) or result <= 0 or numeric != result:
        raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
    return result


def reconstruct_fraction_history(
    configured_components: list[dict[str, Any]],
    treatment_context: TreatmentContext,
) -> FractionHistoryBuild:
    """Reconstruct biologically distinct fraction events from validated sources."""
    gates: list[GateResult] = []
    if not configured_components:
        gate = GateResult("GATE_1_FRACTION_HISTORY", "BLOCKED", "BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
        return FractionHistoryBuild("BLOCKED", gate.reason_code, (gate,), None)
    try:
        # 1. Establish source identity before testing spatial compatibility.
        prepared = _prepare_fraction_sources(configured_components)
        all_sources = [source for item in prepared for source in item["sources"]]
        _reject_reused_sources(prepared)
        # 2. Anchor the grid to the selected primary dose when available.
        reference_source = next(
            (source for source in all_sources if source["dose_uid"] == treatment_context.dose_object_uid),
            all_sources[0],
        )
        geometry_hash = reference_source["geometry_hash"]
        uid_assumptions = []
        for source in all_sources:
            if source["geometry_hash"] == geometry_hash:
                if source["frame_uid_assumption"]:
                    details = source["frame_uid_assumption_details"]
                    uid_assumptions.append({
                        "dose_uid": source["dose_uid"],
                        "primary_frame_of_reference_uid": details.get("primary_frame_of_reference_uid"),
                        "auxiliary_frame_of_reference_uid": details.get("auxiliary_frame_of_reference_uid"),
                        "identity_transform_attested": details.get("identity_transform_attested", False),
                    })
                continue
            if (
                source["frame_uid_assumption"]
                and same_numeric_dose_grid(reference_source["geometry"], source["geometry"])
            ):
                uid_assumptions.append({
                    "dose_uid": source["dose_uid"],
                    "primary_frame_of_reference_uid": reference_source["geometry"].get("frame_of_reference_uid"),
                    "auxiliary_frame_of_reference_uid": source["geometry"].get("frame_of_reference_uid"),
                })
                source["geometry_hash"] = geometry_hash
                continue
            gate = GateResult(
                "GATE_2_SPATIAL_REGISTRATION", "BLOCKED", "BIOLOGICAL_SPATIAL_ACCUMULATION_UNRESOLVED",
                "Contributing dose components do not share one numerical dose grid.",
                {"primary_geometry_hash": geometry_hash, "component_geometry_hash": source["geometry_hash"]},
            )
            return FractionHistoryBuild("BLOCKED", gate.reason_code, tuple([*gates, gate]), None)
        source_warnings = tuple(dict.fromkeys(
            warning
            for item in prepared
            for source in item["sources"]
            for warning in source["warnings"]
        ))
        resampled_sources = [
            {"dose_uid": source["dose_uid"], "resampling_qa": source["resampling_qa"]}
            for source in all_sources if source["resampling_qa"] is not None
        ]
        identity_statuses = sorted({
            source["patient_identity_status"]
            for item in prepared
            for source in item["sources"]
        })
        gates.append(GateResult(
            "GATE_0_UPSTREAM_DATA", "WARN" if source_warnings else "PASS", evidence={
                "validated_component_count": len(prepared),
                "source_dose_uids": sorted({source["dose_uid"] for item in prepared for source in item["sources"]}),
                "component_sources": [
                    {"component_id": item["component_id"], "fraction_count": item["fraction_count"],
                     "dose_uid": source["dose_uid"], "plan_uid": source["plan_uid"],
                     "dose_voxel_sha256": source["dose_voxel_sha256"],
                     "dose_representation": source["dose_representation"]}
                    for item in prepared for source in item["sources"]
                ],
                "patient_identity_statuses": identity_statuses,
                "resampled_sources": resampled_sources,
                "warnings": list(source_warnings),
            },
        ))
        gates.append(GateResult(
            "GATE_2_SPATIAL_REGISTRATION", "WARN" if uid_assumptions or resampled_sources else "PASS", evidence={
                "geometry_hash": geometry_hash,
                "registration": (
                    "explicit_attested_identity_frame_resampling_to_primary"
                    if any(source["resampling_qa"] and source["resampling_qa"].get("registration") ==
                           "user_attested_identity_coordinates_no_registration" for source in all_sources)
                    else "explicit_same_frame_resampling_to_primary" if resampled_sources
                    else "assumed_same_coordinates_on_exact_numeric_grid" if uid_assumptions
                    else "identity_on_same_validated_geometry"
                ),
                "frame_uid_assumptions": uid_assumptions,
                "implicit_registration": False, "implicit_resampling": False,
                "resampled_sources": resampled_sources,
            },
        ))

        # 3. Group only after the geometry gate preserves a shared voxel frame.
        approach, events, grouping = _group_events(treatment_context, prepared)
        gates.append(GateResult(
            "GATE_1_FRACTION_HISTORY", "PASS", evidence={
                "event_count": len(events), "component_grouping": grouping,
                "same_fraction_components_summed_first": grouping.startswith("same_fraction"),
            },
        ))
        history_status = "WARN" if source_warnings or uid_assumptions or resampled_sources else "PASS"
        history = FractionHistory(
            approach, tuple(events), geometry_hash, history_status, grouping, tuple(gates), source_warnings,
            {
                "algorithm_version": FRACTION_HISTORY_ALGORITHM_VERSION,
                "treatment_context_hash": treatment_context.context_hash,
                "implicit_registration": False, "implicit_dose_warping": False,
                "cumulative_dose_schedule_inference": False,
                "frame_uid_assumptions": uid_assumptions,
                "resampled_sources": resampled_sources,
            },
        )
        return FractionHistoryBuild(history_status, None, tuple(gates), history)
    except ValueError as exc:
        reason = str(exc) or "BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED"
        gate_id = "GATE_2_SPATIAL_REGISTRATION" if reason == "BIOLOGICAL_SPATIAL_ACCUMULATION_UNRESOLVED" else (
            "GATE_0_UPSTREAM_DATA" if reason.startswith("BIOLOGICAL_UPSTREAM") or "SOURCE_IDENTIFIERS" in reason else
            "GATE_1_FRACTION_HISTORY"
        )
        gate = GateResult(gate_id, "BLOCKED", reason)
        return FractionHistoryBuild("BLOCKED", reason, tuple([*gates, gate]), None)


def _event(
    existing: list[FractionEvent],
    biological_index: int,
    prepared: list[dict[str, Any]],
    dose: np.ndarray,
    *,
    integrated: bool,
    local_index: int | None = None,
    multiplicity: int = 1,
) -> FractionEvent:
    components = tuple(item["component_id"] for item in prepared)
    sources = [source for item in prepared for source in item["sources"]]
    configured_times = [item["component"].get("delivery_time") for item in prepared if item["component"].get("delivery_time") is not None]
    configured_units = [item["component"].get("delivery_time_unit") for item in prepared if item["component"].get("delivery_time_unit")]
    if configured_times and (
        len(configured_times) != len(prepared)
        or len(configured_units) != len(prepared)
        or len(set(map(float, configured_times))) != 1
        or len(set(map(str, configured_units))) != 1
    ):
        raise ValueError("BIOLOGICAL_DELIVERY_TIME_CONFLICT")
    delivery_time = float(configured_times[0]) if configured_times and len(set(map(float, configured_times))) == 1 else None
    delivery_unit = str(configured_units[0]) if configured_units and len(set(map(str, configured_units))) == 1 else None
    event_id = f"F{biological_index:03d}_" + "_".join(components)
    dose_field = np.ascontiguousarray(dose, dtype=np.float32)
    dose_field.setflags(write=False)
    return FractionEvent(
        event_id=event_id, temporal_order=len(existing) + 1,
        biological_fraction_index=biological_index,
        physical_components=components, multiplicity=multiplicity,
        combined_fraction_dose_field=dose_field,
        source_plan_identifiers=tuple(dict.fromkeys(source["plan_uid"] for source in sources)),
        source_dose_identifiers=tuple(dict.fromkeys(source["dose_uid"] for source in sources)),
        geometry_reference=next(iter({source["geometry_hash"] for source in sources})),
        registration_reference=(
            "attested_identity_coordinates_with_resampling"
            if any(source["frame_uid_assumption"] and source["resampling_qa"] for source in sources)
            else "assumed_same_coordinates_on_exact_numeric_grid"
            if any(source["frame_uid_assumption"] for source in sources)
            else "same_validated_physical_geometry"
        ),
        delivery_time=delivery_time, delivery_time_unit=delivery_unit,
        repeated_fraction_information={
            "integrated_same_fraction": integrated,
            "local_fraction_index": local_index or biological_index,
            "represented_fraction_count": multiplicity,
            "source_methods": [item["method"] for item in prepared],
            "declared_fraction_counts": [item["fraction_count"] for item in prepared],
        },
        provenance={
            "source_layer1_results": [source["result_path"] for source in sources],
            "source_layer1_hashes": [source["result_hash"] for source in sources],
            "physical_components_summed_before_transformation": integrated,
        },
    )


def _prepare_fraction_sources(configured_components):
    """Resolve explicit and repeated doses without inferring missing schedules."""
    prepared: list[dict[str, Any]] = []
    for component_order, component in enumerate(configured_components):
        component_id = str(component.get("component_id") or "").strip()
        if not component_id:
            raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
        fraction_paths = list(component.get("fraction_layer1_result_paths") or [])
        method = str(component.get("fraction_dose_model") or (
            "explicit_fraction_doses" if fraction_paths else "identical_fractions"
        ))
        if method == "explicit_fraction_doses":
            if not fraction_paths:
                raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
            sources = [_load_source(path) for path in fraction_paths]
            count = len(sources)
            if component.get("fraction_count") is not None and _positive_fraction_count(component["fraction_count"]) != count:
                raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
            fractions = [source["dose"] for source in sources]
            repeated = False
        elif method == "identical_fractions":
            source = _load_source(
                component.get("component_dose_result_path") or component.get("layer1_result_path")
            )
            sources = [source]
            count = _positive_fraction_count(component.get("fraction_count"))
            representation = str(component.get("dose_representation") or source["dose_representation"])
            if source["dose_representation"] and representation != source["dose_representation"]:
                raise ValueError("BIOLOGICAL_DOSE_REPRESENTATION_CONFLICT")
            if representation == "per_fraction":
                fraction_dose = source["dose"]
            elif representation == "cumulative_course_total":
                fraction_dose = (
                    source["dose"] if count == 1
                    else np.multiply(source["dose"], 1.0 / float(count), dtype=np.float32)
                )
            else:
                raise ValueError("BIOLOGICAL_DOSE_REPRESENTATION_UNRESOLVED")
            fractions = [fraction_dose]
            repeated = count > 1
        else:
            raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
        prepared.append({
            "component": component, "component_id": component_id, "component_order": component_order,
            "fractions": fractions, "sources": sources, "fraction_count": count,
            "repeated": repeated, "method": method,
        })
    return prepared


def _reject_reused_sources(prepared) -> None:
    """Reject shared archives and duplicated auxiliary identities before summing."""
    for first_index, first in enumerate(prepared):
        for second in prepared[first_index + 1:]:
            for first_source in first["sources"]:
                for second_source in second["sources"]:
                    if first_source["result_path"] == second_source["result_path"]:
                        raise ValueError("BIOLOGICAL_COMPONENT_DOSE_SOURCE_REUSED")
                    if not (
                        first_source["source_kind"] == "auxiliary_component"
                        or second_source["source_kind"] == "auxiliary_component"
                    ):
                        continue
                    if first_source["dose_uid"] == second_source["dose_uid"]:
                        raise ValueError("BIOLOGICAL_COMPONENT_DOSE_UID_REUSED")
                    if first_source["plan_uid"] == second_source["plan_uid"]:
                        raise ValueError("BIOLOGICAL_COMPONENT_PLAN_UID_REUSED")
                    if first_source["dose_voxel_sha256"] == second_source["dose_voxel_sha256"]:
                        raise ValueError("BIOLOGICAL_COMPONENT_DOSE_VOXELS_DUPLICATED")


def _group_events(treatment_context, prepared):
    """Sum simultaneous components before squaring so Q retains cross terms."""
    approach = treatment_context.treatment_approach
    events: list[FractionEvent] = []
    if approach == "LRT_INTEGRATED" and len(prepared) > 1:
        counts = {item["fraction_count"] for item in prepared}
        if len(counts) != 1:
            raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
        count = next(iter(counts))
        if all(item["repeated"] for item in prepared):
            combined = np.add.reduce([item["fractions"][0] for item in prepared], dtype=np.float32)
            events.append(_event(events, 1, prepared, combined, integrated=True, multiplicity=count))
        else:
            for fraction_index in range(count):
                combined = np.add.reduce([
                    item["fractions"][0 if item["repeated"] else fraction_index]
                    for item in prepared
                ], dtype=np.float32)
                events.append(_event(
                    events, fraction_index + 1, prepared, combined,
                    integrated=True, local_index=fraction_index + 1,
                ))
        grouping = "same_fraction_physical_sum_before_biological_transformation"
    else:
        if approach == "UNKNOWN" and len(prepared) > 1:
            raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
        biological_index = 0
        for item in prepared:
            for fraction_index, dose in enumerate(item["fractions"], 1):
                biological_index += 1
                events.append(_event(
                    events, biological_index, [item], dose, integrated=False,
                    local_index=fraction_index, multiplicity=item["fraction_count"] if item["repeated"] else 1,
                ))
        grouping = "biologically_separate_fraction_events"
    if not events:
        raise ValueError("BIOLOGICAL_FRACTION_HISTORY_UNRESOLVED")
    return approach, events, grouping
