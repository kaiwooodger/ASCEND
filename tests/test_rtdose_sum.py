"""Verify derived physical RTDOSE summation on exactly compatible synthetic grids.

Patient, frame, geometry and representation mismatches are rejected. Physical
summation does not replace separate fraction-resolved biological inputs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pydicom
import pytest
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import ExplicitVRLittleEndian, RTDoseStorage, RTPlanStorage, generate_uid

from ascend.dicom.dose_sum import DoseSummationError, sum_rtdose_files
from ascend.dicom.geometry import normalise_rtdose_geometry


def _write_plan_dose(
    path: Path,
    pixels: np.ndarray,
    *,
    plan_uid: str,
    patient_id: str,
    frame_uid: str,
    study_uid: str,
    pixel_spacing: tuple[float, float] = (2.0, 2.0),
    scaling: float = 0.01,
) -> None:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = RTDoseStorage
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    dataset = FileDataset(str(path), {}, file_meta=meta, preamble=b"\0" * 128)
    dataset.SOPClassUID = RTDoseStorage
    dataset.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    dataset.StudyInstanceUID = study_uid
    dataset.SeriesInstanceUID = generate_uid()
    dataset.PatientID = patient_id
    dataset.FrameOfReferenceUID = frame_uid
    dataset.Modality = "RTDOSE"
    dataset.DoseUnits = "GY"
    dataset.DoseType = "PHYSICAL"
    dataset.DoseSummationType = "PLAN"
    plan = Dataset()
    plan.ReferencedSOPClassUID = RTPlanStorage
    plan.ReferencedSOPInstanceUID = plan_uid
    dataset.ReferencedRTPlanSequence = Sequence([plan])
    dataset.Rows = pixels.shape[1]
    dataset.Columns = pixels.shape[2]
    dataset.NumberOfFrames = pixels.shape[0]
    dataset.ImagePositionPatient = [-10.0, -20.0, 30.0]
    dataset.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    dataset.PixelSpacing = list(pixel_spacing)
    dataset.GridFrameOffsetVector = [float(index * 3.0) for index in range(pixels.shape[0])]
    dataset.FrameIncrementPointer = [0x3004000C]
    dataset.SamplesPerPixel = 1
    dataset.PhotometricInterpretation = "MONOCHROME2"
    dataset.BitsAllocated = 16
    dataset.BitsStored = 16
    dataset.HighBit = 15
    dataset.PixelRepresentation = 0
    dataset.DoseGridScaling = scaling
    dataset.PixelData = np.ascontiguousarray(pixels, dtype="<u2").tobytes()
    dataset.save_as(path, enforce_file_format=True)


def test_sum_rtdose_writes_verified_multi_plan_composite(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    first_path = tmp_path / "lrt.dcm"
    second_path = tmp_path / "cert.dcm"
    output_path = tmp_path / "composite.dcm"
    first_pixels = np.arange(1, 13, dtype=np.uint16).reshape(3, 2, 2)
    second_pixels = np.arange(12, 0, -1, dtype=np.uint16).reshape(3, 2, 2)
    first_plan_uid = generate_uid()
    second_plan_uid = generate_uid()
    _write_plan_dose(
        first_path,
        first_pixels,
        plan_uid=first_plan_uid,
        patient_id="ASCEND_TEST",
        frame_uid=frame_uid,
        study_uid=generate_uid(),
        scaling=0.01,
    )
    _write_plan_dose(
        second_path,
        second_pixels,
        plan_uid=second_plan_uid,
        patient_id="ASCEND_TEST",
        frame_uid=frame_uid,
        study_uid=generate_uid(),
        scaling=0.02,
    )

    audit = sum_rtdose_files(first_path, second_path, output_path)

    written = pydicom.dcmread(output_path)
    geometry = normalise_rtdose_geometry(written, validate_pixels=True)
    expected = first_pixels.astype(float) * 0.01 + second_pixels.astype(float) * 0.02
    actual = written.pixel_array.astype(float) * float(written.DoseGridScaling)
    assert geometry["shape"] == expected.shape
    assert np.max(np.abs(actual - expected)) <= float(written.DoseGridScaling) * 0.500001
    assert written.DoseSummationType == "MULTI_PLAN"
    assert written.DoseType == "PHYSICAL"
    assert written.DoseUnits == "GY"
    assert written.BitsAllocated == 32
    assert written.SOPInstanceUID not in {pydicom.dcmread(first_path).SOPInstanceUID, pydicom.dcmread(second_path).SOPInstanceUID}
    assert {str(item.ReferencedSOPInstanceUID) for item in written.ReferencedRTPlanSequence} == {
        first_plan_uid,
        second_plan_uid,
    }
    assert len(written.ReferencedInstanceSequence) == 2
    assert all(
        item.PurposeOfReferenceCodeSequence[0].CodeValue == "121372"
        for item in written.ReferencedInstanceSequence
    )
    assert written.DerivationCodeSequence[0].CodeValue == "121370"
    assert audit.output_path == str(output_path)
    assert audit.input_maximum_doses_gy == (0.12, 0.24)
    assert audit.source_study_instance_uids_differ is True


def test_sum_rtdose_rejects_geometry_mismatch_without_resampling(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    first_path = tmp_path / "first.dcm"
    second_path = tmp_path / "second.dcm"
    pixels = np.ones((2, 2, 2), dtype=np.uint16)
    common = {"patient_id": "P", "frame_uid": frame_uid, "study_uid": generate_uid()}
    _write_plan_dose(first_path, pixels, plan_uid=generate_uid(), pixel_spacing=(2.0, 2.0), **common)
    _write_plan_dose(second_path, pixels, plan_uid=generate_uid(), pixel_spacing=(2.5, 2.0), **common)

    with pytest.raises(DoseSummationError, match="PixelSpacing"):
        sum_rtdose_files(first_path, second_path, tmp_path / "output.dcm")


def test_sum_rtdose_rejects_different_frames_of_reference(tmp_path: Path) -> None:
    first_path = tmp_path / "first.dcm"
    second_path = tmp_path / "second.dcm"
    pixels = np.ones((2, 2, 2), dtype=np.uint16)
    _write_plan_dose(
        first_path,
        pixels,
        plan_uid=generate_uid(),
        patient_id="P",
        frame_uid=generate_uid(),
        study_uid=generate_uid(),
    )
    _write_plan_dose(
        second_path,
        pixels,
        plan_uid=generate_uid(),
        patient_id="P",
        frame_uid=generate_uid(),
        study_uid=generate_uid(),
    )

    with pytest.raises(DoseSummationError, match="FrameOfReferenceUID mismatch"):
        sum_rtdose_files(first_path, second_path, tmp_path / "output.dcm")


def test_sum_rtdose_rejects_one_plan_mislabelled_as_multi_plan(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    first_path = tmp_path / "first.dcm"
    second_path = tmp_path / "second.dcm"
    pixels = np.ones((2, 2, 2), dtype=np.uint16)
    common = {
        "plan_uid": plan_uid,
        "patient_id": "P",
        "frame_uid": frame_uid,
        "study_uid": generate_uid(),
    }
    _write_plan_dose(first_path, pixels, **common)
    _write_plan_dose(second_path, pixels, **common)

    with pytest.raises(DoseSummationError, match="at least two distinct RTPLAN"):
        sum_rtdose_files(first_path, second_path, tmp_path / "output.dcm")
