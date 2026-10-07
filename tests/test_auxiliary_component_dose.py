from __future__ import annotations

from pathlib import Path

import numpy as np
import pydicom
import pytest
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import ExplicitVRLittleEndian, RTDoseStorage, RTPlanStorage, generate_uid

from ascend.app.controller import ApplicationController
from ascend.layer1.component_dose import (
    ComponentDoseValidationError,
    load_auxiliary_component_dose,
    validate_auxiliary_component_dose,
)
from ascend.layer3.history import reconstruct_fraction_history
from ascend.treatment.models import TreatmentContext

from .helpers import synthetic_case


def _write_plan(path: Path, *, patient_id: str, frame_uid: str, plan_uid: str, fractions: int) -> None:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = RTPlanStorage
    meta.MediaStorageSOPInstanceUID = plan_uid
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    plan = FileDataset(str(path), {}, file_meta=meta, preamble=b"\0" * 128)
    plan.SOPClassUID = RTPlanStorage
    plan.SOPInstanceUID = plan_uid
    plan.Modality = "RTPLAN"
    plan.PatientID = patient_id
    plan.StudyInstanceUID = generate_uid()
    plan.SeriesInstanceUID = generate_uid()
    plan.FrameOfReferenceUID = frame_uid
    plan.RTPlanLabel = "cERT"
    group = Dataset()
    group.FractionGroupNumber = 1
    group.NumberOfFractionsPlanned = fractions
    group.ReferencedBeamSequence = Sequence([])
    plan.FractionGroupSequence = Sequence([group])
    reference = Dataset()
    reference.DoseReferenceNumber = 1
    reference.DoseReferenceType = "TARGET"
    reference.TargetPrescriptionDose = 20.0
    plan.DoseReferenceSequence = Sequence([reference])
    plan.save_as(path, enforce_file_format=True)


def _write_dose(
    path: Path,
    *,
    patient_id: str,
    frame_uid: str,
    plan_uid: str,
    summation_type: str = "PLAN",
    spacing: float = 1.0,
    dose_gy: float = 20.0,
) -> None:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = RTDoseStorage
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    dose = FileDataset(str(path), {}, file_meta=meta, preamble=b"\0" * 128)
    dose.SOPClassUID = RTDoseStorage
    dose.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    dose.Modality = "RTDOSE"
    dose.PatientID = patient_id
    dose.StudyInstanceUID = generate_uid()
    dose.SeriesInstanceUID = generate_uid()
    dose.FrameOfReferenceUID = frame_uid
    dose.DoseUnits = "GY"
    dose.DoseType = "PHYSICAL"
    dose.DoseSummationType = summation_type
    referenced_plan = Dataset()
    referenced_plan.ReferencedSOPClassUID = RTPlanStorage
    referenced_plan.ReferencedSOPInstanceUID = plan_uid
    dose.ReferencedRTPlanSequence = Sequence([referenced_plan])
    shape = (21, 21, 21)
    dose.Rows = shape[1]
    dose.Columns = shape[2]
    dose.NumberOfFrames = shape[0]
    dose.ImagePositionPatient = [0.0, 0.0, 0.0]
    dose.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    dose.PixelSpacing = [spacing, spacing]
    dose.GridFrameOffsetVector = [float(index) for index in range(shape[0])]
    dose.FrameIncrementPointer = [0x3004000C]
    dose.SamplesPerPixel = 1
    dose.PhotometricInterpretation = "MONOCHROME2"
    dose.BitsAllocated = 16
    dose.BitsStored = 16
    dose.HighBit = 15
    dose.PixelRepresentation = 0
    dose.DoseGridScaling = 0.01
    pixels = np.full(shape, round(dose_gy / 0.01), dtype="<u2")
    dose.PixelData = pixels.tobytes()
    dose.save_as(path, enforce_file_format=True)


def _primary_case(tmp_path: Path, frame_uid: str):
    case = synthetic_case(tmp_path / "primary")
    case.layer1.result["manifest"]["frame_of_reference_uid"] = frame_uid
    Path(case.layer1.result_path).write_text(__import__("json").dumps(case.layer1.result, indent=2))
    case.configuration.treatment_approach = "LRT_ALONE"
    case.configuration.treatment_delivery_mode = "partial_volume_lrt"
    case.configuration.treatment_components = [{
        "component_id": "LRT", "component_type": "LRT", "fraction_count": 1,
        "prescription_gy": 20.0, "source": "protocol_configuration",
    }]
    case.configuration.selected_treatment_component_id = "LRT"
    case.save()
    return case


def test_auxiliary_plan_total_is_published_and_registered(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=10)
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid)

    payload = ApplicationController(case).add_auxiliary_component_dose(dose_path, plan_path)

    result_path = Path(payload["result_path"])
    assert result_path == case.root / "validated" / "components" / "cERT" / payload["run_id"] / "component_dose_result.json"
    assert payload["dose_representation"] == "cumulative_course_total"
    assert payload["fraction_count"] == 10
    stored, dose = load_auxiliary_component_dose(result_path)
    assert stored["manifest"]["primary_layer1_run_id"] == case.layer1.run_id
    assert np.allclose(dose, 20.0)
    assert [item["component_id"] for item in case.configuration.layer31_component_sources] == ["LRT", "cERT"]
    assert case.configuration.layer31_component_sources[1]["managed_source"] is True
    assert case.configuration.treatment_approach == "LRT_SEQUENTIAL_CERT"

    context = TreatmentContext.from_case(case.configuration, case.layer1.result["manifest"])
    history = reconstruct_fraction_history(case.configuration.layer31_component_sources, context).history
    assert history is not None
    cert_event = next(item for item in history.events if item.physical_components == ("cERT",))
    assert cert_event.multiplicity == 10
    assert np.allclose(cert_event.combined_fraction_dose_field, 2.0)


