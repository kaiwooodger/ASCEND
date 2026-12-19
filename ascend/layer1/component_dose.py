"""Validated dose-only intake for auxiliary treatment components.

An auxiliary component contributes physical dose and fraction history to the
primary case.  It does not own anatomical masks, TPS-DVH bindings, or a second
ASCEND case.  The primary Layer 1 result remains the sole anatomical source.
"""

from __future__ import annotations

import json
from ascend.core.artifacts import ArtifactReference
from ascend.core.hashing import byte_hash, float32_hash, sha256
import math
import re
import shutil
from copy import deepcopy
from pathlib import Path
from typing import Any
from zipfile import ZipFile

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
from ascend.dicom.dose_resampling import DoseResamplingError, resample_physical_dose_to_primary
from ascend.layer1.coverage_scope import selected_module3_mask_keys
from ascend.layer1.artifacts import deterministic_npz
from ascend.layer1.cache import atomic_publish_directory, cleanup_abandoned, make_read_only, temporary_path
from ascend.models.case import ASCENDCase
from ascend.models.status import CalculationStatus
from ascend.core.provenance import canonical_hash, file_hash, run_id, software_identity


COMPONENT_DOSE_SCHEMA_VERSION = "ASCEND-auxiliary-component-dose-v1"
VARIAN_PRIVATE_RT_PLAN_STORAGE = "1.2.246.352.70.1.70"
SUPPORTED_RT_PLAN_STORAGE_CLASSES = {str(RTPlanStorage), VARIAN_PRIVATE_RT_PLAN_STORAGE}
SUPPORTED_SUMMATION_TYPES = {
    "PLAN": "cumulative_course_total",
    "FRACTION": "per_fraction",
}


class ComponentDoseValidationError(ValueError):
    """Report a fail-closed auxiliary component intake condition."""


def dose_voxel_sha256(dose_gy: np.ndarray) -> str:
    """Hash the physical float32 voxel field, independently of DICOM encoding."""
    return float32_hash(dose_gy)


def _primary_dose_voxel_sha256(case: ASCENDCase) -> str:
    """Hash the primary Layer 1 dose member without materialising its full array."""
    export = (case.layer1.result or {}).get("manifest", {}).get("mask_export") or {}
    archive_path = Path(str(export.get("path") or ""))
    if not ArtifactReference(archive_path, export.get("sha256")).verified():
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_PRIMARY_DOSE_UNAVAILABLE")
    try:
        with ZipFile(archive_path) as archive, archive.open("dose_gy.npy") as stream:
            version = np.lib.format.read_magic(stream)
            if version == (1, 0):
                shape, fortran_order, dtype = np.lib.format.read_array_header_1_0(stream)
            elif version == (2, 0):
                shape, fortran_order, dtype = np.lib.format.read_array_header_2_0(stream)
            else:
                raise ValueError("Unsupported primary NPY header")
            expected_shape = tuple((case.layer1.result or {}).get("manifest", {}).get("validated_geometry", {}).get("shape") or ())
            if tuple(shape) != expected_shape or fortran_order or np.dtype(dtype) != np.dtype(np.float32):
                raise ValueError("Invalid primary dose member")
            remaining = int(np.prod(shape)) * np.dtype(dtype).itemsize
            digest = sha256()
            while remaining:
                chunk = stream.read(min(8 * 1024 * 1024, remaining))
                if not chunk:
                    raise ValueError("Truncated primary dose member")
                digest.update(chunk)
                remaining -= len(chunk)
            return digest.hexdigest()
    except (OSError, KeyError, ValueError) as exc:
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_PRIMARY_DOSE_UNAVAILABLE") from exc


