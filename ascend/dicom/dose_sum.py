"""Strict physical summation of two spatially identical DICOM RTDOSE objects.

This utility composes complete-plan physical doses.  It intentionally does not
register, resample, deform, or infer missing RTPLAN relationships.  Those
operations require treatment-planning-system evidence outside this utility's
scope.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Sequence as TypingSequence

import numpy as np
import pydicom
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.tag import Tag
from pydicom.uid import ExplicitVRLittleEndian, PYDICOM_IMPLEMENTATION_UID, RTDoseStorage, RTPlanStorage, generate_uid

from ascend import __version__
from ascend.dicom.geometry import DoseGeometryError, GEOMETRY_TOLERANCES, normalise_rtdose_geometry


UINT32_MAX = int(np.iinfo(np.uint32).max)
SUPPORTED_SOURCE_SUMMATION_TYPES = {"PLAN", "MULTI_PLAN"}


class DoseSummationError(ValueError):
    """Raised when physical dose composition cannot be performed safely."""


@dataclass(frozen=True)
class DoseSumResult:
    """Audit summary for one written composite RTDOSE instance."""

    output_path: str
    source_sop_instance_uids: tuple[str, str]
    referenced_rtplan_uids: tuple[str, ...]
    output_sop_instance_uid: str
    output_series_instance_uid: str
    shape_zyx: tuple[int, int, int]
    input_maximum_doses_gy: tuple[float, float]
    output_maximum_dose_gy: float
    dose_grid_scaling: float
    maximum_quantization_error_gy: float
    study_instance_uid_from_first_input: str
    source_study_instance_uids_differ: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_path": self.output_path,
            "source_sop_instance_uids": list(self.source_sop_instance_uids),
            "referenced_rtplan_uids": list(self.referenced_rtplan_uids),
            "output_sop_instance_uid": self.output_sop_instance_uid,
            "output_series_instance_uid": self.output_series_instance_uid,
            "shape_zyx": list(self.shape_zyx),
            "input_maximum_doses_gy": list(self.input_maximum_doses_gy),
            "output_maximum_dose_gy": self.output_maximum_dose_gy,
            "dose_grid_scaling": self.dose_grid_scaling,
            "maximum_quantization_error_gy": self.maximum_quantization_error_gy,
            "study_instance_uid_from_first_input": self.study_instance_uid_from_first_input,
            "source_study_instance_uids_differ": self.source_study_instance_uids_differ,
            "biological_use": (
                "Physical composite only. ASCEND LRT+cERT survival modelling must retain the two validated "
                "component doses and their separate fraction histories."
            ),
        }


def _required_text(dataset: Dataset, name: str, source: Path) -> str:
    value = str(getattr(dataset, name, "") or "").strip()
    if not value:
        raise DoseSummationError(f"{source}: required DICOM attribute {name} is missing.")
    return value


def _read_source(path: str | Path) -> tuple[Path, Dataset, dict[str, Any], np.ndarray]:
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise DoseSummationError(f"RTDOSE input does not exist: {source}")
    try:
        dataset = pydicom.dcmread(source)
    except Exception as exc:
        raise DoseSummationError(f"Cannot read DICOM input {source}: {exc}") from exc
    if str(getattr(dataset, "Modality", "")).upper() != "RTDOSE":
        raise DoseSummationError(f"{source}: Modality must be RTDOSE.")
    if str(getattr(dataset, "SOPClassUID", "")) != str(RTDoseStorage):
        raise DoseSummationError(f"{source}: SOPClassUID must identify RT Dose Storage.")
    if str(getattr(dataset, "DoseType", "")).upper() != "PHYSICAL":
        raise DoseSummationError(f"{source}: DoseType must be PHYSICAL.")
    summation_type = str(getattr(dataset, "DoseSummationType", "")).upper()
    if summation_type not in SUPPORTED_SOURCE_SUMMATION_TYPES:
        raise DoseSummationError(
            f"{source}: DoseSummationType must be PLAN or MULTI_PLAN; got {summation_type or 'missing'}. "
            "Partial plan, beam, and fraction doses cannot be promoted to a complete-plan composite without TPS evidence."
        )
    _required_text(dataset, "SOPInstanceUID", source)
    try:
        geometry = normalise_rtdose_geometry(dataset, validate_pixels=True)
    except DoseGeometryError as exc:
        raise DoseSummationError(f"{source}: {exc}") from exc
    try:
        dose = np.asarray(dataset.pixel_array, dtype=np.float64) * float(dataset.DoseGridScaling)
    except Exception as exc:
        raise DoseSummationError(f"{source}: pixel data cannot be converted to physical dose: {exc}") from exc
    if not np.isfinite(dose).all() or np.any(dose < 0):
        raise DoseSummationError(f"{source}: physical dose contains non-finite or negative values.")
    return source, dataset, geometry, dose


def _close(left: Any, right: Any, *, absolute: float, relative: float = 0.0) -> bool:
    return bool(np.allclose(np.asarray(left, dtype=float), np.asarray(right, dtype=float), atol=absolute, rtol=relative))


def _validate_identity_and_geometry(
    first_path: Path,
    first: Dataset,
    first_geometry: dict[str, Any],
    second_path: Path,
    second: Dataset,
    second_geometry: dict[str, Any],
) -> None:
    first_patient = _required_text(first, "PatientID", first_path)
    second_patient = _required_text(second, "PatientID", second_path)
    if first_patient != second_patient:
        raise DoseSummationError("PatientID mismatch: the two RTDOSE objects cannot be combined.")
    if str(first.SOPInstanceUID) == str(second.SOPInstanceUID):
        raise DoseSummationError("The source RTDOSE objects must have distinct SOPInstanceUID values.")
    first_frame = _required_text(first, "FrameOfReferenceUID", first_path)
    second_frame = _required_text(second, "FrameOfReferenceUID", second_path)
    if first_frame != second_frame:
        raise DoseSummationError("FrameOfReferenceUID mismatch: registration or dose warping is required before summation.")
    if tuple(first_geometry["shape"]) != tuple(second_geometry["shape"]):
        raise DoseSummationError(
            f"Dose-grid shape mismatch: {tuple(first_geometry['shape'])} versus {tuple(second_geometry['shape'])}."
        )
    checks = (
        ("ImagePositionPatient", "origin", GEOMETRY_TOLERANCES["position_and_offset_mm"], 0.0),
        ("first ImageOrientationPatient vector", "row_dir", GEOMETRY_TOLERANCES["orientation_component_comparison"], 0.0),
        ("second ImageOrientationPatient vector", "col_dir", GEOMETRY_TOLERANCES["orientation_component_comparison"], 0.0),
        ("slice normal", "normal", GEOMETRY_TOLERANCES["orientation_component_comparison"], 0.0),
        ("PixelSpacing", "spacing", GEOMETRY_TOLERANCES["spacing_absolute_mm"], GEOMETRY_TOLERANCES["spacing_relative"]),
        ("GridFrameOffsetVector", "offsets", GEOMETRY_TOLERANCES["position_and_offset_mm"], 0.0),
    )
    for label, key, absolute, relative in checks:
        if not _close(first_geometry[key], second_geometry[key], absolute=absolute, relative=relative):
            raise DoseSummationError(f"Dose-grid geometry mismatch in {label}; no resampling was performed.")


def _plan_references(source: Path, dataset: Dataset) -> list[tuple[str, str]]:
    references: list[tuple[str, str]] = []
    for item in getattr(dataset, "ReferencedRTPlanSequence", []):
        uid = str(getattr(item, "ReferencedSOPInstanceUID", "") or "").strip()
        if not uid:
            continue
        class_uid = str(getattr(item, "ReferencedSOPClassUID", "") or RTPlanStorage)
        references.append((uid, class_uid))
    expected_minimum = 2 if str(dataset.DoseSummationType).upper() == "MULTI_PLAN" else 1
    if len({uid for uid, _class_uid in references}) < expected_minimum:
        raise DoseSummationError(
            f"{source}: DoseSummationType {dataset.DoseSummationType} lacks its required RTPLAN references."
        )
    return references


def _make_code(value: str, meaning: str) -> Dataset:
    code = Dataset()
    code.CodeValue = value
    code.CodingSchemeDesignator = "DCM"
    code.CodeMeaning = meaning
    return code


def _build_plan_sequence(sources: TypingSequence[tuple[Path, Dataset]]) -> tuple[Sequence, tuple[str, ...]]:
    unique: dict[str, str] = {}
    for source, dataset in sources:
        for uid, class_uid in _plan_references(source, dataset):
            unique.setdefault(uid, class_uid)
    if len(unique) < 2:
        raise DoseSummationError(
            "A DICOM MULTI_PLAN dose must reference at least two distinct RTPLAN instances. "
            "The two inputs do not establish two complete plans."
        )
    items: list[Dataset] = []
    for uid, class_uid in unique.items():
        item = Dataset()
        item.ReferencedSOPClassUID = class_uid
        item.ReferencedSOPInstanceUID = uid
        items.append(item)
    return Sequence(items), tuple(unique)


def _source_instance_sequence(sources: TypingSequence[Dataset]) -> Sequence:
    items: list[Dataset] = []
    for source in sources:
        item = Dataset()
        item.ReferencedSOPClassUID = str(source.SOPClassUID)
        item.ReferencedSOPInstanceUID = str(source.SOPInstanceUID)
        item.PurposeOfReferenceCodeSequence = Sequence([
            _make_code("121372", "Source dose for composing current dose")
        ])
        items.append(item)
    return Sequence(items)


def _format_ds(value: float) -> str:
    for significant_digits in range(12, 5, -1):
        encoded = f"{value:.{significant_digits}g}"
        if len(encoded) <= 16:
            return encoded
    raise DoseSummationError(f"DoseGridScaling cannot be represented as a DICOM DS value: {value!r}")


def _encode_sum(dose: np.ndarray, fallback_scaling: float) -> tuple[np.ndarray, str]:
    maximum = float(np.max(dose))
    if maximum == 0.0:
        scaling = fallback_scaling
    else:
        scaling = np.nextafter(maximum / UINT32_MAX, np.inf) * (1.0 + 1.0e-11)
    scaling_text = _format_ds(float(scaling))
    scaling = float(scaling_text)
    while maximum and maximum / scaling > UINT32_MAX:
        scaling *= 1.0 + 1.0e-9
        scaling_text = _format_ds(scaling)
        scaling = float(scaling_text)
    encoded = np.rint(dose / scaling)
    if not np.isfinite(encoded).all() or np.any(encoded < 0) or np.any(encoded > UINT32_MAX):
        raise DoseSummationError("Summed physical dose cannot be encoded as unsigned 32-bit RTDOSE pixels.")
    return np.ascontiguousarray(encoded, dtype="<u4"), scaling_text


def _delete_if_present(dataset: Dataset, keywords: TypingSequence[str]) -> None:
    for keyword in keywords:
        if hasattr(dataset, keyword):
            delattr(dataset, keyword)


def _derived_dataset(
    first: Dataset,
    second: Dataset,
    summed_dose: np.ndarray,
    plan_sequence: Sequence,
    scaling_text: str,
) -> Dataset:
    result = deepcopy(first)
    result.remove_private_tags()
    _delete_if_present(
        result,
        (
            "DigitalSignaturesSequence",
            "MACParametersSequence",
            "InstanceCreatorUID",
            "ExtendedOffsetTable",
            "ExtendedOffsetTableLengths",
            "FloatPixelData",
            "DoubleFloatPixelData",
            "PixelDataProviderURL",
            "SmallestImagePixelValue",
            "LargestImagePixelValue",
            "PixelPaddingValue",
            "PixelPaddingRangeLimit",
            "PlanOverviewSequence",
        ),
    )
    output_sop_uid = generate_uid()
    output_series_uid = generate_uid()
    result.SOPClassUID = RTDoseStorage
    result.SOPInstanceUID = output_sop_uid
    result.SeriesInstanceUID = output_series_uid
    result.Modality = "RTDOSE"
    result.ImageType = ["DERIVED", "SECONDARY"]
    result.SeriesDescription = "ASCEND physical RTDOSE sum"
    result.Manufacturer = "ASCEND"
    result.ManufacturerModelName = "RTDOSE physical sum"
    result.SoftwareVersions = __version__
    result.DoseUnits = "GY"
    result.DoseType = "PHYSICAL"
    result.DoseSummationType = "MULTI_PLAN"
    result.ReferencedRTPlanSequence = plan_sequence
    result.DerivationDescription = (
        "Physical voxelwise sum of source RTDOSE instances "
        f"{first.SOPInstanceUID} and {second.SOPInstanceUID}; no registration or resampling."
    )
    result.DerivationCodeSequence = Sequence([_make_code("121370", "Composed from prior doses")])
    result.ReferencedInstanceSequence = _source_instance_sequence((first, second))
    result.DoseComment = "PHYSICAL SUM ONLY; retain component fraction histories."
    result.InstanceNumber = 1
    now = datetime.now().astimezone()
    result.InstanceCreationDate = now.strftime("%Y%m%d")
    result.InstanceCreationTime = now.strftime("%H%M%S.%f")
    result.ContentDate = result.InstanceCreationDate
    result.ContentTime = result.InstanceCreationTime
    result.SamplesPerPixel = 1
    result.PhotometricInterpretation = "MONOCHROME2"
    result.BitsAllocated = 32
    result.BitsStored = 32
    result.HighBit = 31
    result.PixelRepresentation = 0
    result.DoseGridScaling = scaling_text
    result.FrameIncrementPointer = [Tag(0x3004, 0x000C)]
    result.PixelData = summed_dose.tobytes()
    result["PixelData"].VR = "OW"
    file_meta = FileMetaDataset()
    file_meta.MediaStorageSOPClassUID = RTDoseStorage
    file_meta.MediaStorageSOPInstanceUID = output_sop_uid
    file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
    file_meta.ImplementationClassUID = PYDICOM_IMPLEMENTATION_UID
    result.file_meta = file_meta
    return result


def sum_rtdose_files(
    first_path: str | Path,
    second_path: str | Path,
    output_path: str | Path,
    *,
    overwrite: bool = False,
) -> DoseSumResult:
    """Write the physical voxelwise sum of two complete-plan RTDOSE objects."""
    first_source, first, first_geometry, first_dose = _read_source(first_path)
    second_source, second, second_geometry, second_dose = _read_source(second_path)
    output = Path(output_path).expanduser().resolve()
    if output in {first_source, second_source}:
        raise DoseSummationError("Output path must differ from both input paths.")
    if output.exists() and not overwrite:
        raise DoseSummationError(f"Output already exists; use --overwrite to replace it: {output}")
    _validate_identity_and_geometry(
        first_source,
        first,
        first_geometry,
        second_source,
        second,
        second_geometry,
    )
    plan_sequence, plan_uids = _build_plan_sequence(((first_source, first), (second_source, second)))
    input_maxima = (float(np.max(first_dose)), float(np.max(second_dose)))
    summed_physical = first_dose
    summed_physical += second_dose
    fallback_scaling = min(float(first.DoseGridScaling), float(second.DoseGridScaling))
    encoded, scaling_text = _encode_sum(summed_physical, fallback_scaling)
    result = _derived_dataset(first, second, encoded, plan_sequence, scaling_text)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(prefix=f".{output.name}.", suffix=".dcm", dir=output.parent, delete=False) as handle:
            temporary_path = Path(handle.name)
        pydicom.dcmwrite(temporary_path, result, enforce_file_format=True)
        verification = pydicom.dcmread(temporary_path)
        normalise_rtdose_geometry(verification, validate_pixels=True)
        decoded = np.asarray(verification.pixel_array, dtype=np.float64) * float(verification.DoseGridScaling)
        maximum_error = float(np.max(np.abs(decoded - summed_physical)))
        permitted_error = float(verification.DoseGridScaling) * 0.500001 + np.finfo(np.float64).eps
        if maximum_error > permitted_error:
            raise DoseSummationError(
                f"Written-dose verification failed: {maximum_error:g} Gy error exceeds {permitted_error:g} Gy."
            )
        os.replace(temporary_path, output)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    first_study = str(getattr(first, "StudyInstanceUID", "") or "")
    second_study = str(getattr(second, "StudyInstanceUID", "") or "")
    shape = first_geometry["shape"]
    return DoseSumResult(
        output_path=str(output),
        source_sop_instance_uids=(str(first.SOPInstanceUID), str(second.SOPInstanceUID)),
        referenced_rtplan_uids=plan_uids,
        output_sop_instance_uid=str(result.SOPInstanceUID),
        output_series_instance_uid=str(result.SeriesInstanceUID),
        shape_zyx=(int(shape[0]), int(shape[1]), int(shape[2])),
        input_maximum_doses_gy=input_maxima,
        output_maximum_dose_gy=float(np.max(summed_physical)),
        dose_grid_scaling=float(scaling_text),
        maximum_quantization_error_gy=maximum_error,
        study_instance_uid_from_first_input=first_study,
        source_study_instance_uids_differ=first_study != second_study,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Add two spatially identical physical PLAN RTDOSE files into one derived MULTI_PLAN RTDOSE.",
        epilog=(
            "This creates a physical composite for dose QA. Do not use the composite alone for ASCEND LRT+cERT "
            "survival modelling; configure both validated component doses and their fraction histories."
        ),
    )
    parser.add_argument("first_rtdose", type=Path)
    parser.add_argument("second_rtdose", type=Path)
    parser.add_argument("output_rtdose", type=Path)
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing output file.")
    return parser


def main(argv: TypingSequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = sum_rtdose_files(
            args.first_rtdose,
            args.second_rtdose,
            args.output_rtdose,
            overwrite=args.overwrite,
        )
    except (DoseSummationError, DoseGeometryError, OSError) as exc:
        raise SystemExit(f"RTDOSE summation failed: {exc}") from exc
    print(json.dumps(result.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
