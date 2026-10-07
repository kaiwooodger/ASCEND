"""Validated dose-only intake for auxiliary treatment components.

An auxiliary component contributes physical dose and fraction history to the
primary case.  It does not own anatomical masks, TPS-DVH bindings, or a second
ASCEND case.  The primary Layer 1 result remains the sole anatomical source.
"""

from __future__ import annotations

import json
import math
import re
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import pydicom
from pydicom.uid import RTDoseStorage, RTPlanStorage

from ascend import __version__
from ascend.dicom.geometry import (
    DoseGeometryError,
    normalise_rtdose_geometry,
    serialise_geometry,
    validated_dose_geometry_payload,
)
from ascend.dicom.rtplan_config import extract_rtplan_configuration
from ascend.layer1.artifacts import deterministic_npz
from ascend.layer1.cache import atomic_publish_directory, cleanup_abandoned, make_read_only, temporary_path
from ascend.models.case import ASCENDCase
from ascend.models.status import CalculationStatus
from ascend.validation.provenance import canonical_hash, file_hash, run_id, software_identity


COMPONENT_DOSE_SCHEMA_VERSION = "ASCEND-auxiliary-component-dose-v1"
VARIAN_PRIVATE_RT_PLAN_STORAGE = "1.2.246.352.70.1.70"
SUPPORTED_RT_PLAN_STORAGE_CLASSES = {str(RTPlanStorage), VARIAN_PRIVATE_RT_PLAN_STORAGE}
SUPPORTED_SUMMATION_TYPES = {
    "PLAN": "cumulative_course_total",
    "FRACTION": "per_fraction",
}


class ComponentDoseValidationError(ValueError):
    """Report a fail-closed auxiliary component intake condition."""


def _required_text(dataset: Any, name: str, source: Path) -> str:
    value = str(getattr(dataset, name, "") or "").strip()
    if not value:
        raise ComponentDoseValidationError(
            f"AUXILIARY_COMPONENT_DICOM_ATTRIBUTE_MISSING: {source.name} lacks {name}."
        )
    return value


def _positive_integer(value: Any, label: str) -> int:
    try:
        numeric = float(value)
        integer = int(numeric)
    except (TypeError, ValueError) as exc:
        raise ComponentDoseValidationError(f"{label} must be a positive integer.") from exc
    if not math.isfinite(numeric) or integer <= 0 or numeric != integer:
        raise ComponentDoseValidationError(f"{label} must be a positive integer.")
    return integer


def _read_dicom(path: str | Path, modality: str, sop_class_uids: str | set[str]) -> tuple[Path, Any]:
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise ComponentDoseValidationError(f"Auxiliary {modality} file does not exist: {source}")
    try:
        dataset = pydicom.dcmread(source)
    except Exception as exc:
        raise ComponentDoseValidationError(f"Cannot read auxiliary {modality} file {source}: {exc}") from exc
    if str(getattr(dataset, "Modality", "")).upper() != modality:
        raise ComponentDoseValidationError(f"{source.name} is not {modality}.")
    accepted = {sop_class_uids} if isinstance(sop_class_uids, str) else set(sop_class_uids)
    actual_class = str(getattr(dataset, "SOPClassUID", ""))
    if actual_class not in accepted:
        raise ComponentDoseValidationError(f"{source.name} does not use the DICOM {modality} storage class.")
    file_meta_class = str(getattr(dataset.file_meta, "MediaStorageSOPClassUID", "") or "")
    if file_meta_class and file_meta_class != actual_class:
        raise ComponentDoseValidationError(
            f"AUXILIARY_COMPONENT_STORAGE_CLASS_CONFLICT: {source.name} file-meta and dataset SOP classes differ."
        )
    return source, dataset


def _validate_varian_private_rtplan(plan: Any) -> set[str]:
    """Fail closed unless the private plan has the expected dual-layer photon structure."""
    if "VARIAN" not in str(getattr(plan, "Manufacturer", "")).upper():
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIVATE_RTPLAN_MANUFACTURER: private RT Plan Varian 1 Storage requires Varian provenance."
        )
    beams = list(getattr(plan, "BeamSequence", []))
    if not beams or list(getattr(plan, "IonBeamSequence", [])):
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIVATE_RTPLAN_BEAM_SCHEMA: expected photon BeamSequence without IonBeamSequence."
        )
    device_types = {
        str(getattr(device, "RTBeamLimitingDeviceType", "") or "").upper()
        for beam in beams
        for device in getattr(beam, "BeamLimitingDeviceSequence", [])
    }
    if not {"MLCX1", "MLCX2"}.issubset(device_types):
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIVATE_RTPLAN_DUAL_LAYER_MLC_REQUIRED: MLCX1 and MLCX2 were not both present."
        )
    if not list(getattr(plan, "FractionGroupSequence", [])):
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_PRIVATE_RTPLAN_FRACTION_GROUP_REQUIRED")
    return device_types