def _selected_module3_mask_union(case: ASCENDCase, shape: tuple[int, ...]) -> tuple[np.ndarray, dict[str, Any]]:
    """Hash-check selected Layer 1 masks and form only their analytical union."""
    layer1 = case.layer1.result or {}
    manifest = layer1.get("manifest") or {}
    keys = selected_module3_mask_keys(case, layer1)
    gtv_key = case.effective_structure_roles.get("GTV")
    if not isinstance(gtv_key, str) or gtv_key not in keys:
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_ROI_SCOPE_GTV_REQUIRED")
    inventory = manifest.get("roi_inventory") or []
    verified = {
        str(item.get("canonical_mapping"))
        for item in inventory
        if item.get("rasterisation_status") == "rasterised"
        and item.get("dvh_verification_status") == "verified"
    }
    if not keys or not keys <= verified:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_ROI_SCOPE_UNVERIFIED: every selected Module 3 ROI "
            "must have a rasterised, TPS-DVH-verified primary Layer 1 mask."
        )
    export = manifest.get("mask_export") or {}
    archive_path = Path(str(export.get("path") or ""))
    if not ArtifactReference(archive_path, export.get("sha256")).verified():
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_ROI_SCOPE_MASK_ARCHIVE_INVALID")
    union = np.zeros(shape, dtype=bool)
    hashes: dict[str, str] = {}
    with np.load(archive_path, allow_pickle=False) as archive:
        for key in sorted(keys):
            if key not in archive:
                raise ComponentDoseValidationError(f"AUXILIARY_COMPONENT_ROI_SCOPE_MASK_MISSING: {key}")
            mask = np.asarray(archive[key], dtype=bool)
            if mask.shape != shape:
                raise ComponentDoseValidationError(f"AUXILIARY_COMPONENT_ROI_SCOPE_MASK_SHAPE_INVALID: {key}")
            digest = byte_hash(np.ascontiguousarray(mask, dtype=np.uint8))
            expected = (export.get("structures") or {}).get(key, {}).get("mask_sha256")
            if not expected or digest != expected:
                raise ComponentDoseValidationError(f"AUXILIARY_COMPONENT_ROI_SCOPE_MASK_HASH_INVALID: {key}")
            hashes[key] = digest
            union |= mask
            del mask
    if not union.any():
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_ROI_SCOPE_EMPTY")
    return union, {
        "primary_layer1_run_id": case.layer1.run_id,
        "primary_layer1_result_sha256": file_hash(Path(case.layer1.result_path or "")),
        "primary_mask_archive_sha256": export["sha256"],
        "selected_mask_sha256": hashes,
        "selected_mask_voxels": int(np.count_nonzero(union)),
    }


def verify_roi_scoped_component_for_case(case: ASCENDCase, payload: dict[str, Any]) -> bool:
    """Reject stale ROI-scoped cERT dose after mask or analysis-selection changes."""
    qa = (payload.get("provenance") or {}).get("resampling_qa") or {}
    if qa.get("coverage_mode") != "selected_module3_rois_only":
        return False
    scope = (payload.get("provenance") or {}).get("roi_coverage_scope") or {}
    manifest = (case.layer1.result or {}).get("manifest") or {}
    result_path = Path(case.layer1.result_path or "")
    keys = selected_module3_mask_keys(case, case.layer1.result or {})
    hashes = {
        key: (manifest.get("mask_export") or {}).get("structures", {}).get(key, {}).get("mask_sha256")
        for key in keys
    }
    if (
        not scope
        or not result_path.is_file()
        or scope.get("primary_layer1_run_id") != case.layer1.run_id
        or scope.get("primary_layer1_result_sha256") != file_hash(result_path)
        or scope.get("primary_mask_archive_sha256") != (manifest.get("mask_export") or {}).get("sha256")
        or scope.get("selected_mask_sha256") != hashes
    ):
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_ROI_SCOPE_STALE: current Module 3 ROI selection or primary "
            "Layer 1 masks differ from the cERT coverage validation. Re-add cERT after finalising the ROIs."
        )
    return True


def same_numeric_dose_grid(first: dict[str, Any], second: dict[str, Any]) -> bool:
    """Compare an already validated grid while excluding only its frame UID."""
    return {
        key: value for key, value in first.items() if key != "frame_of_reference_uid"
    } == {
        key: value for key, value in second.items() if key != "frame_of_reference_uid"
    }


_GRID_FIELDS = ("origin", "row_dir", "col_dir", "normal", "offsets", "spacing", "spacing_zyx_mm", "shape")


