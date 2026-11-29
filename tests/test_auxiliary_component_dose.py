"""Verify auxiliary RTDOSE/RTPLAN intake, immutable artifacts and source identity.

Synthetic cases cover explicit attestations, fraction histories, coverage gates
and invalidation; passing these tests is computational verification only."""

from __future__ import annotations

from pathlib import Path
import math
import json

import numpy as np
import pydicom
import pytest
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.sequence import Sequence
from pydicom.uid import ExplicitVRLittleEndian, RTDoseStorage, RTPlanStorage, generate_uid

from ascend.app.controller import ApplicationController
from ascend.layer1.component_dose import (
    ComponentDoseValidationError,
    auxiliary_grid_differences,
    find_referenced_rtplan_in_dose_directory,
    load_auxiliary_component_dose,
    validate_auxiliary_component_dose,
)
from ascend.layer3.history import reconstruct_fraction_history
from ascend.layer3.lq.service import Layer31Service
from ascend.layer3.response.mlq import mlq_effect
from ascend.validation.provenance import file_hash
from ascend.models.config import CaseConfiguration
from ascend.treatment.models import TreatmentContext

from .helpers import mask_hash, synthetic_case


def _write_plan(
    path: Path, *, patient_id: str, frame_uid: str, plan_uid: str,
    fractions: int, prescription_gy: float = 20.0,
) -> None:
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
    reference.TargetPrescriptionDose = prescription_gy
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
    dose_uid: str | None = None,
    pixels_gy: np.ndarray | None = None,
    shape: tuple[int, int, int] = (21, 21, 21),
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
    offset_step: float = 1.0,
) -> None:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = RTDoseStorage
    meta.MediaStorageSOPInstanceUID = dose_uid or generate_uid()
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
    dose.Rows = shape[1]
    dose.Columns = shape[2]
    dose.NumberOfFrames = shape[0]
    dose.ImagePositionPatient = list(origin)
    dose.ImageOrientationPatient = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    dose.PixelSpacing = [spacing, spacing]
    dose.GridFrameOffsetVector = [float(index) * offset_step for index in range(shape[0])]
    dose.FrameIncrementPointer = [0x3004000C]
    dose.SamplesPerPixel = 1
    dose.PhotometricInterpretation = "MONOCHROME2"
    dose.BitsAllocated = 16
    dose.BitsStored = 16
    dose.HighBit = 15
    dose.PixelRepresentation = 0
    dose.DoseGridScaling = 0.01
    pixels = (
        np.full(shape, round(dose_gy / 0.01), dtype="<u2")
        if pixels_gy is None
        else np.rint(np.asarray(pixels_gy) / 0.01).astype("<u2")
    )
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


def _restrict_primary_analysis_masks(case) -> None:
    """Keep all Module 3 roles inside an otherwise smaller cERT dose grid."""
    manifest = case.layer1.result["manifest"]
    archive_path = Path(manifest["mask_export"]["path"])
    with np.load(archive_path, allow_pickle=False) as stored:
        arrays = {key: np.asarray(stored[key]).copy() for key in stored.files}
    gtv = np.zeros((21, 21, 21), dtype=np.uint8)
    gtv[4:17, 4:17, 4:17] = 1
    high = arrays["VTVH"].astype(np.uint8) * gtv
    arrays.update({"GTV": gtv, "PTVLOW": gtv.copy(), "VTVH": high,
                   "VTVL": (gtv.astype(bool) & ~high.astype(bool)).astype(np.uint8)})
    np.savez_compressed(archive_path, **arrays)
    manifest["mask_export"]["sha256"] = file_hash(archive_path)
    for key in ("GTV", "PTVLOW", "VTVH", "VTVL"):
        mask = arrays[key].astype(bool)
        manifest["mask_export"]["structures"][key]["mask_sha256"] = mask_hash(mask)
        manifest["mask_export"]["structures"][key]["voxel_count"] = int(mask.sum())
    Path(case.layer1.result_path).write_text(json.dumps(case.layer1.result, indent=2), encoding="utf-8")
    case.save()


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