def _primary_geometry(case: ASCENDCase) -> tuple[dict[str, Any], str]:
    current = {
        CalculationStatus.COMPLETED.value,
        CalculationStatus.COMPLETED_WITH_WARNINGS.value,
    }
    if case.layer1.calculation_status not in current or not case.layer1.result:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIMARY_LAYER1_REQUIRED: open a current validated primary LRT case first."
        )
    manifest = case.layer1.result.get("manifest") or {}
    shape = tuple((manifest.get("validated_geometry") or {}).get("shape") or ())
    try:
        payload = validated_dose_geometry_payload(manifest, shape)
    except (DoseGeometryError, TypeError, ValueError) as exc:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIMARY_GEOMETRY_INVALID: the primary Layer 1 geometry is unavailable."
        ) from exc
    return payload, canonical_hash(payload)


def _fraction_count(plan_path: Path, dose_path: Path, explicit: int | None) -> tuple[int, dict[str, Any]]:
    evidence = extract_rtplan_configuration(str(plan_path), str(dose_path))
    candidates = sorted({int(item["fractions"]) for item in evidence.get("fraction_candidates", [])})
    if explicit is not None:
        count = _positive_integer(explicit, "Auxiliary component fraction count")
        if len(candidates) == 1 and candidates[0] != count:
            raise ComponentDoseValidationError(
                "AUXILIARY_COMPONENT_FRACTION_CONFLICT: explicit fraction count differs from RTPLAN."
            )
        return count, evidence
    if len(candidates) != 1:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_FRACTION_UNRESOLVED: RTPLAN must contain one unambiguous planned fraction count."
        )
    return candidates[0], evidence