def auxiliary_grid_differences(case: ASCENDCase, rtdose_path: str | Path) -> list[str]:
    """Header-only preflight for explicit workstation resampling consent."""
    primary, _ = _primary_geometry(case)
    source = Path(rtdose_path).expanduser().resolve()
    try:
        dose = pydicom.dcmread(source, stop_before_pixels=True)
        geometry = normalise_rtdose_geometry(dose, validate_pixels=False)
        manifest = {
            "validated_geometry": serialise_geometry(geometry),
            "dose_grid": {"voxel_spacing_mm": list(map(float, geometry["spacing_zyx_mm"]))},
            "frame_of_reference_uid": str(getattr(dose, "FrameOfReferenceUID", "") or ""),
        }
        candidate = validated_dose_geometry_payload(manifest, tuple(geometry["shape"]))
    except (OSError, ValueError, DoseGeometryError, pydicom.errors.InvalidDicomError) as exc:
        raise ComponentDoseValidationError(f"AUXILIARY_COMPONENT_GRID_PREFLIGHT_FAILED: {exc}") from exc
    return [key for key in _GRID_FIELDS if candidate.get(key) != primary.get(key)]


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


def _referenced_plan_identities(dose: Any) -> set[tuple[str, str]]:
    return {
        (
            str(getattr(item, "ReferencedSOPClassUID", "") or "").strip(),
            str(getattr(item, "ReferencedSOPInstanceUID", "") or "").strip(),
        )
        for item in getattr(dose, "ReferencedRTPlanSequence", [])
    }