def test_optional_incremental_lrt_compares_cert_only_with_combined_course(tmp_path: Path) -> None:
    frame_uid, plan_uid = generate_uid(), generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid,
                fractions=20, prescription_gy=45.0)
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid,
                plan_uid=plan_uid, dose_gy=45.0)
    ApplicationController(case).add_auxiliary_component_dose(dose_path, plan_path)
    parameters = {
        "parameter_set_id": "synthetic-cert-lrt", "parameter_source": "synthetic test",
        "model_source": "specified test equation", "alpha_per_gy": 0.3,
        "beta_per_gy2": 0.03, "delta_per_gy": 0.02,
        "repair_half_time": 0.5, "treatment_delivery_time": 0.2,
        "time_unit": "hours",
    }
    case.configuration.layer31_mlq_tumour_parameters = parameters
    case.configuration.layer31_incremental_lrt_enabled = True
    record = Layer31Service().run(case).result
    comparison = record["layer3_1b_incremental_lrt_comparison"]
    assert comparison["status"] == "WARN"
    assert comparison["arms"]["cert_only"]["fraction_count"] == 20
    assert comparison["arms"]["cert_plus_lrt"]["fraction_counts"] == {"cERT": 20, "LRT": 1}
    expected_cert_sf = math.exp(-20 * mlq_effect(np.asarray([2.25]), parameters)[0])
    assert comparison["arms"]["cert_only"]["mean_tumour_survival_fraction"] == pytest.approx(expected_cert_sf)
    assert comparison["arms"]["cert_plus_lrt"]["mean_tumour_survival_fraction"] == pytest.approx(
        record["layer3_1b_high_dose_sfrt_response"]["mean_tumour_survival_fraction"]
    )
    assert comparison["comparison"]["relative_sf_reduction_fraction"] > 0
    assert comparison["arms"]["cert_only"]["gtv_physical_dose"]["dose_mean_gy"] == pytest.approx(45.0)
    assert comparison["arms"]["cert_plus_lrt"]["gtv_physical_dose"]["dose_min_gy"] == pytest.approx(50.0)
    coverage = comparison["peripheral_target_coverage"]
    assert coverage["cert_only_v95_pct"] == pytest.approx(100.0)
    assert coverage["cert_plus_lrt_v95_pct"] == pytest.approx(100.0)
    assert coverage["v95_threshold_gy"] == pytest.approx(42.75)
    assert comparison["provenance"]["cert_plan_uids"] != comparison["provenance"]["lrt_plan_uids"]
    assert next(row for row in record["workflow_branches"]
                if row["branch"] == "cERT versus cERT + LRT")["complete"]

    case.configuration.layer31_incremental_lrt_enabled = False
    disabled = Layer31Service().run(case).result["layer3_1b_incremental_lrt_comparison"]
    assert disabled["status"] == "NOT_ASSESSED"
    assert disabled["arms"] == {}


def test_incremental_lrt_toggle_blocks_without_separate_cert_source(tmp_path: Path) -> None:
    case = _primary_case(tmp_path, generate_uid())
    case.configuration.layer31_incremental_lrt_enabled = True
    case.configuration.layer31_mlq_tumour_parameters = {
        "parameter_set_id": "synthetic-lrt-only", "parameter_source": "synthetic test",
        "model_source": "specified test equation", "alpha_per_gy": 0.3,
        "beta_per_gy2": 0.03, "delta_per_gy": 0.02,
        "repair_half_time": 0.5, "treatment_delivery_time": 0.2,
        "time_unit": "hours",
    }
    result = Layer31Service().run(case).result
    comparison = result["layer3_1b_incremental_lrt_comparison"]
    assert comparison["status"] == "BLOCKED"
    assert comparison["reason"] == "SEPARATE_SEQUENTIAL_LRT_AND_CERT_EVENTS_REQUIRED"
    assert result["workflow_status"] == "partial"
    assert any("cERT versus cERT + LRT" in reason for reason in result["blocking_reasons"])


