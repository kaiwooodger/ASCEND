"""Validated biological-threshold RTSTRUCT export.

The exporter is deliberately downstream of ASCEND's scientific services.  It
loads hash-verified voxel fields, samples them on the selected classic CT
planes in DICOM patient LPS coordinates, and emits a new derived RTSTRUCT.  It
never edits the source structure set and never treats a display mesh as
scientific input.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
from ascend.core.hashing import byte_hash
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
from typing import Any, Literal

import numpy as np
import pydicom
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import ExplicitVRLittleEndian, PYDICOM_IMPLEMENTATION_UID, RTStructureSetStorage, generate_uid
from scipy.ndimage import binary_erosion, distance_transform_edt, map_coordinates
from skimage.measure import find_contours

from ascend import __version__
from ascend.dicom.contours import validate_selected_contours
from ascend.dicom.geometry import validate_classic_image_series
from ascend.visualization.spatial_biology import world_to_voxel_lps
from ascend.layer3.lq.service import Layer31Service
from ascend.models.case import ASCENDCase
from ascend.scientific.legacy.layer1_validated import polygon_fill
from ascend.core.provenance import file_hash


EXPORT_SCHEMA_VERSION = "ASCEND-BIO-RTSTRUCT-v1.0"
EXPORT_ALGORITHM_VERSION = "ASCEND-CT-plane-biological-contours-v1.0"
_CURRENT = {"completed", "completed_with_warnings"}
_STUDY_REFERENCE_SOP_CLASS_UID = "1.2.840.10008.3.1.2.3.1"


@dataclass(frozen=True)
class BiologicalFieldDefinition:
    """Describe one exportable authoritative ASCEND biological field."""

    field_id: str
    label: str
    units: str
    source_layer: str
    default_operator: Literal["ge", "le"]
    interpretation: str
    research_warning: str


FIELD_DEFINITIONS: dict[str, BiologicalFieldDefinition] = {
    "layer31_mlq_survival": BiologicalFieldDefinition(
        "layer31_mlq_survival", "Layer 3.1 tumour MLQ surviving fraction", "fraction", "Layer 3.1", "le",
        "Lower values represent stronger modelled direct radiation effect.",
        "Model-derived surviving fraction; not tumour control probability or a clinical outcome.",
    ),
    "layer31_mlq_effect": BiologicalFieldDefinition(
        "layer31_mlq_effect", "Layer 3.1 accumulated MLQ effect -ln(SF)", "dimensionless effect", "Layer 3.1", "ge",
        "Higher values represent stronger modelled direct radiation effect.",
        "Provisional high-dose radiobiological model output; not clinically calibrated.",
    ),
    "layer32_final_survival": BiologicalFieldDefinition(
        "layer32_final_survival", "Layer 3.2 final modelled surviving fraction", "fraction", "Layer 3.2", "le",
        "Configured local plus non-local model surviving fraction.",
        "Hypothesis-generating no-vascular-sink research model; not a clinical outcome.",
    ),
    "layer32_final_effect_equivalent": BiologicalFieldDefinition(
        "layer32_final_effect_equivalent", "Layer 3.2 final biological effect-equivalent field", "Gy-equivalent", "Layer 3.2", "ge",
        "Single-exposure LQ inversion of final model survival; higher values indicate greater modelled effect.",
        "Not absorbed dose and not suitable for dose prescription or clinical constraint evaluation.",
    ),
    "layer32_additional_reduction": BiologicalFieldDefinition(
        "layer32_additional_reduction", "Layer 3.2 additional modelled survival reduction", "% relative to LQ baseline", "Layer 3.2", "ge",
        "Relative survival reduction attributed to the configured non-local model.",
        "Not toxicity, measured cell kill, or probability of biological response.",
    ),
    "layer32_scaled_nonlocal_effect": BiologicalFieldDefinition(
        "layer32_scaled_nonlocal_effect", "Layer 3.2 scaled non-local effect sH", "dimensionless effect", "Layer 3.2", "ge",
        "Configured non-local log-survival decrement.",
        "Hypothesis-generating model field; not measured concentration, dose, toxicity, or clinical risk.",
    ),
    "layer32_nonlocal_exposure": BiologicalFieldDefinition(
        "layer32_nonlocal_exposure", "Layer 3.2 cumulative non-local mediator exposure H", "dimensionless", "Layer 3.2", "ge",
        "Time-integrated weighted exposure to the configured ROS-like and cytokine-like fields.",
        "Hypothesis-generating model field; not a measured biomarker or clinical endpoint.",
    ),
}

_FIELD_CODES = {
    "layer31_mlq_survival": "AS_SF",
    "layer31_mlq_effect": "AS_EFF",
    "layer32_final_survival": "AS_TSF",
    "layer32_final_effect_equivalent": "AS_BEQD",
    "layer32_additional_reduction": "AS_NLR",
    "layer32_scaled_nonlocal_effect": "AS_SH",
    "layer32_nonlocal_exposure": "AS_H",
}

_FIELD_SHORT_LABELS = {
    "layer31_mlq_survival": "L3.1 MLQ survival",
    "layer31_mlq_effect": "L3.1 MLQ effect",
    "layer32_final_survival": "L3.2 final survival",
    "layer32_final_effect_equivalent": "L3.2 effect-equivalent",
    "layer32_additional_reduction": "L3.2 addl survival reduction",
    "layer32_scaled_nonlocal_effect": "L3.2 scaled nonlocal effect",
    "layer32_nonlocal_exposure": "L3.2 nonlocal exposure",
}


@dataclass(frozen=True)
class LoadedBiologicalField:
    """Bind a verified voxel field to geometry, domain, and provenance."""

    definition: BiologicalFieldDefinition
    values: np.ndarray
    geometry: dict[str, Any]
    gtv_mask: np.ndarray
    source_run_id: str
    source_artifact_path: str
    source_artifact_sha256: str
    model_provenance: dict[str, Any]


@dataclass(frozen=True)
class BiologicalRTStructExport:
    """Return the three validated files produced by one export operation."""

    rtstruct_path: Path
    manifest_path: Path
    validation_path: Path
    manifest: dict[str, Any]


def available_biological_rtstruct_fields(case: ASCENDCase) -> list[BiologicalFieldDefinition]:
    """Return fields backed by current stored ASCEND results."""
    available: list[BiologicalFieldDefinition] = []
    if case.layer3_1.calculation_status in _CURRENT and case.layer3_1.result:
        branch = case.layer3_1.result.get("layer3_1b_high_dose_sfrt_response") or {}
        artifact = branch.get("artifacts") or {}
        if artifact.get("survival_fields_path") or branch.get("applicability_status") == "APPLICABLE":
            available.extend((FIELD_DEFINITIONS["layer31_mlq_survival"], FIELD_DEFINITIONS["layer31_mlq_effect"]))
    if case.layer3_2.calculation_status in _CURRENT and case.layer3_2.result:
        available.extend(FIELD_DEFINITIONS[key] for key in (
            "layer32_final_survival", "layer32_final_effect_equivalent", "layer32_additional_reduction",
            "layer32_scaled_nonlocal_effect", "layer32_nonlocal_exposure",
        ))
    return available


def _verified_archive(path_value: Any, expected_hash: Any, fallback: Path | None = None) -> Path:
    """Reject missing or modified archives before loading voxel data."""
    path = Path(str(path_value or ""))
    if not path.is_file() and fallback is not None:
        path = fallback
    if not path.is_file():
        raise ValueError("BIOLOGICAL_RTSTRUCT_FIELD_ARCHIVE_MISSING")
    if not expected_hash or file_hash(path) != str(expected_hash):
        raise ValueError("BIOLOGICAL_RTSTRUCT_FIELD_ARCHIVE_HASH_MISMATCH")
    return path


def _native_gtv_mask(case: ASCENDCase) -> np.ndarray:
    """Load the validated native tumour mask for restricting field export."""
    manifest = (case.layer1.result or {}).get("manifest") or {}
    export = manifest.get("mask_export") or {}
    archive = _verified_archive(export.get("path"), export.get("sha256"))
    candidates = []
    role = case.effective_structure_roles.get("GTV") or case.configuration.structure_roles.get("GTV")
    if isinstance(role, str):
        candidates.append(role)
    candidates.append("GTV")
    with np.load(archive, allow_pickle=False) as stored:
        key = next((item for item in candidates if item in stored.files), None)
        if key is None:
            raise ValueError("BIOLOGICAL_RTSTRUCT_GTV_MASK_MISSING")
        return np.asarray(stored[key], dtype=bool)


def load_biological_rtstruct_field(case: ASCENDCase, field_id: str) -> LoadedBiologicalField:
    """Load one authoritative field without accepting viewer-derived meshes."""
    if field_id not in FIELD_DEFINITIONS:
        raise ValueError(f"BIOLOGICAL_RTSTRUCT_FIELD_UNSUPPORTED: {field_id}")
    definition = FIELD_DEFINITIONS[field_id]
    if field_id.startswith("layer31_"):
        if case.layer3_1.calculation_status not in _CURRENT:
            raise ValueError("BIOLOGICAL_RTSTRUCT_REQUIRES_CURRENT_LAYER31")
        result = case.layer3_1.result or {}
        branch = result.get("layer3_1b_high_dose_sfrt_response") or {}
        artifact = branch.get("artifacts") or {}
        if not artifact.get("survival_fields_path"):
            result = Layer31Service().materialise_visualisation_fields(case)
            branch = result.get("layer3_1b_high_dose_sfrt_response") or {}
            artifact = branch.get("artifacts") or {}
        path = _verified_archive(artifact.get("survival_fields_path"), artifact.get("survival_fields_sha256"))
        with np.load(path, allow_pickle=False) as stored:
            survival = np.asarray(stored["voxel_survival_MLQ"], dtype=np.float32)
            gtv = np.asarray(stored["GTV_mask"], dtype=bool) if "GTV_mask" in stored.files else _native_gtv_mask(case)
        values = survival if field_id == "layer31_mlq_survival" else -np.log(
            np.clip(survival, np.finfo(np.float32).tiny, 1.0)
        ).astype(np.float32)
        geometry = dict(((case.layer1.result or {}).get("manifest") or {}).get("validated_geometry") or {})
        provenance = {
            "formalism_id": branch.get("formalism_id"), "formalism_version": branch.get("formalism_version"),
            "parameter_set_id": branch.get("parameter_set_id"), "parameter_hash": branch.get("parameter_hash"),
            "fraction_history_hash": branch.get("fraction_history_hash"),
        }
        source_run_id = str(case.layer3_1.run_id or "")
    else:
        if case.layer3_2.calculation_status not in _CURRENT:
            raise ValueError("BIOLOGICAL_RTSTRUCT_REQUIRES_CURRENT_LAYER32")
        result = case.layer3_2.result or {}
        artifact = result.get("artifacts") or {}
        fallback = Path(case.layer3_2.result_path).parent / "layer3_2_fields.npz" if case.layer3_2.result_path else None
        path = _verified_archive(artifact.get("fields_path"), artifact.get("fields_sha256"), fallback)
        key_by_id = {
            "layer32_final_survival": "final_survival_fraction",
            "layer32_final_effect_equivalent": "biological_effect_equivalent_dose_gy",
            "layer32_additional_reduction": "additional_modelled_survival_reduction_percent",
            "layer32_scaled_nonlocal_effect": "scaled_nonlocal_exposure",
            "layer32_nonlocal_exposure": "cumulative_nonlocal_hazard",
        }
        with np.load(path, allow_pickle=False) as stored:
            key = key_by_id[field_id]
            if key not in stored.files:
                raise ValueError(f"BIOLOGICAL_RTSTRUCT_FIELD_ARRAY_MISSING: {key}")
            values = np.asarray(stored[key], dtype=np.float32)
            gtv = np.asarray(stored["gtv_mask"], dtype=bool)
        geometry = dict((result.get("geometry") or {}).get("model_crop_geometry") or {})
        provenance = {
            "algorithm_version": result.get("algorithm_version"),
            "parameter_hash": (result.get("provenance") or {}).get("layer3_2_parameter_hash"),
            "model": result.get("model"), "comparison_scenarios": result.get("comparison_scenarios"),
        }
        source_run_id = str(case.layer3_2.run_id or "")
    if values.ndim != 3 or gtv.shape != values.shape or not np.isfinite(values).all():
        raise ValueError("BIOLOGICAL_RTSTRUCT_FIELD_GEOMETRY_INVALID")
    if not geometry:
        raise ValueError("BIOLOGICAL_RTSTRUCT_FIELD_GEOMETRY_MISSING")
    return LoadedBiologicalField(
        definition, values, geometry, gtv, source_run_id, str(path), file_hash(path), provenance,
    )


def _source_paths(case: ASCENDCase) -> tuple[list[Path], Path, Path]:
    """Resolve CT, structure and dose files from the selected chain."""
    images_value = case.selected_objects.get("image_series") or []
    images = [Path(str(item)) for item in images_value] if isinstance(images_value, list) else []
    structure = Path(str(case.selected_objects.get("rtstruct") or ""))
    dose = Path(str(case.selected_objects.get("rtdose") or ""))
    if len(images) < 2 or not structure.is_file() or not dose.is_file():
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_DICOM_INCOMPLETE")
    if any(not path.is_file() for path in images):
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_CT_MISSING")
    manifest_hashes = ((case.layer1.result or {}).get("manifest") or {}).get("input_file_hashes") or {}
    expected_images = sorted(str(value) for key, value in manifest_hashes.items() if str(key).startswith("planning_image_"))
    if expected_images and sorted(file_hash(path) for path in images) != expected_images:
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_CT_HASH_MISMATCH")
    for key, path in (("rtstruct", structure), ("rtdose", dose)):
        expected = manifest_hashes.get(key)
        if expected and file_hash(path) != expected:
            raise ValueError(f"BIOLOGICAL_RTSTRUCT_SOURCE_{key.upper()}_HASH_MISMATCH")
    return images, structure, dose


def _ordered_ct_headers(paths: list[Path]) -> list[tuple[Path, Dataset]]:
    """Order CT slices by patient position for contour assignment."""
    records = [(path, pydicom.dcmread(path, stop_before_pixels=True)) for path in paths]
    headers = [item[1] for item in records]
    if any(str(getattr(item, "Modality", "")) != "CT" for item in headers):
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_IMAGE_MODALITY_INVALID")
    validate_classic_image_series(headers)
    first = headers[0]
    orientation = np.asarray(first.ImageOrientationPatient, dtype=float)
    normal = np.cross(orientation[:3], orientation[3:])
    normal /= np.linalg.norm(normal)
    records.sort(key=lambda item: float(np.asarray(item[1].ImagePositionPatient, dtype=float) @ normal))
    frame = str(getattr(first, "FrameOfReferenceUID", ""))
    study = str(getattr(first, "StudyInstanceUID", ""))
    series = str(getattr(first, "SeriesInstanceUID", ""))
    uids = [str(getattr(item, "SOPInstanceUID", "")) for _path, item in records]
    if not frame or not study or not series or any(not uid for uid in uids) or len(set(uids)) != len(uids):
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_CT_IDENTITY_INVALID")
    if any(
        str(getattr(item, "FrameOfReferenceUID", "")) != frame
        or str(getattr(item, "StudyInstanceUID", "")) != study
        or str(getattr(item, "SeriesInstanceUID", "")) != series
        for _path, item in records
    ):
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_CT_IDENTITY_MISMATCH")
    return records


def _ct_plane_points(image: Dataset) -> np.ndarray:
    """Construct the patient coordinates of CT pixel centres."""
    orientation = np.asarray(image.ImageOrientationPatient, dtype=float)
    column_axis, row_axis = orientation[:3], orientation[3:]
    row_spacing, column_spacing = map(float, image.PixelSpacing)
    rows, columns = int(image.Rows), int(image.Columns)
    rr, cc = np.mgrid[0:rows, 0:columns]
    origin = np.asarray(image.ImagePositionPatient, dtype=float)
    return (
        origin + cc[..., None] * column_spacing * column_axis
        + rr[..., None] * row_spacing * row_axis
    ).reshape(-1, 3)


def _sample_on_ct(
    field: LoadedBiologicalField,
    image: Dataset,
    domain: Literal["gtv", "field"],
) -> tuple[np.ndarray, np.ndarray]:
    """Interpolate a stored field at CT pixel centres."""
    points = _ct_plane_points(image)
    indices = world_to_voxel_lps(points, field.geometry)
    shape = np.asarray(field.values.shape, dtype=float)
    valid = np.isfinite(indices).all(axis=1) & np.all(indices >= 0.0, axis=1) & np.all(indices <= shape - 1.0, axis=1)
    sampled: np.ndarray = np.full(len(points), np.nan, dtype=np.float32)
    domain_values: np.ndarray = np.zeros(len(points), dtype=bool)
    if valid.any():
        coordinates = [indices[valid, axis] for axis in range(3)]
        sampled[valid] = map_coordinates(
            field.values, coordinates, order=1, mode="constant", cval=np.nan, prefilter=False,
        ).astype(np.float32)
        if domain == "gtv":
            domain_values[valid] = map_coordinates(
                field.gtv_mask.astype(np.uint8), coordinates, order=0, mode="constant", cval=0, prefilter=False,
            ).astype(bool)
        else:
            domain_values[valid] = True
    return sampled.reshape(int(image.Rows), int(image.Columns)), domain_values.reshape(int(image.Rows), int(image.Columns))


def _threshold_mask(values: np.ndarray, domain: np.ndarray, threshold: float, operator: str) -> np.ndarray:
    """Apply the requested comparison only inside the allowed domain."""
    finite = np.isfinite(values) & domain
    return finite & ((values >= threshold) if operator == "ge" else (values <= threshold))


def _contours_from_mask(mask: np.ndarray) -> list[np.ndarray]:
    """Trace the boundaries of the thresholded slice."""
    padded = np.pad(np.asarray(mask, dtype=np.uint8), 1, mode="constant")
    contours: list[np.ndarray] = []
    for raw in find_contours(padded, 0.5, fully_connected="low", positive_orientation="low"):
        points = np.asarray(raw, dtype=np.float64) - 1.0
        if len(points) > 1 and np.allclose(points[0], points[-1], atol=1.0e-9):
            points = points[:-1]
        if len(points) < 3 or len(np.unique(np.round(points, 8), axis=0)) < 3:
            continue
        contours.append(points)
    return sorted(contours, key=lambda item: (float(np.min(item[:, 0])), float(np.min(item[:, 1])), -len(item)))


def _contour_lps(points_rc: np.ndarray, image: Dataset) -> np.ndarray:
    """Project contour row and column positions into patient LPS millimetres."""
    orientation = np.asarray(image.ImageOrientationPatient, dtype=float)
    column_axis, row_axis = orientation[:3], orientation[3:]
    row_spacing, column_spacing = map(float, image.PixelSpacing)
    origin = np.asarray(image.ImagePositionPatient, dtype=float)
    return (
        origin + points_rc[:, 1, None] * column_spacing * column_axis
        + points_rc[:, 0, None] * row_spacing * row_axis
    )


def _format_ds(value: float) -> str:
    """Encode a contour coordinate within the DICOM decimal string limit."""
    text = f"{float(value):.6f}".rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def _threshold_token(value: float) -> str:
    """Encode the threshold for a compact ROI name."""
    text = f"{float(value):.6g}".upper().replace("-", "M").replace(".", "P").replace("+", "")
    return re.sub(r"[^A-Z0-9]", "", text)


def _roi_name(field_id: str, operator: str, threshold: float) -> str:
    """Build a structure label from field, comparator and threshold."""
    prefix = _FIELD_CODES[field_id]
    return f"{prefix}_{'GE' if operator == 'ge' else 'LE'}_{_threshold_token(threshold)}"[:64]


def _structure_set_identity(
    field: BiologicalFieldDefinition,
    thresholds: list[float],
    operator: Literal["ge", "le"],
    domain: Literal["gtv", "field"],
) -> dict[str, str]:
    """Derive the structure-set identifiers used by downstream DICOM readers."""
    direction_code = "GE" if operator == "ge" else "LE"
    direction_symbol = ">=" if operator == "ge" else "<="
    domain_code = "G" if domain == "gtv" else "F"
    compact_tokens = [_threshold_token(item).removeprefix("0P") for item in thresholds]
    if len(thresholds) == 1:
        label_suffix = compact_tokens[0]
    else:
        label_suffix = f"{compact_tokens[0]}T{compact_tokens[-1]}"
    label = f"{_FIELD_CODES[field.field_id]}_{direction_code}_{label_suffix}_{domain_code}"
    if len(label) > 16:
        label = f"{_FIELD_CODES[field.field_id]}_{direction_code}_{len(thresholds)}L_{domain_code}"
    threshold_text = ",".join(f"{item:g}" for item in thresholds)
    name_prefix = f"ASCEND {_FIELD_SHORT_LABELS[field.field_id]} {direction_symbol} "
    name_suffix = f" [{domain.upper()}]"
    available = 64 - len(name_prefix) - len(name_suffix)
    if len(threshold_text) > available:
        threshold_text = f"{thresholds[0]:g}..{thresholds[-1]:g} ({len(thresholds)} levels)"
    name = f"{name_prefix}{threshold_text}{name_suffix}"[:64]
    description = (
        "RESEARCH MODELLED - NOT CLINICALLY VALIDATED; "
        f"field={field.label}; rule={direction_symbol}; thresholds={','.join(f'{item:g}' for item in thresholds)}; "
        f"units={field.units}; domain={domain.upper()}; ASCEND={__version__}"
    )
    return {"label": label, "name": name, "series_description": name, "description": description}


def _new_rtstruct(
    source: Dataset,
    images: list[Dataset],
    sop_uid: str,
    series_uid: str,
    now: datetime,
    identity: dict[str, str],
) -> FileDataset:
    """Create a derived structure set with references to the source images."""
    meta = FileMetaDataset()
    meta.FileMetaInformationVersion = b"\x00\x01"
    meta.MediaStorageSOPClassUID = RTStructureSetStorage
    meta.MediaStorageSOPInstanceUID = sop_uid
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.ImplementationClassUID = PYDICOM_IMPLEMENTATION_UID
    dataset = FileDataset("", {}, file_meta=meta, preamble=b"\0" * 128)
    dataset.SOPClassUID = RTStructureSetStorage
    dataset.SOPInstanceUID = sop_uid
    dataset.Modality = "RTSTRUCT"
    dataset.StudyInstanceUID = str(images[0].StudyInstanceUID)
    dataset.SeriesInstanceUID = series_uid
    dataset.FrameOfReferenceUID = str(images[0].FrameOfReferenceUID)
    dataset.SeriesNumber = 9100
    dataset.InstanceNumber = 1
    dataset.SeriesDescription = identity["series_description"]
    dataset.StructureSetLabel = identity["label"]
    dataset.StructureSetName = identity["name"]
    dataset.StructureSetDescription = identity["description"]
    dataset.StructureSetDate = now.strftime("%Y%m%d")
    dataset.StructureSetTime = now.strftime("%H%M%S.%f")[:13]
    dataset.InstanceCreationDate = now.strftime("%Y%m%d")
    dataset.InstanceCreationTime = now.strftime("%H%M%S.%f")[:13]
    dataset.Manufacturer = "ASCEND"
    dataset.ManufacturerModelName = "ASCEND LRT Research Workstation"
    dataset.SoftwareVersions = __version__
    dataset.ApprovalStatus = "UNAPPROVED"
    for name in (
        "PatientName", "PatientID", "PatientBirthDate", "PatientSex", "PatientIdentityRemoved",
        "DeidentificationMethod", "StudyDate", "StudyTime", "AccessionNumber", "StudyID",
        "ReferringPhysicianName", "StudyDescription",
    ):
        if hasattr(source, name):
            setattr(dataset, name, deepcopy(getattr(source, name)))
        elif hasattr(images[0], name):
            setattr(dataset, name, deepcopy(getattr(images[0], name)))
    frame = Dataset()
    frame.FrameOfReferenceUID = str(images[0].FrameOfReferenceUID)
    study = Dataset()
    study.ReferencedSOPClassUID = _STUDY_REFERENCE_SOP_CLASS_UID
    study.ReferencedSOPInstanceUID = str(images[0].StudyInstanceUID)
    series = Dataset()
    series.SeriesInstanceUID = str(images[0].SeriesInstanceUID)
    series.ContourImageSequence = Sequence([])
    for image in images:
        reference = Dataset()
        reference.ReferencedSOPClassUID = str(image.SOPClassUID)
        reference.ReferencedSOPInstanceUID = str(image.SOPInstanceUID)
        series.ContourImageSequence.append(reference)
    study.RTReferencedSeriesSequence = Sequence([series])
    frame.RTReferencedStudySequence = Sequence([study])
    dataset.ReferencedFrameOfReferenceSequence = Sequence([frame])
    dataset.StructureSetROISequence = Sequence([])
    dataset.ROIContourSequence = Sequence([])
    dataset.RTROIObservationsSequence = Sequence([])
    return dataset


def _roundtrip_mask(contours: list[np.ndarray], shape: tuple[int, int]) -> np.ndarray:
    """Rasterise exported contours back onto the source slice for QA."""
    result: np.ndarray = np.zeros(shape, dtype=bool)
    for points in contours:
        result ^= polygon_fill(points[:, 0], points[:, 1], shape[0], shape[1])
    return result


def _qa_metrics(source: np.ndarray, reconstructed: np.ndarray, pixel_spacing: tuple[float, float], slice_spacing: float) -> dict[str, Any]:
    """Compare the source mask with contours rasterised back onto the CT grid."""
    source = np.asarray(source, dtype=bool)
    reconstructed = np.asarray(reconstructed, dtype=bool)
    intersection = int(np.count_nonzero(source & reconstructed))
    source_count, reconstructed_count = int(source.sum()), int(reconstructed.sum())
    dice = 1.0 if source_count + reconstructed_count == 0 else 2.0 * intersection / (source_count + reconstructed_count)
    voxel_cc = slice_spacing * pixel_spacing[0] * pixel_spacing[1] / 1000.0
    if source_count and reconstructed_count:
        source_centroid = np.mean(np.argwhere(source), axis=0)
        reconstructed_centroid = np.mean(np.argwhere(reconstructed), axis=0)
        centroid_mm = float(np.linalg.norm((source_centroid - reconstructed_centroid) * np.asarray((slice_spacing, *pixel_spacing))))
        source_surface = source ^ binary_erosion(source)
        reconstructed_surface = reconstructed ^ binary_erosion(reconstructed)
        spacing = (slice_spacing, *pixel_spacing)
        distance_to_reconstructed = distance_transform_edt(~reconstructed_surface, sampling=spacing)
        distance_to_source = distance_transform_edt(~source_surface, sampling=spacing)
        distances = np.concatenate((distance_to_reconstructed[source_surface], distance_to_source[reconstructed_surface]))
        maximum_surface_distance = float(np.max(distances)) if distances.size else 0.0
        mean_surface_distance = float(np.mean(distances)) if distances.size else 0.0
    else:
        centroid_mm = maximum_surface_distance = mean_surface_distance = 0.0
    symmetric = int(np.count_nonzero(source ^ reconstructed))
    return {
        "source_voxels": source_count, "roundtrip_voxels": reconstructed_count,
        "symmetric_difference_voxels": symmetric, "dice": float(dice),
        "source_volume_cc": float(source_count * voxel_cc),
        "roundtrip_volume_cc": float(reconstructed_count * voxel_cc),
        "centroid_distance_mm": centroid_mm,
        "maximum_surface_distance_mm": maximum_surface_distance,
        "mean_surface_distance_mm": mean_surface_distance,
    }


def _publish_export(
    output: Path,
    dataset: FileDataset,
    manifest: dict[str, Any],
    validation: dict[str, Any],
    images: list[Dataset],
    dose: Dataset,
) -> BiologicalRTStructExport:
    """Verify all staged files before atomically publishing the export directory."""
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output.name}.tmp-", dir=output.parent))
    try:
        staged_rtstruct = staging / "ASCEND_BIO_RTSTRUCT.dcm"
        dataset.save_as(staged_rtstruct, enforce_file_format=True)
        reloaded = pydicom.dcmread(staged_rtstruct)
        roi_count = len(manifest["rois"])
        validate_selected_contours(reloaded, set(range(1, roi_count + 1)), images, dose)
        expected_output = manifest["output"]
        if (
            str(reloaded.SOPInstanceUID) != expected_output["sop_instance_uid"]
            or str(reloaded.SeriesInstanceUID) != expected_output["series_instance_uid"]
        ):
            raise ValueError("BIOLOGICAL_RTSTRUCT_WRITE_VERIFICATION_FAILED")
        expected_output["rtstruct_sha256"] = file_hash(staged_rtstruct)
        (staging / "ASCEND_BIO_RTSTRUCT_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8",
        )
        (staging / "ASCEND_BIO_RTSTRUCT_validation.json").write_text(
            json.dumps(validation, indent=2, sort_keys=True), encoding="utf-8",
        )
        if output.exists():
            output.rmdir()
        staging.replace(output)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return BiologicalRTStructExport(
        output / "ASCEND_BIO_RTSTRUCT.dcm",
        output / "ASCEND_BIO_RTSTRUCT_manifest.json",
        output / "ASCEND_BIO_RTSTRUCT_validation.json",
        manifest,
    )


def export_biological_rtstruct(
    case: ASCENDCase,
    destination: str | Path,
    field_id: str,
    thresholds: list[float] | tuple[float, ...],
    *,
    operator: Literal["ge", "le"] | None = None,
    domain: Literal["gtv", "field"] = "gtv",
) -> BiologicalRTStructExport:
    """Export threshold ROIs and fail closed on identity or round-trip QA."""
    field = load_biological_rtstruct_field(case, field_id)
    selected_operator, values, native_domain = _export_domain(field, operator, thresholds, domain)
    _check_threshold_units(field_id, values)
    images_paths, source_structure_path, dose_path = _source_paths(case)
    ordered = _ordered_ct_headers(images_paths)
    images = [item[1] for item in ordered]
    source_structure = pydicom.dcmread(source_structure_path, stop_before_pixels=True)
    dose = pydicom.dcmread(dose_path, stop_before_pixels=True)
    frame_uid = str(images[0].FrameOfReferenceUID)
    study_uid = str(images[0].StudyInstanceUID)
    _verify_source_study(source_structure, dose, frame_uid, study_uid)
    output = Path(destination)
    if output.exists():
        if not output.is_dir() or any(output.iterdir()):
            raise FileExistsError(f"BIOLOGICAL_RTSTRUCT_DESTINATION_NOT_EMPTY: {output}")
    now = datetime.now(timezone.utc)
    sop_uid, series_uid = generate_uid(), generate_uid()
    structure_set_identity = _structure_set_identity(
        field.definition, values, selected_operator, domain,
    )
    dataset = _new_rtstruct(
        source_structure, images, sop_uid, series_uid, now, structure_set_identity,
    )
    plane_geometry = validate_classic_image_series(images)
    slice_spacing = float(plane_geometry["slice_spacing_mm"])
    row_spacing, column_spacing = map(float, plane_geometry["pixel_spacing_mm"])
    source_masks: list[np.ndarray] = []
    reconstructed_masks: list[np.ndarray] = []
    roi_records: list[dict[str, Any]] = []
    colours = ([255, 80, 80], [255, 180, 60], [255, 240, 90], [100, 220, 150], [80, 180, 255], [180, 120, 255])
    sampled_planes = [_sample_on_ct(field, image, domain) for image in images]
    for roi_number, threshold in enumerate(values, 1):
        name = _roi_name(field_id, selected_operator, threshold)
        source_volume: np.ndarray = np.zeros(
            (len(images), int(images[0].Rows), int(images[0].Columns)), dtype=bool,
        )
        reconstructed_volume: np.ndarray = np.zeros_like(source_volume)
        roi_contour = Dataset()
        roi_contour.ReferencedROINumber = roi_number
        roi_contour.ROIDisplayColor = colours[(roi_number - 1) % len(colours)]
        roi_contour.ContourSequence = Sequence([])
        point_count = 0
        for index, (image, (sampled, sampled_domain)) in enumerate(zip(images, sampled_planes)):
            mask = _threshold_mask(sampled, sampled_domain, threshold, selected_operator)
            source_volume[index] = mask
            contours = _contours_from_mask(mask)
            reconstructed_volume[index] = _roundtrip_mask(contours, mask.shape)
            for points_rc in contours:
                points_lps = _contour_lps(points_rc, image)
                contour = Dataset()
                contour.ContourGeometricType = "CLOSED_PLANAR"
                contour.NumberOfContourPoints = len(points_lps)
                contour.ContourData = [_format_ds(value) for value in points_lps.reshape(-1)]
                reference = Dataset()
                reference.ReferencedSOPClassUID = str(image.SOPClassUID)
                reference.ReferencedSOPInstanceUID = str(image.SOPInstanceUID)
                contour.ContourImageSequence = Sequence([reference])
                roi_contour.ContourSequence.append(contour)
                point_count += len(points_lps)
        if not int(source_volume.sum()) or not len(roi_contour.ContourSequence):
            raise ValueError(f"BIOLOGICAL_RTSTRUCT_THRESHOLD_EMPTY: {threshold:g}")
        qa = _qa_metrics(source_volume, reconstructed_volume, (row_spacing, column_spacing), slice_spacing)
        allowed_difference = max(1, int(math.ceil(0.005 * qa["source_voxels"])))
        qa_pass = (
            qa["dice"] >= 0.99
            and qa["symmetric_difference_voxels"] <= allowed_difference
            and qa["centroid_distance_mm"] <= max(slice_spacing, row_spacing, column_spacing)
        )
        qa["acceptance"] = {
            "dice_minimum": 0.99, "symmetric_difference_voxels_maximum": allowed_difference,
            "centroid_distance_mm_maximum": max(slice_spacing, row_spacing, column_spacing),
        }
        qa["status"] = "PASS" if qa_pass else "FAIL"
        if not qa_pass:
            raise ValueError(f"BIOLOGICAL_RTSTRUCT_ROUNDTRIP_QA_FAILED: {name}")
        roi = Dataset()
        roi.ROINumber = roi_number
        roi.ReferencedFrameOfReferenceUID = frame_uid
        roi.ROIName = name
        roi.ROIDescription = (
            f"ASCEND {field.definition.label}; {selected_operator.upper()} {threshold:g} {field.definition.units}; "
            "RESEARCH MODELLED - NOT CLINICALLY VALIDATED"
        )
        roi.ROIGenerationAlgorithm = "AUTOMATIC"
        observation = Dataset()
        observation.ObservationNumber = roi_number
        observation.ReferencedROINumber = roi_number
        observation.ROIObservationLabel = name[:16]
        observation.RTROIInterpretedType = "CONTROL"
        observation.ROIInterpreter = ""
        dataset.StructureSetROISequence.append(roi)
        dataset.ROIContourSequence.append(roi_contour)
        dataset.RTROIObservationsSequence.append(observation)
        source_masks.append(source_volume)
        reconstructed_masks.append(reconstructed_volume)
        roi_records.append({
            "roi_number": roi_number, "roi_name": name, "threshold": threshold,
            "operator": selected_operator, "units": field.definition.units,
            "contour_count": len(roi_contour.ContourSequence), "contour_point_count": point_count,
            "qa": qa,
        })
    path = output / "ASCEND_BIO_RTSTRUCT.dcm"
    manifest_hashes = ((case.layer1.result or {}).get("manifest") or {}).get("input_file_hashes") or {}
    field_array_hash = byte_hash(np.ascontiguousarray(field.values).view(np.uint8))
    validation = {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "status": "PASS",
        "checks": {
            "source_hashes_verified": True, "source_dicom_geometry_verified": True,
            "frame_of_reference_verified": True, "ct_plane_references_verified": True,
            "dicom_write_readback_verified": True, "roi_roundtrip_geometry_verified": True,
        },
        "roi_results": [{"roi_name": item["roi_name"], **item["qa"]} for item in roi_records],
    }
    manifest = {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "algorithm_version": EXPORT_ALGORITHM_VERSION,
        "ascend_version": __version__, "created_utc": now.isoformat(),
        "research_use_only": True,
        "warning": "RESEARCH MODELLED BIOLOGICAL CONTOURS - NOT CLINICALLY VALIDATED",
        "source": {
            "patient_id": str(getattr(images[0], "PatientID", "")),
            "study_instance_uid": str(images[0].StudyInstanceUID),
            "ct_series_instance_uid": str(images[0].SeriesInstanceUID),
            "frame_of_reference_uid": frame_uid,
            "source_rtstruct_sop_instance_uid": str(source_structure.SOPInstanceUID),
            "source_rtdose_sop_instance_uid": str(dose.SOPInstanceUID),
            "input_file_hashes": manifest_hashes,
        },
        "output": {
            "rtstruct_path": str(path), "rtstruct_sha256": "",
            "sop_instance_uid": sop_uid, "series_instance_uid": series_uid,
            "approval_status": "UNAPPROVED", "source_rtstruct_modified": False,
            "structure_set_label": structure_set_identity["label"],
            "structure_set_name": structure_set_identity["name"],
            "series_description": structure_set_identity["series_description"],
            "structure_set_description": structure_set_identity["description"],
        },
        "field": {
            "field_id": field.definition.field_id, "label": field.definition.label,
            "units": field.definition.units, "source_layer": field.definition.source_layer,
            "source_run_id": field.source_run_id, "source_artifact_path": field.source_artifact_path,
            "source_artifact_sha256": field.source_artifact_sha256, "field_array_sha256": field_array_hash,
            "interpretation": field.definition.interpretation,
            "research_warning": field.definition.research_warning,
            "model_provenance": field.model_provenance,
        },
        "contouring": {
            "domain": domain, "operator": selected_operator,
            "field_interpolation": "trilinear patient-space sampling on original CT pixel centres",
            "domain_interpolation": "nearest-neighbour",
            "contour_extraction": "unsmoothed marching squares at binary 0.5 boundary",
            "coordinate_system": "DICOM patient LPS millimetres",
            "array_order": "z,y,x", "ct_slice_count": len(images),
        },
        "rois": roi_records,
        "validation_status": "PASS",
    }
    return _publish_export(output, dataset, manifest, validation, images, dose)


def _export_domain(field, operator, thresholds, domain):
    """Resolve thresholds and require finite voxels in the selected domain."""
    selected_operator = operator or field.definition.default_operator
    values = sorted(set(float(item) for item in thresholds))
    if not values or len(values) > 12 or any(not math.isfinite(item) for item in values):
        raise ValueError("BIOLOGICAL_RTSTRUCT_THRESHOLDS_INVALID")
    if selected_operator not in {"ge", "le"} or domain not in {"gtv", "field"}:
        raise ValueError("BIOLOGICAL_RTSTRUCT_EXPORT_CONFIGURATION_INVALID")
    native_domain = field.gtv_mask if domain == "gtv" else np.isfinite(field.values)
    if not np.any(native_domain & np.isfinite(field.values)):
        raise ValueError("BIOLOGICAL_RTSTRUCT_DOMAIN_EMPTY")
    return selected_operator, values, native_domain


def _check_threshold_units(field_id, values) -> None:
    """Enforce fraction, percentage and nonnegative effect limits in field units."""
    if "survival" in field_id and any(item < 0.0 or item > 1.0 for item in values):
        raise ValueError("BIOLOGICAL_RTSTRUCT_SURVIVAL_THRESHOLD_OUTSIDE_0_TO_1")
    if field_id == "layer32_additional_reduction" and any(item < 0.0 or item > 100.0 for item in values):
        raise ValueError("BIOLOGICAL_RTSTRUCT_PERCENT_THRESHOLD_OUTSIDE_0_TO_100")
    if "survival" not in field_id and any(item < 0.0 for item in values):
        raise ValueError("BIOLOGICAL_RTSTRUCT_NEGATIVE_EFFECT_THRESHOLD_INVALID")


def _verify_source_study(source_structure, dose, frame_uid, study_uid) -> None:
    """Check modality, study and frame before creating any output."""
    if str(getattr(source_structure, "Modality", "")) != "RTSTRUCT":
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_RTSTRUCT_MODALITY_INVALID")
    if str(getattr(dose, "Modality", "")) != "RTDOSE":
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_RTDOSE_MODALITY_INVALID")
    if str(getattr(dose, "FrameOfReferenceUID", "")) != frame_uid:
        raise ValueError("BIOLOGICAL_RTSTRUCT_FRAME_OF_REFERENCE_MISMATCH")
    if str(getattr(dose, "StudyInstanceUID", "")) != study_uid:
        raise ValueError("BIOLOGICAL_RTSTRUCT_RTDOSE_STUDY_IDENTITY_MISMATCH")
    if str(getattr(source_structure, "StudyInstanceUID", "")) != study_uid:
        raise ValueError("BIOLOGICAL_RTSTRUCT_STUDY_IDENTITY_MISMATCH")
    source_frames = {
        str(getattr(reference, "FrameOfReferenceUID", ""))
        for reference in getattr(source_structure, "ReferencedFrameOfReferenceSequence", [])
    }
    source_frames.discard("")
    if source_frames and frame_uid not in source_frames:
        raise ValueError("BIOLOGICAL_RTSTRUCT_SOURCE_RTSTRUCT_FRAME_MISMATCH")