def find_referenced_rtplan_in_dose_directory(rtdose_path: str | Path) -> Path | None:
    """Select a same-directory RTPLAN only when its DICOM identity matches the RTDOSE."""
    dose_path = Path(rtdose_path).expanduser().resolve()
    if not dose_path.is_file():
        return None
    try:
        dose = pydicom.dcmread(
            dose_path, stop_before_pixels=True,
            specific_tags=["Modality", "ReferencedRTPlanSequence"],
        )
        if str(getattr(dose, "Modality", "")).upper() != "RTDOSE":
            return None
        references = _referenced_plan_identities(dose)
        if not references:
            return None
        candidates = sorted(
            path for path in dose_path.parent.iterdir()
            if path.is_file() and path.suffix.lower() == ".dcm"
            and (path.name.upper().startswith("RP") or "PLAN" in path.name.upper())
        )
    except (OSError, ValueError, pydicom.errors.InvalidDicomError):
        return None
    matches: list[Path] = []
    for candidate in candidates:
        try:
            plan = pydicom.dcmread(
                candidate, stop_before_pixels=True,
                specific_tags=["Modality", "SOPClassUID", "SOPInstanceUID"],
            )
        except (OSError, ValueError, pydicom.errors.InvalidDicomError):
            continue
        identity = (str(getattr(plan, "SOPClassUID", "")), str(getattr(plan, "SOPInstanceUID", "")))
        if str(getattr(plan, "Modality", "")).upper() == "RTPLAN" and identity in references:
            matches.append(candidate)
    return matches[0] if len(matches) == 1 else None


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
    resample_to_primary: bool = False,
    allow_roi_scoped_coverage: bool = False,
    allow_frame_of_reference_mismatch: bool = False,
    frame_identity_attestation: str | None = None,
) -> dict[str, Any]:
    """Validate and atomically publish one dose-only component artifact."""
    component = str(component_id).strip()
    if not component:
        raise ComponentDoseValidationError("Auxiliary component ID must be non-empty.")
    if allow_roi_scoped_coverage and (component.upper() != "CERT" or not resample_to_primary):
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_ROI_SCOPE_INVALID: ROI-scoped coverage is available only for "
            "explicit managed cERT resampling."
        )
    primary_geometry, primary_geometry_hash = _primary_geometry(case)
    dose_path, dose = _read_dicom(rtdose_path, "RTDOSE", str(RTDoseStorage))
    plan_path, plan = _read_dicom(rtplan_path, "RTPLAN", SUPPORTED_RT_PLAN_STORAGE_CLASSES)
    plan_storage_class_uid = str(plan.SOPClassUID)
    private_varian_plan = plan_storage_class_uid == VARIAN_PRIVATE_RT_PLAN_STORAGE
    plan_device_types = _validate_varian_private_rtplan(plan) if private_varian_plan else set()

    expected_patient, dose_patient, plan_patient, primary_patient_mismatch, attestation, patient_identity_status = _validate_patient_identity(case, dose, plan, dose_path, plan_path, allow_primary_patient_id_mismatch, patient_identity_attestation)
    dose_uid, plan_uid, primary_manifest = _validate_source_identity(case, dose, plan, dose_path, plan_path, plan_storage_class_uid)
    summation_type, representation = _dose_representation(dose)

    geometry, serial_geometry, frame_uid, plan_frame_uid = _validated_source_grid(dose, plan, dose_path)
    source_manifest = {
        "validated_geometry": serial_geometry,
        "dose_grid": {"voxel_spacing_mm": list(map(float, geometry["spacing_zyx_mm"]))},
        "frame_of_reference_uid": frame_uid,
    }
    source_geometry = validated_dose_geometry_payload(source_manifest, tuple(geometry["shape"]))
    source_geometry_hash = canonical_hash(source_geometry)
    same_grid, use_resampling, frame_uid_mismatch, frame_attestation = _resampling_policy(source_geometry, primary_geometry, resample_to_primary, frame_uid, frame_identity_attestation, component, allow_frame_of_reference_mismatch)
    output_manifest = (
        {
            "validated_geometry": deepcopy(primary_manifest["validated_geometry"]),
            "dose_grid": {"voxel_spacing_mm": list(primary_geometry["spacing_zyx_mm"])},
            "frame_of_reference_uid": primary_geometry["frame_of_reference_uid"],
        }
        if use_resampling else source_manifest
    )
    output_geometry = primary_geometry if use_resampling else source_geometry
    output_geometry_hash = primary_geometry_hash if use_resampling else source_geometry_hash
    if frame_uid_mismatch and not use_resampling and component.upper() != "CERT":
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_FRAME_MISMATCH: only managed cERT intake permits an assumed "
            "FrameOfReferenceUID mismatch on an exactly matching numerical dose grid."
        )

    count, plan_evidence = _fraction_count(plan_path, dose_path, fraction_count)
    dose_gy, source_voxel_hash, primary_voxel_hash = _decode_auxiliary_dose(case, dose, geometry)
    identifier = run_id("COMPONENT")
    safe_component = re.sub(r"[^A-Za-z0-9._-]+", "_", component) or "component"
    parent = case.root / "validated" / "components" / safe_component
    parent.mkdir(parents=True, exist_ok=True)
    cleanup_abandoned(parent)
    destination = parent / identifier
    staging = temporary_path(parent, "c")
    staging.mkdir()
    try:
        resampling_qa: dict[str, Any] | None = None
        roi_coverage_scope: dict[str, Any] | None = None
        if use_resampling:
            dose_gy, resampling_qa, roi_coverage_scope = _resample_component(case, dose_gy, source_geometry, primary_geometry, staging, frame_uid_mismatch and allow_frame_of_reference_mismatch, allow_roi_scoped_coverage)
            resampling_qa["source_geometry_hash"] = source_geometry_hash
            resampling_qa["target_geometry_hash"] = primary_geometry_hash
            resampling_qa["source_dose_voxel_sha256"] = source_voxel_hash
            if roi_coverage_scope is not None:
                resampling_qa["selected_roi_mask_count"] = len(roi_coverage_scope["selected_mask_sha256"])
                resampling_qa["selected_roi_mask_voxels"] = roi_coverage_scope["selected_mask_voxels"]
        voxel_hash = dose_voxel_sha256(dose_gy)
        if voxel_hash == primary_voxel_hash:
            raise ComponentDoseValidationError(
                "AUXILIARY_COMPONENT_PRIMARY_DOSE_REUSED: resampled cERT and LRT dose voxels are identical."
            )
        archive = staging / "component_dose.npz"
        deterministic_npz(archive, {"dose_gy": dose_gy})
        if use_resampling:
            dose_gy.flush()
            mapped_file = dose_gy._mmap
            del dose_gy
            mapped_file.close()
            (staging / "resampled_dose.npy").unlink()
        else:
            del dose_gy
        prescriptions = sorted({
            float(item["dose_gy"]) for item in plan_evidence.get("prescription_candidates", [])
        })
        prescription = prescriptions[0] if len(prescriptions) == 1 else None
        warnings = _component_warnings(primary_patient_mismatch, frame_uid_mismatch, use_resampling, resampling_qa, roi_coverage_scope, private_varian_plan)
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
            "dose_per_fraction_gy": prescription / count if prescription is not None else None,
            "eligibility": {"layer3_component_eligible": True},
            "manifest": {
                **output_manifest,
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
                "geometry_identity": output_geometry,
                "geometry_hash": output_geometry_hash,
                "source_geometry_identity": source_geometry,
                "source_geometry_hash": source_geometry_hash,
                "frame_uid_assumption_applied": frame_uid_mismatch,
                "dose_voxel_sha256": voxel_hash,
                "stored_dose_is_resampled": use_resampling,
                "source_dose_voxel_sha256": source_voxel_hash,
                "primary_dose_voxel_sha256": primary_voxel_hash,
                "primary_layer1_run_id": case.layer1.run_id,
                "primary_geometry_hash": primary_geometry_hash,
                "component_dose_export": {
                    "path": str(destination / archive.name),
                    "sha256": file_hash(archive),
                    "array_key": "dose_gy",
                    "dtype": "float32",
                    "array_order": "z,y,x",
                },
                "dose_availability_export": (
                    {
                        "path": str(destination / "dose_availability.npy"),
                        "sha256": file_hash(staging / "dose_availability.npy"),
                        "shape": list(primary_geometry["shape"]),
                        "array_order": "z,y,x",
                        "unavailable_value": 0,
                    }
                    if roi_coverage_scope is not None else None
                ),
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
                "frame_of_reference": (
                    "WARN_PRIMARY_FRAME_UID_IDENTITY_ATTESTED" if frame_uid_mismatch and use_resampling
                    else "WARN_PRIMARY_FRAME_UID_ASSUMED" if frame_uid_mismatch else "PASS"
                ),
                "physical_dose_type_and_units": "PASS",
                "finite_non_negative_dose": "PASS",
                "primary_grid_compatibility": (
                    "WARN_ROI_SCOPED_RESAMPLING" if roi_coverage_scope is not None
                    else "WARN_EXPLICIT_RESAMPLING_TO_PRIMARY_GRID" if use_resampling else "PASS_NUMERIC_GRID_EXACT"
                ),
                "resampling": (
                    "WARN_EXPLICIT_TRILINEAR_ROI_SCOPED_RESEARCH" if roi_coverage_scope is not None
                    else "WARN_EXPLICIT_TRILINEAR_RESEARCH" if use_resampling else "NOT_APPLIED"
                ),
                "distinct_primary_dose_and_plan_uids": "PASS",
                "distinct_primary_dose_voxel_hash": "PASS",
                "course_fraction_count": "PASS",
                "dose_representation": "PASS",
            },
            "provenance": {
                **software_identity(),
                "primary_case_root": str(case.root),
                "primary_layer1_result_path": case.layer1.result_path,
                "implicit_registration": False,
                "implicit_resampling": False,
                "explicit_resampling": use_resampling,
                "resampling_qa": resampling_qa,
                "roi_coverage_scope": roi_coverage_scope,
                "frame_uid_assumption": {
                    "applied": frame_uid_mismatch,
                    "scope": "auxiliary_component_dose_intake_only",
                    "primary_frame_of_reference_uid": primary_geometry.get("frame_of_reference_uid"),
                    "auxiliary_frame_of_reference_uid": frame_uid,
                    "numerical_grid_exact": same_grid,
                    "identity_transform_attested": bool(use_resampling and frame_uid_mismatch),
                    "attestation": frame_attestation if use_resampling and frame_uid_mismatch else None,
                },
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
    if not ArtifactReference(archive, export.get("sha256")).verified():
        raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_HASH_MISMATCH")
    with np.load(archive, allow_pickle=False) as stored:
        if "dose_gy" not in stored:
            raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_ARRAY_MISSING")
        dose = np.asarray(stored["dose_gy"], dtype=np.float32)
    if dose.ndim != 3 or not np.isfinite(dose).all() or np.any(dose < 0):
        raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_INVALID")
    qa = (payload.get("provenance") or {}).get("resampling_qa") or {}
    if qa.get("coverage_mode") == "selected_module3_rois_only":
        availability_export = payload.get("manifest", {}).get("dose_availability_export") or {}
        availability_path = Path(str(availability_export.get("path") or ""))
        if not ArtifactReference(availability_path, availability_export.get("sha256")).verified():
            raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_AVAILABILITY_HASH_MISMATCH")
        availability = np.load(availability_path, mmap_mode="r", allow_pickle=False)
        try:
            if availability.shape != dose.shape or availability.dtype != np.uint8:
                raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_AVAILABILITY_INVALID")
            for plane in range(dose.shape[0]):
                valid = availability[plane]
                if np.any((valid != 0) & (valid != 1)) or np.any(dose[plane][valid == 0] != 0):
                    raise ComponentDoseValidationError("BIOLOGICAL_COMPONENT_DOSE_AVAILABILITY_INVALID")
        finally:
            availability._mmap.close()
    return payload, dose


def _validate_patient_identity(case: ASCENDCase, dose: Any, plan: Any, dose_path: Path, plan_path: Path, allow_primary_patient_id_mismatch: bool, patient_identity_attestation: str | None) -> tuple[str, str, str, bool, str, str]:
    """Require a consistent source PatientID and explicit attestation for a primary mismatch.

    Returns source identifiers and the unchanged provenance status. The source
    pair may never disagree; attestation applies only against the primary case.
    ComponentDoseValidationError retains the original code and check order."""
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
    return expected_patient, dose_patient, plan_patient, primary_patient_mismatch, attestation, patient_identity_status


def _validate_source_identity(case: ASCENDCase, dose: Any, plan: Any, dose_path: Path, plan_path: Path, plan_storage_class_uid: str) -> tuple[str, str, dict[str, Any]]:
    """Require distinct auxiliary objects linked to the selected RTPLAN.

    The current primary plan UID and file hash are checked before dose decoding.
    This does not infer registration or accept a reused primary dose. DICOM read
    errors and identity failures retain their existing controlled exceptions."""
    dose_uid = _required_text(dose, "SOPInstanceUID", dose_path)
    plan_uid = _required_text(plan, "SOPInstanceUID", plan_path)
    primary_manifest = (case.layer1.result or {}).get("manifest") or {}
    primary_plan_uid = str(primary_manifest.get("rtplan_uid") or "")
    selected_primary_path = Path(str(case.selected_objects.get("rtplan") or ""))
    if selected_primary_path.is_file():
        try:
            selected_primary_plan = pydicom.dcmread(
                selected_primary_path, stop_before_pixels=True, specific_tags=["SOPInstanceUID"],
            )
        except (OSError, ValueError, pydicom.errors.InvalidDicomError) as exc:
            raise ComponentDoseValidationError(
                f"AUXILIARY_COMPONENT_PRIMARY_PLAN_UNREADABLE: {selected_primary_path}"
            ) from exc
        selected_primary_uid = str(getattr(selected_primary_plan, "SOPInstanceUID", "") or "")
        if selected_primary_uid != primary_plan_uid:
            raise ComponentDoseValidationError(
                "AUXILIARY_COMPONENT_PRIMARY_VALIDATION_STALE: selected primary RTPLAN "
                f"{selected_primary_path} has UID {selected_primary_uid}, but validated Layer 1 records "
                f"UID {primary_plan_uid}. Revalidate the selected LRT DICOM chain before adding cERT."
            )
    references = _referenced_plan_identities(dose)
    if (plan_storage_class_uid, plan_uid) not in references:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PLAN_LINK_MISMATCH: the selected cERT RTDOSE does not reference the "
            f"selected RTPLAN. RTDOSE: {dose_path} (references {sorted(references)}); "
            f"selected RTPLAN: {plan_path} (class {plan_storage_class_uid}, UID {plan_uid}); "
            f"validated primary LRT RTPLAN UID: {primary_plan_uid}. Select the RTPLAN referenced by this RTDOSE."
        )
    if dose_uid == str(primary_manifest.get("rtdose_uid") or ""):
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIMARY_DOSE_REUSED: cERT RTDOSE SOP Instance UID "
            f"{dose_uid} equals the validated primary LRT RTDOSE UID ({dose_path})."
        )
    if plan_uid == primary_plan_uid:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIMARY_PLAN_REUSED: cERT RTPLAN SOP Instance UID "
            f"{plan_uid} equals the validated primary LRT RTPLAN UID ({plan_path}). "
            "The two plans cannot be distinguished by their DICOM identity."
        )
    if file_hash(dose_path) == (primary_manifest.get("input_file_hashes") or {}).get("rtdose"):
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_PRIMARY_DOSE_REUSED: cERT RTDOSE file duplicates primary LRT.")
    return dose_uid, plan_uid, primary_manifest