def test_incremental_lrt_toggle_round_trips_with_case_configuration() -> None:
    configuration = CaseConfiguration(layer31_incremental_lrt_enabled=True)
    restored = CaseConfiguration.from_dict(configuration.to_dict())
    restored.validate()
    assert restored.layer31_incremental_lrt_enabled is True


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
    cert_frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=cert_frame_uid, plan_uid=plan_uid, fractions=10)
    _write_dose(
        dose_path,
        patient_id=case.case_id,
        frame_uid=cert_frame_uid,
        plan_uid=plan_uid,
        spacing=1.5,
    )
    with pytest.raises(ComponentDoseValidationError, match="GEOMETRY_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)
    component_root = case.root / "validated" / "components"
    assert not component_root.exists() or not list(component_root.rglob("component_dose_result.json"))


def test_explicit_resampling_interpolates_to_primary_grid_and_records_qa(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "RP.cert.dcm", tmp_path / "RD.cert.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=20)
    zz, yy, xx = np.indices((11, 11, 11), dtype=np.float32)
    source_values = 1.0 + 0.6 * zz + 0.4 * yy + 0.2 * xx
    _write_dose(
        dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid,
        spacing=2.0, offset_step=2.0, shape=(11, 11, 11), pixels_gy=source_values,
    )
    assert set(auxiliary_grid_differences(case, dose_path)) == {"offsets", "spacing", "spacing_zyx_mm", "shape"}
    with pytest.raises(ComponentDoseValidationError, match="GEOMETRY_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)

    payload = ApplicationController(case).add_auxiliary_component_dose(
        dose_path, plan_path, resample_to_primary=True,
    )
    stored, resampled = load_auxiliary_component_dose(payload["result_path"])
    target_z, target_y, target_x = np.indices((21, 21, 21), dtype=np.float32)
    expected = 1.0 + 0.3 * target_z + 0.2 * target_y + 0.1 * target_x
    assert resampled.shape == (21, 21, 21)
    assert np.allclose(resampled, expected, atol=0.011)
    assert payload["status"] == "WARN"
    assert stored["manifest"]["validated_geometry"]["shape"] == [21, 21, 21]
    assert stored["manifest"]["source_geometry_identity"]["shape"] == [11, 11, 11]
    assert stored["validation"]["resampling"] == "WARN_EXPLICIT_TRILINEAR_RESEARCH"
    qa = stored["provenance"]["resampling_qa"]
    assert qa["extrapolated_target_voxels"] == 0
    assert qa["source_dose_voxel_sha256"] != stored["manifest"]["dose_voxel_sha256"]
    assert not (Path(payload["result_path"]).parent / "resampled_dose.npy").exists()

    context = TreatmentContext.from_case(case.configuration, case.layer1.result["manifest"])
    history = reconstruct_fraction_history(case.configuration.layer31_component_sources, context).history
    assert history is not None
    assert history.metadata()["number_of_biological_fraction_events"] == 21
    assert history.gate_results[1].status == "WARN"
    assert history.provenance["resampled_sources"][0]["dose_uid"] == stored["manifest"]["rtdose_uid"]


def test_explicit_resampling_rejects_uncovered_primary_grid_and_frame_mismatch(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "RP.cert.dcm", tmp_path / "RD.cert.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=20)
    _write_dose(
        dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid,
        spacing=2.0, offset_step=2.0, shape=(10, 11, 11),
    )
    with pytest.raises(ComponentDoseValidationError, match="RESAMPLING_COVERAGE_INSUFFICIENT"):
        validate_auxiliary_component_dose(case, dose_path, plan_path, resample_to_primary=True)
    assert not list((case.root / "validated" / "components").rglob("component_dose_result.json"))

    other_frame = generate_uid()
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=other_frame, plan_uid=plan_uid, fractions=20)
    _write_dose(
        dose_path, patient_id=case.case_id, frame_uid=other_frame, plan_uid=plan_uid,
        spacing=2.0, offset_step=2.0, shape=(11, 11, 11),
    )
    with pytest.raises(ComponentDoseValidationError, match="RESAMPLING_FRAME_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path, resample_to_primary=True)


def test_roi_scoped_resampling_keeps_selected_rois_and_blocks_full_maps(tmp_path: Path) -> None:
    frame_uid, plan_uid = generate_uid(), generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    _restrict_primary_analysis_masks(case)
    plan_path, dose_path = tmp_path / "RP.cert.dcm", tmp_path / "RD.cert.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid,
                plan_uid=plan_uid, fractions=20, prescription_gy=45.0)
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid,
                plan_uid=plan_uid, shape=(17, 17, 17), origin=(2.0, 2.0, 2.0), dose_gy=45.0)

    controller = ApplicationController(case)
    payload = controller.add_auxiliary_component_dose(
        dose_path, plan_path, resample_to_primary=True, allow_roi_scoped_coverage=True,
    )
    qa = payload["provenance"]["resampling_qa"]
    assert qa["coverage_mode"] == "selected_module3_rois_only"
    assert qa["unavailable_target_fraction"] > 0.02
    assert qa["extrapolated_target_voxels"] == 0
    assert payload["validation"]["resampling"] == "WARN_EXPLICIT_TRILINEAR_ROI_SCOPED_RESEARCH"
    stored, mapped_dose = load_auxiliary_component_dose(payload["result_path"])
    availability = np.load(stored["manifest"]["dose_availability_export"]["path"], allow_pickle=False)
    assert availability[0, 0, 0] == 0
    assert mapped_dose[0, 0, 0] == 0.0
    assert availability[10, 10, 10] == 1
    assert mapped_dose[10, 10, 10] == pytest.approx(45.0)
    assert stored["provenance"]["roi_coverage_scope"]["selected_mask_sha256"]["GTV"]

    case.configuration.layer31_mlq_tumour_parameters = {
        "parameter_set_id": "synthetic-roi-scoped", "parameter_source": "synthetic test",
        "model_source": "specified test equation", "alpha_per_gy": 0.3,
        "beta_per_gy2": 0.03, "delta_per_gy": 0.02,
        "repair_half_time": 0.5, "treatment_delivery_time": 0.2,
        "time_unit": "hours",
    }
    case.configuration.layer31_incremental_lrt_enabled = True
    case.configuration.layer31_materialise_full_maps_on_run = True
    record = controller.run_layer31()
    assert record.result["spatial_coverage"]["status"] == "SELECTED_MODULE3_ROIS_ONLY"
    assert record.result["layer3_1b_incremental_lrt_comparison"]["status"] == "WARN"
    assert record.result["layer3_1b_high_dose_sfrt_response"]["artifacts"]["materialisation_status"] == "not_materialised"
    with pytest.raises(ValueError, match="ROI_SCOPED_CERT_FULL_VOLUME_MAPS_UNAVAILABLE"):
        controller.layer31_service.materialise_visualisation_fields(case)
    with pytest.raises(ValueError, match="ROI_SCOPED_CERT_FULL_VOLUME_MAPS_UNAVAILABLE"):
        controller.layer31_service.export(
            case, tmp_path / "map-exports",
            full_maps=[({"rtstruct_sop_instance_uid": "1.2.4", "roi_number": 1}, 10.0)],
        )
    with pytest.raises(ValueError, match="ROI_SCOPED_CERT_LAYER32_UNAVAILABLE"):
        controller.layer32_service.run(case)

    case.effective_structure_roles["T_L"] = "changed-analysis-target"
    stale = controller.layer31_service.run(case)
    assert stale.calculation_status == "blocked"
    assert "AUXILIARY_COMPONENT_ROI_SCOPE_STALE" in (stale.error or "")


def test_roi_scoped_resampling_still_rejects_uncovered_gtv(tmp_path: Path) -> None:
    frame_uid, plan_uid = generate_uid(), generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "RP.cert.dcm", tmp_path / "RD.cert.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid,
                plan_uid=plan_uid, fractions=20)
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid,
                plan_uid=plan_uid, shape=(17, 17, 17), origin=(2.0, 2.0, 2.0))
    with pytest.raises(ComponentDoseValidationError, match="ROI_COVERAGE_INSUFFICIENT"):
        validate_auxiliary_component_dose(
            case, dose_path, plan_path,
            resample_to_primary=True, allow_roi_scoped_coverage=True,
        )
    assert not list((case.root / "validated" / "components").rglob("component_dose_result.json"))