def test_complete_layer31_basis_accepts_managed_auxiliary_component(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=10)
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid)
    controller = ApplicationController(case)
    controller.add_auxiliary_component_dose(dose_path, plan_path)

    basis_result, components, history_build = controller.layer31_service.build_basis_with_history(case)

    assert basis_result.reason is None
    assert basis_result.basis is not None
    assert history_build.history is not None
    assert [item["component_id"] for item in components] == ["LRT", "cERT"]
    assert [item.component_id for item in basis_result.basis.components] == ["LRT", "cERT"]
    assert {item.treatment_component for item in basis_result.basis.roi_history} == {"LRT"}
    assert np.allclose(basis_result.basis.p_map[0, 0, 0], 25.0)
    assert np.allclose(basis_result.basis.p_map[10, 6, 6], 40.0)
    assert np.allclose(basis_result.basis.q_map[0, 0, 0], 65.0)
    assert np.allclose(basis_result.basis.q_map[10, 6, 6], 440.0)

    record = controller.run_layer31()
    assert record.error is None
    assert record.result is not None
    assert record.result.get("reason") != "missing_validated_component_dose"


def test_auxiliary_fraction_dose_is_not_divided_again(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-fraction.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=10)
    _write_dose(
        dose_path,
        patient_id=case.case_id,
        frame_uid=frame_uid,
        plan_uid=plan_uid,
        summation_type="FRACTION",
        dose_gy=2.0,
    )
    payload = validate_auxiliary_component_dose(case, dose_path, plan_path)
    component = {
        "component_id": "cERT",
        "fraction_count": payload["fraction_count"],
        "fraction_dose_model": "identical_fractions",
        "component_dose_result_path": payload["result_path"],
        "dose_representation": payload["dose_representation"],
    }
    case.configuration.treatment_approach = "CERT_ONLY"
    context = TreatmentContext.from_case(case.configuration, case.layer1.result["manifest"])
    history = reconstruct_fraction_history([component], context).history
    assert history is not None
    assert np.allclose(history.events[0].combined_fraction_dose_field, 2.0)
    assert history.events[0].multiplicity == 10


def test_auxiliary_geometry_mismatch_fails_before_publication(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=10)
    _write_dose(
        dose_path,
        patient_id=case.case_id,
        frame_uid=frame_uid,
        plan_uid=plan_uid,
        spacing=1.5,
    )
    with pytest.raises(ComponentDoseValidationError, match="GEOMETRY_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)
    component_root = case.root / "validated" / "components"
    assert not component_root.exists() or not list(component_root.rglob("component_dose_result.json"))


def test_auxiliary_plan_linkage_and_patient_identity_fail_closed(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=10)
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=generate_uid())
    with pytest.raises(ComponentDoseValidationError, match="PLAN_LINK_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)

    _write_dose(dose_path, patient_id="OTHER", frame_uid=frame_uid, plan_uid=plan_uid)
    with pytest.raises(ComponentDoseValidationError, match="SOURCE_PATIENT_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)


def test_primary_patient_id_mismatch_requires_and_records_explicit_attestation(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id="AUXILIARY-ID", frame_uid=frame_uid, plan_uid=plan_uid, fractions=10)
    _write_dose(dose_path, patient_id="AUXILIARY-ID", frame_uid=frame_uid, plan_uid=plan_uid)

    with pytest.raises(ComponentDoseValidationError, match="PATIENT_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)
    with pytest.raises(ComponentDoseValidationError, match="ATTESTATION_REQUIRED"):
        validate_auxiliary_component_dose(
            case,
            dose_path,
            plan_path,
            allow_primary_patient_id_mismatch=True,
        )

    payload = ApplicationController(case).add_auxiliary_component_dose(
        dose_path,
        plan_path,
        allow_primary_patient_id_mismatch=True,
        patient_identity_attestation="Verified against the institutional patient record by the importing user.",
    )

    assert payload["status"] == "WARN"
    assert payload["calculation_status"] == "completed_with_warnings"
    assert payload["interpretation_status"] == "provisional"
    assert payload["validation"]["patient_identity"] == "WARN_PRIMARY_PATIENT_ID_MISMATCH_OVERRIDDEN"
    override = payload["provenance"]["patient_identity_override"]
    assert override == {
        "applied": True,
        "primary_patient_id": case.case_id,
        "auxiliary_patient_id": "AUXILIARY-ID",
        "rtdose_rtplan_patient_id_match": True,
        "attestation": "Verified against the institutional patient record by the importing user.",
    }
    assert payload["warnings"]
    assert case.auxiliary_component_doses[0]["patient_identity_status"] == (
        "WARN_PRIMARY_PATIENT_ID_MISMATCH_OVERRIDDEN"
    )

    stored, dose = load_auxiliary_component_dose(payload["result_path"])
    assert stored["validation"]["patient_identity"] == "WARN_PRIMARY_PATIENT_ID_MISMATCH_OVERRIDDEN"
    assert np.allclose(dose, 20.0)

    context = TreatmentContext.from_case(case.configuration, case.layer1.result["manifest"])
    history = reconstruct_fraction_history(case.configuration.layer31_component_sources, context)
    assert history.status == "WARN"
    assert history.history is not None
    assert history.history.warnings == tuple(payload["warnings"])
    assert history.gate_results[0].status == "WARN"