def _decode_auxiliary_dose(case: ASCENDCase, dose: Any, geometry: dict[str, Any]) -> tuple[np.ndarray, str, str]:
    """Decode physical Gy once as float32 and reject invalid or reused voxel fields.

    The multiplication order, shape check and voxel hash are unchanged. The
    returned array is owned by the caller; no additional full-volume copy is
    introduced. Decode failures remain ComponentDoseValidationError instances."""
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
    source_voxel_hash = dose_voxel_sha256(dose_gy)
    primary_voxel_hash = _primary_dose_voxel_sha256(case)
    if source_voxel_hash == primary_voxel_hash:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_PRIMARY_DOSE_REUSED: cERT and LRT physical dose voxel hashes are identical."
        )
    return dose_gy, source_voxel_hash, primary_voxel_hash


def _dose_representation(dose):
    """Require physical dose with a supported plan or fraction representation."""
    if str(getattr(dose, "DoseType", "")).upper() != "PHYSICAL":
        raise ComponentDoseValidationError("AUXILIARY_COMPONENT_DOSE_TYPE: DoseType must be PHYSICAL.")
    summation_type = str(getattr(dose, "DoseSummationType", "")).upper()
    representation = SUPPORTED_SUMMATION_TYPES.get(summation_type)
    if representation is None:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_REPRESENTATION_UNSUPPORTED: DoseSummationType must be PLAN or FRACTION."
        )
    return summation_type, representation