def test_attested_same_ct_frame_exception_resamples_and_preserves_evidence(tmp_path: Path) -> None:
    primary_frame, cert_frame, plan_uid = generate_uid(), generate_uid(), generate_uid()
    case = _primary_case(tmp_path, primary_frame)
    plan_path, dose_path = tmp_path / "RP.cert.dcm", tmp_path / "RD.cert.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=cert_frame, plan_uid=plan_uid, fractions=20)
    _write_dose(
        dose_path, patient_id=case.case_id, frame_uid=cert_frame, plan_uid=plan_uid,
        spacing=2.0, offset_step=2.0, shape=(11, 11, 11), dose_gy=20.0,
    )
    with pytest.raises(ComponentDoseValidationError, match="RESAMPLING_FRAME_MISMATCH"):
        validate_auxiliary_component_dose(case, dose_path, plan_path, resample_to_primary=True)
    with pytest.raises(ComponentDoseValidationError, match="FRAME_IDENTITY_ATTESTATION_REQUIRED"):
        validate_auxiliary_component_dose(
            case, dose_path, plan_path, resample_to_primary=True,
            allow_frame_of_reference_mismatch=True,
        )

    payload = ApplicationController(case).add_auxiliary_component_dose(
        dose_path, plan_path, resample_to_primary=True,
        allow_frame_of_reference_mismatch=True,
        frame_identity_attestation="Same CT and contour overlays independently verified for this case.",
    )
    stored, dose = load_auxiliary_component_dose(payload["result_path"])
    assert payload["status"] == "WARN"
    assert dose.shape == (21, 21, 21)
    assert np.allclose(dose, 20.0)
    assert stored["manifest"]["frame_of_reference_uid"] == primary_frame
    assert stored["manifest"]["source_geometry_identity"]["frame_of_reference_uid"] == cert_frame
    assert stored["validation"]["frame_of_reference"] == "WARN_PRIMARY_FRAME_UID_IDENTITY_ATTESTED"
    assert stored["provenance"]["frame_uid_assumption"]["identity_transform_attested"] is True
    assert "Same CT" in stored["provenance"]["frame_uid_assumption"]["attestation"]
    assert stored["provenance"]["resampling_qa"]["registration"] == "user_attested_identity_coordinates_no_registration"
    context = TreatmentContext.from_case(case.configuration, case.layer1.result["manifest"])
    history = reconstruct_fraction_history(case.configuration.layer31_component_sources, context).history
    assert history is not None
    assert history.gate_results[1].status == "WARN"
    assert history.gate_results[1].evidence["registration"] == "explicit_attested_identity_frame_resampling_to_primary"
    assert history.provenance["frame_uid_assumptions"][0]["identity_transform_attested"] is True