def validate_auxiliary_component_dose(
    case: ASCENDCase,
    rtdose_path: str | Path,
    rtplan_path: str | Path,
    *,
    component_id: str = "cERT",
    fraction_count: int | None = None,
    allow_primary_patient_id_mismatch: bool = False,
    patient_identity_attestation: str | None = None,
) -> dict[str, Any]:
    """Validate and atomically publish one dose-only component artifact."""
    component = str(component_id).strip()
    if not component:
        raise ComponentDoseValidationError("Auxiliary component ID must be non-empty.")
    primary_geometry, primary_geometry_hash = _primary_geometry(case)
    dose_path, dose = _read_dicom(rtdose_path, "RTDOSE", str(RTDoseStorage))
    plan_path, plan = _read_dicom(rtplan_path, "RTPLAN", SUPPORTED_RT_PLAN_STORAGE_CLASSES)
    plan_storage_class_uid = str(plan.SOPClassUID)
    private_varian_plan = plan_storage_class_uid == VARIAN_PRIVATE_RT_PLAN_STORAGE
    plan_device_types = _validate_varian_private_rtplan(plan) if private_varian_plan else set()

    expected_patient = str(case.case_id or "").strip()
    dose_patient = _required_text(dose, "PatientID", dose_path)
    plan_patient = _required_text(plan, "PatientID", plan_path)
    if dose_patient != plan_patient:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_SOURCE_PATIENT_MISMATCH: the auxiliary RTDOSE and RTPLAN must have one PatientID."
        )
    primary_patient_mismatch = not expected_patient or dose_patient != expected_patient
    attestation = str(patient_identity_attestation or "").strip()
    if primary_patient_mismatch and not allow_primary_patient_id_mismatch:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PATIENT_MISMATCH: the auxiliary RTDOSE/RTPLAN PatientID differs from the "
            "primary case. Explicit same-patient attestation is required to continue."
        )
    if primary_patient_mismatch and not attestation:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PATIENT_ID_ATTESTATION_REQUIRED: record an explicit same-patient attestation."
        )
    patient_identity_status = (
        "WARN_PRIMARY_PATIENT_ID_MISMATCH_OVERRIDDEN"
        if primary_patient_mismatch else "PASS"
    )

    dose_uid = _required_text(dose, "SOPInstanceUID", dose_path)
    plan_uid = _required_text(plan, "SOPInstanceUID", plan_path)
    references = {
        (
            str(getattr(item, "ReferencedSOPClassUID", "") or "").strip(),
            str(getattr(item, "ReferencedSOPInstanceUID", "") or "").strip(),
        )
        for item in getattr(dose, "ReferencedRTPlanSequence", [])
    }
    if (plan_storage_class_uid, plan_uid) not in references:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PLAN_LINK_MISMATCH: RTDOSE does not reference the selected RTPLAN class and instance."
        )

    if str(getattr(dose, "DoseType", "")).upper() != "PHYSICAL":
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_DOSE_TYPE: DoseType must be PHYSICAL.")
    summation_type = str(getattr(dose, "DoseSummationType", "")).upper()
    representation = SUPPORTED_SUMMATION_TYPES.get(summation_type)
    if representation is None:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_REPRESENTATION_UNSUPPORTED: DoseSummationType must be PLAN or FRACTION."
        )

    try:
        geometry = normalise_rtdose_geometry(dose, validate_pixels=True)
    except DoseGeometryError as exc:
        raise ComponentDoseValidationError(str(exc)) from exc
    serial_geometry = serialise_geometry(geometry)
    frame_uid = _required_text(dose, "FrameOfReferenceUID", dose_path)
    plan_frame_uid = str(getattr(plan, "FrameOfReferenceUID", "") or "").strip()
    if plan_frame_uid and plan_frame_uid != frame_uid:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_FRAME_MISMATCH: RTPLAN and RTDOSE FrameOfReferenceUID values differ."
        )
    source_manifest = {
        "validated_geometry": serial_geometry,
        "dose_grid": {"voxel_spacing_mm": list(map(float, geometry["spacing_zyx_mm"]))},
        "frame_of_reference_uid": frame_uid,
    }
    source_geometry = validated_dose_geometry_payload(source_manifest, tuple(geometry["shape"]))
    source_geometry_hash = canonical_hash(source_geometry)
    if source_geometry_hash != primary_geometry_hash:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_GEOMETRY_MISMATCH: cERT and primary LRT doses do not share the exact validated "
            "Frame of Reference, origin, orientation, offsets, spacing, and shape; no resampling was performed."
        )

    count, plan_evidence = _fraction_count(plan_path, dose_path, fraction_count)
    try:
        dose_gy = np.multiply(np.asarray(dose.pixel_array), float(dose.DoseGridScaling), dtype=np.float32)
    except Exception as exc:
        raise ComponentDoseValidationError(
            f"AUXILIARY_COMPONENT_DOSE_DECODE_FAILED: {exc}"
        ) from exc
    if dose_gy.ndim != 3 or tuple(dose_gy.shape) != tuple(geometry["shape"]):
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_DOSE_SHAPE_INVALID")
    if not np.isfinite(dose_gy).all() or np.any(dose_gy < 0):
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_DOSE_INVALID: physical dose must be finite and non-negative."
        )

    identifier = run_id("COMPONENT")
    safe_component = re.sub(r"[^A-Za-z0-9._-]+", "_", component) or "component"
    parent = case.root / "validated" / "components" / safe_component
    parent.mkdir(parents=True, exist_ok=True)
    cleanup_abandoned(parent)
    destination = parent / identifier
    staging = temporary_path(parent, "c")
    staging.mkdir()
    try:
        archive = staging / "component_dose.npz"
        deterministic_npz(archive, {"dose_gy": dose_gy})
        del dose_gy
        prescriptions = sorted({
            float(item["dose_gy"]) for item in plan_evidence.get("prescription_candidates", [])
        })
        prescription = prescriptions[0] if len(prescriptions) == 1 else None
        warnings = []
        if primary_patient_mismatch:
            warnings.append(
                "Primary and auxiliary PatientID values differ; the user explicitly attested that both DICOM "
                "chains belong to the same patient. Verify this identity outside ASCEND before interpreting results."
            )
        if private_varian_plan:
            warnings.append(
                "Auxiliary RTPLAN uses Varian private RT Plan Storage with validated MLCX1/MLCX2 dual-layer "
                "photon semantics; results remain provisional."
            )
        has_warnings = bool(warnings)
        result_path = destination / "component_dose_result.json"
        payload = {
            "schema_version": COMPONENT_DOSE_SCHEMA_VERSION,
            "software_version": __version__,
            "run_id": identifier,
            "status": "WARN" if has_warnings else "PASS",
            "calculation_status": (
                CalculationStatus.COMPLETED_WITH_WARNINGS.value
                if has_warnings else CalculationStatus.COMPLETED.value
            ),
            "interpretation_status": (
                "provisional" if has_warnings else "protocol_interpretable"
            ),
            "component_id": component,
            "component_type": "CERT" if component.upper() == "CERT" else "OTHER",
            "fraction_count": count,
            "dose_representation": representation,
            "dose_summation_type": summation_type,
            "prescription_gy": prescription,
            "eligibility": {"layer3_component_eligible": True},
            "manifest": {
                **source_manifest,
                "case_id": expected_patient,
                "auxiliary_patient_id": dose_patient,
                "study_uid": str(getattr(dose, "StudyInstanceUID", "") or ""),
                "rtdose_uid": dose_uid,
                "rtplan_uid": plan_uid,
                "rtplan_storage_class_uid": plan_storage_class_uid,
                "rtplan_storage_class_profile": (
                    "varian_private_dual_layer_photon"
                    if private_varian_plan else "dicom_rt_plan_storage"
                ),
                "rtplan_beam_limiting_device_types": sorted(plan_device_types),
                "component_id": component,
                "fraction_count": count,
                "dose_representation": representation,
                "dose_summation_type": summation_type,
                "geometry_identity": source_geometry,
                "geometry_hash": source_geometry_hash,
                "primary_layer1_run_id": case.layer1.run_id,
                "primary_geometry_hash": primary_geometry_hash,
                "component_dose_export": {
                    "path": str(destination / archive.name),
                    "sha256": file_hash(archive),
                    "array_key": "dose_gy",
                    "dtype": "float32",
                    "array_order": "z,y,x",
                },
                "input_file_hashes": {
                    "rtdose": file_hash(dose_path),
                    "rtplan": file_hash(plan_path),
                },
                "source_files": {"rtdose": str(dose_path), "rtplan": str(plan_path)},
                "rtplan_evidence": plan_evidence,
            },
            "validation": {
                "patient_identity": patient_identity_status,
                "rtplan_rtdose_linkage": "PASS",
                "rtplan_storage_class": (
                    "WARN_VARIAN_PRIVATE_DUAL_LAYER_RTPLAN"
                    if private_varian_plan else "PASS"
                ),
                "frame_of_reference": "PASS",
                "physical_dose_type_and_units": "PASS",
                "finite_non_negative_dose": "PASS",
                "primary_grid_compatibility": "PASS",
                "course_fraction_count": "PASS",
                "dose_representation": "PASS",
            },
            "provenance": {
                **software_identity(),
                "primary_case_root": str(case.root),
                "primary_layer1_result_path": case.layer1.result_path,
                "implicit_registration": False,
                "implicit_resampling": False,
                "anatomical_masks_source": "primary_layer1_only",
                "rtplan_storage_class_acceptance": {
                    "sop_class_uid": plan_storage_class_uid,
                    "private_class": private_varian_plan,
                    "manufacturer": str(getattr(plan, "Manufacturer", "") or ""),
                    "dual_layer_mlc_verified": private_varian_plan,
                    "ion_beam_sequence_absent": not bool(getattr(plan, "IonBeamSequence", [])),
                },
                "patient_identity_override": {
                    "applied": primary_patient_mismatch,
                    "primary_patient_id": expected_patient,
                    "auxiliary_patient_id": dose_patient,
                    "rtdose_rtplan_patient_id_match": True,
                    "attestation": attestation if primary_patient_mismatch else None,
                },
            },
            "warnings": warnings,
        }
        (staging / result_path.name).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        atomic_publish_directory(staging, destination)
        make_read_only(destination)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return {**payload, "result_path": str(result_path)}