def _validated_source_grid(dose, plan, dose_path):
    """Check pixel geometry and reject inconsistent plan and dose frames."""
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
    return geometry, serial_geometry, frame_uid, plan_frame_uid


def _component_warnings(primary_patient_mismatch, frame_uid_mismatch, use_resampling, resampling_qa, roi_coverage_scope, private_varian_plan):
    """Preserve explicit identity, interpolation and limited-coverage cautions."""
    warnings = []
    if primary_patient_mismatch:
        warnings.append(
            "Primary and auxiliary PatientID values differ; the user explicitly attested that both DICOM "
            "chains belong to the same patient. Verify this identity outside ASCEND before interpreting results."
        )
    if frame_uid_mismatch:
        if use_resampling:
            warnings.append(
                "Primary LRT and auxiliary cERT FrameOfReferenceUID values differ. The user explicitly "
                "attested that both doses use the same CT patient-coordinate system. An identity transform "
                "was assumed for this managed cERT intake; no image registration was performed. "
                "Independent CT, contour, dose and DVH QA is required before interpretation."
            )
        else:
            warnings.append(
                "Primary LRT and auxiliary cERT FrameOfReferenceUID values differ. Only their numerical dose-grid "
                "coordinates match; shared patient coordinates are assumed for this auxiliary cERT intake. "
                "No registration or resampling was performed."
            )
    if use_resampling and resampling_qa is not None:
        coordinate_context = (
            "user-attested shared CT patient coordinates"
            if frame_uid_mismatch else "the same Frame of Reference"
        )
        if roi_coverage_scope is not None:
            warnings.append(
                "Auxiliary cERT dose was resampled only for currently selected Module 3 ROIs. "
                "Every selected ROI voxel was inside the cERT source grid; exterior primary-grid voxels "
                "are unavailable and contain a zero numerical placeholder, not a physical dose. "
                "Full-volume biological maps, map export and Layer 3.2 are blocked. "
                "Changing the selected ROIs or primary masks invalidates this component. "
                "Independent TPS dose and DVH QA is required; clinical validation is not established."
            )
        else:
            warnings.append(
                f"Auxiliary cERT dose was explicitly trilinearly resampled onto the primary LRT grid using "
                f"{coordinate_context}. "
                f"{resampling_qa['extrapolated_target_fraction']:.3%} of target voxels used bounded nearest-edge "
                "support (maximum source-face dose "
                f"{resampling_qa['maximum_dose_on_touched_source_faces_gy']:.3f} Gy). "
                "This research interpolation requires independent patient-specific TPS dose and DVH QA; "
                "clinical validation is not established."
            )
    if private_varian_plan:
        warnings.append(
            "Auxiliary RTPLAN uses Varian private RT Plan Storage with validated MLCX1/MLCX2 dual-layer "
            "photon semantics; results remain provisional."
        )
    return warnings