def test_managed_cert_45_gy_in_20_fractions_has_distinct_sources_and_not_double_lrt(tmp_path: Path) -> None:
    primary_frame = generate_uid()
    cert_frame = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, primary_frame)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(
        plan_path, patient_id=case.case_id, frame_uid=cert_frame,
        plan_uid=plan_uid, fractions=20, prescription_gy=45.0,
    )
    _write_dose(
        dose_path, patient_id=case.case_id, frame_uid=cert_frame,
        plan_uid=plan_uid, dose_gy=45.0,
    )
    controller = ApplicationController(case)
    payload = controller.add_auxiliary_component_dose(dose_path, plan_path)
    assert payload["status"] == "WARN"
    assert payload["validation"]["frame_of_reference"] == "WARN_PRIMARY_FRAME_UID_ASSUMED"
    assert payload["validation"]["primary_grid_compatibility"] == "PASS_NUMERIC_GRID_EXACT"
    assert payload["fraction_count"] == 20
    assert payload["prescription_gy"] == 45.0
    assert payload["dose_per_fraction_gy"] == 2.25
    assert payload["dose_representation"] == "cumulative_course_total"
    assert case.configuration.treatment_components[1]["rx_low_gy"] == 45.0
    assert case.configuration.treatment_components[1]["dose_object_uid"] != (
        case.layer1.result["manifest"]["rtdose_uid"]
    )
    assert case.configuration.treatment_components[1]["plan_uid"] != (
        case.layer1.result["manifest"]["rtplan_uid"]
    )
    assert payload["manifest"]["dose_voxel_sha256"] != payload["manifest"]["primary_dose_voxel_sha256"]
    assert case.configuration.layer31_component_sources[1]["component_dose_result_path"] == payload["result_path"]

    basis_result, components, history_build = controller.layer31_service.build_basis_with_history(case)
    assert basis_result.reason is None
    assert [component["component_id"] for component in components] == ["LRT", "cERT"]
    history = history_build.history
    assert history is not None
    assert history.metadata()["number_of_biological_fraction_events"] == 21
    assert [(event.physical_components, event.multiplicity) for event in history.events] == [
        (("LRT",), 1), (("cERT",), 20),
    ]
    assert history.gate_results[1].status == "WARN"
    assert np.isclose(history.events[1].combined_fraction_dose_field[0, 0, 0], 2.25)
    assert np.isclose(basis_result.basis.p_map[0, 0, 0], 50.0)
    assert np.isclose(basis_result.basis.p_map[10, 6, 6], 65.0)
    assert np.isclose(basis_result.basis.q_map[0, 0, 0], 126.25)
    assert np.isclose(basis_result.basis.q_map[10, 6, 6], 501.25)
    assert basis_result.basis.source_hashes["LRT:dose:1"] != basis_result.basis.source_hashes["cERT:dose:1"]