def load_auxiliary_component_dose(result_path: str | Path) -> tuple[dict[str, Any], np.ndarray]:
    """Load and hash-verify one immutable auxiliary dose artifact."""
    source = Path(result_path).expanduser().resolve()
    if source.is_dir():
        source = source / "component_dose_result.json"
    if not source.is_file():
        raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_UNAVAILABLE")
    payload = json.loads(source.read_text(encoding="utf-8"))
    if payload.get("schema_version") != COMPONENT_DOSE_SCHEMA_VERSION:
        raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_SCHEMA_UNSUPPORTED")
    if not payload.get("eligibility", {}).get("layer3_component_eligible"):
        raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_INELIGIBLE")
    export = payload.get("manifest", {}).get("component_dose_export") or {}
    archive = Path(str(export.get("path") or ""))
    if not archive.is_file():
        archive = source.parent / "component_dose.npz"
    if not archive.is_file() or file_hash(archive) != export.get("sha256"):
        raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_HASH_MISMATCH")
    with np.load(archive, allow_pickle=False) as stored:
        if "dose_gy" not in stored:
            raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_ARRAY_MISSING")
        dose = np.asarray(stored["dose_gy"], dtype=np.float32)
    if dose.ndim != 3 or not np.isfinite(dose).all() or np.any(dose < 0):
        raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_INVALID")
    return payload, dose