def _resample_component(case, dose_gy, source_geometry, primary_geometry, staging, attested_frame, allow_roi_scoped_coverage):
    """Retry only an insufficient-coverage failure with an explicitly permitted ROI scope."""
    roi_coverage_scope = None
    try:
        dose_gy, resampling_qa = resample_physical_dose_to_primary(
            dose_gy, source_geometry, primary_geometry, staging / "resampled_dose.npy",
            allow_attested_identity_frame=attested_frame,
        )
    except DoseResamplingError as exc:
        if not allow_roi_scoped_coverage or not str(exc).startswith("AUXILIARY_COMPONENT_RESAMPLING_COVERAGE_INSUFFICIENT"):
            raise ComponentDoseValidationError(str(exc)) from exc
        selected_union, roi_coverage_scope = _selected_module3_mask_union(case, tuple(primary_geometry["shape"]))
        try:
            dose_gy, resampling_qa = resample_physical_dose_to_primary(
                dose_gy, source_geometry, primary_geometry, staging / "resampled_dose.npy",
                allow_attested_identity_frame=attested_frame,
                required_roi_mask=selected_union,
                availability_path=staging / "dose_availability.npy",
            )
        except DoseResamplingError as scoped_exc:
            raise ComponentDoseValidationError(str(scoped_exc)) from scoped_exc
        finally:
            del selected_union
    return dose_gy, resampling_qa, roi_coverage_scope