def test_auxiliary_rejects_reused_primary_uid_and_identical_voxel_field(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    primary_manifest = case.layer1.result["manifest"]
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    new_plan_uid = generate_uid()
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=new_plan_uid, fractions=20)
    _write_dose(
        dose_path, patient_id=case.case_id, frame_uid=frame_uid,
        plan_uid=new_plan_uid, dose_uid=primary_manifest["rtdose_uid"],
    )
    with pytest.raises(ComponentDoseValidationError, match="PRIMARY_DOSE_REUSED"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)

    _write_plan(
        plan_path, patient_id=case.case_id, frame_uid=frame_uid,
        plan_uid=primary_manifest["rtplan_uid"], fractions=20,
    )
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=primary_manifest["rtplan_uid"])
    with pytest.raises(ComponentDoseValidationError, match="PRIMARY_PLAN_REUSED"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)

    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=new_plan_uid, fractions=20)
    with np.load(primary_manifest["mask_export"]["path"], allow_pickle=False) as archive:
        primary_dose = archive["dose_gy"]
    _write_dose(
        dose_path, patient_id=case.case_id, frame_uid=frame_uid,
        plan_uid=new_plan_uid, pixels_gy=primary_dose,
    )
    with pytest.raises(ComponentDoseValidationError, match="PRIMARY_DOSE_REUSED"):
        validate_auxiliary_component_dose(case, dose_path, plan_path)