def _resampling_policy(source_geometry, primary_geometry, resample_to_primary, frame_uid, frame_identity_attestation, component, allow_frame_of_reference_mismatch):
    """A numeric grid match and a shared frame are separate evidence requirements."""
    same_grid = same_numeric_dose_grid(source_geometry, primary_geometry)
    different_fields = [key for key in _GRID_FIELDS if source_geometry.get(key) != primary_geometry.get(key)]
    use_resampling = bool(not same_grid and resample_to_primary)
    if not same_grid and not use_resampling:
        raise ComponentDoseValidationError(
            "AUXILIARY_COMPONENT_GEOMETRY_MISMATCH: cERT and primary LRT dose grids differ in "
            f"{', '.join(different_fields)} (LRT shape {primary_geometry.get('shape')}, "
            f"cERT shape {source_geometry.get('shape')}). No resampling was performed; explicit consent is required."
        )
    primary_frame_uid = str(primary_geometry.get("frame_of_reference_uid") or "")
    frame_uid_mismatch = frame_uid != primary_frame_uid
    frame_attestation = str(frame_identity_attestation or "").strip()
    if use_resampling and frame_uid_mismatch:
        if component.upper() != "CERT" or not allow_frame_of_reference_mismatch:
            raise ComponentDoseValidationError(
                "AUXILIARY_COMPONENT_RESAMPLING_FRAME_MISMATCH: differing FrameOfReferenceUID values "
                "require an explicit same-CT identity exception for managed cERT. No registration was performed."
            )
        if not frame_attestation:
            raise ComponentDoseValidationError(
                "AUXILIARY_COMPONENT_FRAME_IDENTITY_ATTESTATION_REQUIRED: independently confirm that "
                "the primary LRT and cERT doses use the same CT patient-coordinate system."
            )
    return same_grid, use_resampling, frame_uid_mismatch, frame_attestation