def test_remove_auxiliary_clears_sources_but_preserves_immutable_artifact(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(plan_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, fractions=20)
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid)
    controller = ApplicationController(case)
    payload = controller.add_auxiliary_component_dose(dose_path, plan_path)
    controller.remove_auxiliary_component_dose()
    assert case.auxiliary_component_doses == []
    assert [source["component_id"] for source in case.configuration.layer31_component_sources] == ["LRT"]
    assert [component["component_id"] for component in case.configuration.treatment_components] == ["LRT"]
    assert Path(payload["result_path"]).is_file()


def test_configuration_save_restores_managed_cert_and_primary_sources(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    plan_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    plan_path, dose_path = tmp_path / "cert-plan.dcm", tmp_path / "cert-dose.dcm"
    _write_plan(
        plan_path, patient_id=case.case_id, frame_uid=frame_uid,
        plan_uid=plan_uid, fractions=20, prescription_gy=45.0,
    )
    _write_dose(dose_path, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=plan_uid, dose_gy=45.0)
    controller = ApplicationController(case)
    payload = controller.add_auxiliary_component_dose(dose_path, plan_path)
    staged = CaseConfiguration.from_dict(case.configuration.to_dict())
    staged.layer31_component_sources = [{
        "component_id": "cERT",
        "fraction_dose_model": "identical_fractions",
        "layer1_result_path": case.layer1.result_path,
        "fraction_count": 1,
    }]
    staged.treatment_components[1]["prescription_gy"] = 2.25
    controller.configure(staged)
    assert [source["component_id"] for source in case.configuration.layer31_component_sources] == ["LRT", "cERT"]
    assert case.configuration.layer31_component_sources[1]["component_dose_result_path"] == payload["result_path"]
    assert case.configuration.treatment_components[1]["prescription_gy"] == 45.0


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


def test_auxiliary_plan_discovery_uses_dose_reference_not_primary_plan(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    primary_plan = tmp_path / "RP.primary.dcm"
    cert_plan = tmp_path / "RP.cert.dcm"
    cert_dose = tmp_path / "RD.cert.dcm"
    cert_uid = generate_uid()
    _write_plan(
        primary_plan, patient_id=case.case_id, frame_uid=frame_uid,
        plan_uid=case.layer1.result["manifest"]["rtplan_uid"], fractions=1,
    )
    _write_plan(cert_plan, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=cert_uid, fractions=20)
    _write_dose(cert_dose, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=cert_uid)

    assert find_referenced_rtplan_in_dose_directory(cert_dose) == cert_plan.resolve()
    cert_plan.unlink()
    assert find_referenced_rtplan_in_dose_directory(cert_dose) is None
    with pytest.raises(ComponentDoseValidationError, match="PLAN_LINK_MISMATCH") as failure:
        validate_auxiliary_component_dose(case, cert_dose, primary_plan)
    message = str(failure.value)
    assert cert_uid in message
    assert str(primary_plan) in message
    assert case.layer1.result["manifest"]["rtplan_uid"] in message


def test_auxiliary_rejects_stale_primary_layer1_plan_selection(tmp_path: Path) -> None:
    frame_uid = generate_uid()
    case = _primary_case(tmp_path, frame_uid)
    selected_lrt_plan = tmp_path / "RP.selected-LRT.dcm"
    cert_plan = tmp_path / "RP.cert.dcm"
    cert_dose = tmp_path / "RD.cert.dcm"
    selected_uid, cert_uid = generate_uid(), generate_uid()
    _write_plan(selected_lrt_plan, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=selected_uid, fractions=1)
    _write_plan(cert_plan, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=cert_uid, fractions=20)
    _write_dose(cert_dose, patient_id=case.case_id, frame_uid=frame_uid, plan_uid=cert_uid)
    case.selected_objects["rtplan"] = str(selected_lrt_plan)

    with pytest.raises(ComponentDoseValidationError, match="PRIMARY_VALIDATION_STALE") as failure:
        validate_auxiliary_component_dose(case, cert_dose, cert_plan)
    assert selected_uid in str(failure.value)
    assert case.layer1.result["manifest"]["rtplan_uid"] in str(failure.value)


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
