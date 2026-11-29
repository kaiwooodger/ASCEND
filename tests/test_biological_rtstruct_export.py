"""Verify biological field contour export against declared source geometry.

Synthetic DICOM identities and masks test structure links, geometry and export
provenance without asserting clinical suitability of derived contours."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile

import numpy as np
import pydicom
import pytest

from ascend.app.controller import ApplicationController
from ascend.dicom.biological_rtstruct import (
    FIELD_DEFINITIONS,
    _structure_set_identity,
    available_biological_rtstruct_fields,
    export_biological_rtstruct,
    load_biological_rtstruct_field,
)
from ascend.dicom.geometry import normalise_rtdose_geometry, serialise_geometry
from ascend.models.case import ASCENDCase, LayerRun
from ascend.models.config import CaseConfiguration
from ascend.validation.anisotropic.comparison import ANISOTROPIC_GRIDS
from ascend.validation.anisotropic.fixtures import write_dicom_fixture
from ascend.validation.provenance import canonical_hash, file_hash


def _prepared_case(root: Path, *, oblique: bool = False) -> tuple[ASCENDCase, Path]:
    source = write_dicom_fixture(root / "dicom", ANISOTROPIC_GRIDS[0])
    ct_paths = sorted(source.glob("CT_*.dcm"))
    dose_path = source / "RTDOSE.dcm"
    structure_path = source / "RTSTRUCT.dcm"
    if oblique:
        angle = np.deg2rad(31.0)
        column = np.asarray([np.cos(angle), np.sin(angle), 0.0])
        row = np.asarray([-np.sin(angle), np.cos(angle), 0.0])
        normal = np.cross(column, row)
        for path in ct_paths:
            image = pydicom.dcmread(path)
            index = int(path.stem.split("_")[-1])
            image.ImageOrientationPatient = [*column, *row]
            image.ImagePositionPatient = list(np.asarray(ANISOTROPIC_GRIDS[0].origin_xyz_mm) + index * normal)
            image.save_as(path, enforce_file_format=True)
        dose = pydicom.dcmread(dose_path)
        dose.ImageOrientationPatient = [*column, *row]
        dose.ImagePositionPatient = list(ANISOTROPIC_GRIDS[0].origin_xyz_mm)
        dose.save_as(dose_path, enforce_file_format=True)
    dose = pydicom.dcmread(dose_path)
    geometry = serialise_geometry(normalise_rtdose_geometry(dose))
    physical = np.asarray(dose.pixel_array, dtype=np.float32) * float(dose.DoseGridScaling)
    survival = np.exp(-physical).astype(np.float32)
    gtv = physical > 0.0
    archive = root / "layer31_survival.npz"
    np.savez_compressed(archive, voxel_survival_MLQ=survival, GTV_mask=gtv.astype(np.uint8))
    hashes = {
        "rtdose": file_hash(dose_path), "rtstruct": file_hash(structure_path),
        **{f"planning_image_{index}": file_hash(path) for index, path in enumerate(ct_paths, 1)},
    }
    case = ASCENDCase(str(root / "case"), "ASCEND_ANISOTROPIC_VALIDATION")
    case.selected_objects = {
        "image_series": [str(path) for path in reversed(ct_paths)],
        "rtstruct": str(structure_path), "rtdose": str(dose_path),
    }
    case.layer1 = LayerRun("layer1", "completed", "provisional", "L1_TEST", result={
        "manifest": {"validated_geometry": geometry, "input_file_hashes": hashes},
    })
    case.layer1_status = "PASS"
    case.layer3_1 = LayerRun("layer3_1", "completed_with_warnings", "provisional", "L31_TEST", result={
        "layer3_1b_high_dose_sfrt_response": {
            "formalism_id": "TEST_MLQ", "formalism_version": "test-v1",
            "parameter_set_id": "synthetic", "parameter_hash": "test-parameter-hash",
            "fraction_history_hash": "test-history-hash",
            "artifacts": {
                "survival_fields_path": str(archive),
                "survival_fields_sha256": file_hash(archive),
            },
        },
    })
    reduction = np.where(physical >= 10.0, 10.0, 0.0).astype(np.float32)
    layer32_archive = root / "layer32_fields.npz"
    np.savez_compressed(
        layer32_archive,
        final_survival_fraction=survival,
        biological_effect_equivalent_dose_gy=physical,
        additional_modelled_survival_reduction_percent=reduction,
        scaled_nonlocal_exposure=(reduction / 100.0).astype(np.float32),
        cumulative_nonlocal_hazard=reduction.astype(np.float32),
        gtv_mask=gtv.astype(np.uint8),
    )
    case.layer3_2 = LayerRun("layer3_2", "completed_with_warnings", "provisional", "L32_TEST", result={
        "algorithm_version": "test-layer32-v1",
        "geometry": {"model_crop_geometry": geometry},
        "model": {"parameters": {"nonlocal_scaling": 0.01}},
        "comparison_scenarios": [{"scenario": "synthetic"}],
        "provenance": {"layer3_2_parameter_hash": "test-layer32-parameters"},
        "artifacts": {"fields_path": str(layer32_archive), "fields_sha256": file_hash(layer32_archive)},
    })
    return case, structure_path


def test_ct_plane_rtstruct_export_is_separate_referenced_and_roundtrip_verified() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case, source_structure = _prepared_case(root)
        source_hash = file_hash(source_structure)
        result = export_biological_rtstruct(
            case, root / "export", "layer31_mlq_effect", [10.0], domain="gtv",
        )
        exported = pydicom.dcmread(result.rtstruct_path)
        source = pydicom.dcmread(source_structure, stop_before_pixels=True)
        manifest = json.loads(result.manifest_path.read_text())
        validation = json.loads(result.validation_path.read_text())

        assert file_hash(source_structure) == source_hash
        assert exported.SOPInstanceUID != source.SOPInstanceUID
        assert exported.SeriesInstanceUID != source.SeriesInstanceUID
        assert exported.ApprovalStatus == "UNAPPROVED"
        assert str(exported.StructureSetLabel) == "AS_EFF_GE_10_G"
        assert str(exported.StructureSetName) == "ASCEND L3.1 MLQ effect >= 10 [GTV]"
        assert str(exported.SeriesDescription) == str(exported.StructureSetName)
        assert "field=Layer 3.1 accumulated MLQ effect" in str(exported.StructureSetDescription)
        assert str(exported.StructureSetROISequence[0].ROIName) == "AS_EFF_GE_10"
        assert len(exported.ROIContourSequence[0].ContourSequence) > 0
        assert all(
            len(contour.ContourImageSequence) == 1
            for contour in exported.ROIContourSequence[0].ContourSequence
        )
        assert manifest["output"]["source_rtstruct_modified"] is False
        assert manifest["output"]["structure_set_label"] == "AS_EFF_GE_10_G"
        assert manifest["output"]["structure_set_name"] == "ASCEND L3.1 MLQ effect >= 10 [GTV]"
        assert manifest["validation_status"] == "PASS"
        assert validation["status"] == "PASS"
        assert validation["roi_results"][0]["dice"] >= 0.99
        assert validation["roi_results"][0]["symmetric_difference_voxels"] <= 1


def test_multiple_thresholds_are_identifiable_at_structure_set_level() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case, _source = _prepared_case(root)
        result = export_biological_rtstruct(
            case, root / "export", "layer31_mlq_effect", [1.0, 2.0, 3.0], domain="gtv",
        )
        exported = pydicom.dcmread(result.rtstruct_path, stop_before_pixels=True)
        assert str(exported.StructureSetLabel) == "AS_EFF_GE_1T3_G"
        assert str(exported.StructureSetName) == "ASCEND L3.1 MLQ effect >= 1,2,3 [GTV]"
        assert [str(item.ROIName) for item in exported.StructureSetROISequence] == [
            "AS_EFF_GE_1", "AS_EFF_GE_2", "AS_EFF_GE_3",
        ]


def test_structure_set_identity_obeys_dicom_lengths_for_every_field() -> None:
    thresholds = [0.000123, 0.000456, 0.00123, 0.00456, 0.0123, 0.0456, 0.123, 0.456, 1.23, 4.56, 12.3, 45.6]
    for definition in FIELD_DEFINITIONS.values():
        identity = _structure_set_identity(definition, thresholds, definition.default_operator, "field")
        assert len(identity["label"]) <= 16
        assert len(identity["name"]) <= 64
        assert len(identity["series_description"]) <= 64
        assert definition.label in identity["description"]
        assert "domain=FIELD" in identity["description"]


def test_oblique_patient_space_export_preserves_ct_plane_references() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case, _source = _prepared_case(root, oblique=True)
        result = export_biological_rtstruct(case, root / "export", "layer31_mlq_effect", [10.0])
        exported = pydicom.dcmread(result.rtstruct_path)
        images = {
            str(pydicom.dcmread(path, stop_before_pixels=True).SOPInstanceUID): pydicom.dcmread(path, stop_before_pixels=True)
            for path in case.selected_objects["image_series"]
        }
        for contour in exported.ROIContourSequence[0].ContourSequence:
            uid = str(contour.ContourImageSequence[0].ReferencedSOPInstanceUID)
            image = images[uid]
            orientation = np.asarray(image.ImageOrientationPatient, dtype=float)
            normal = np.cross(orientation[:3], orientation[3:])
            normal /= np.linalg.norm(normal)
            points = np.asarray(contour.ContourData, dtype=float).reshape(-1, 3)
            expected = float(np.asarray(image.ImagePositionPatient, dtype=float) @ normal)
            assert np.max(np.abs(points @ normal - expected)) < 1.0e-4


def test_source_tampering_blocks_export() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case, _source = _prepared_case(root)
        ct_path = Path(case.selected_objects["image_series"][0])
        ct_path.write_bytes(ct_path.read_bytes() + b"tampered")
        try:
            export_biological_rtstruct(case, root / "export", "layer31_mlq_effect", [10.0])
        except ValueError as exc:
            assert "SOURCE_CT_HASH_MISMATCH" in str(exc)
        else:
            raise AssertionError("Tampered CT input was accepted")


def test_failed_readback_validation_does_not_publish_partial_package(monkeypatch: pytest.MonkeyPatch) -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case, _source = _prepared_case(root)
        destination = root / "export"

        def reject_readback(*_args: object, **_kwargs: object) -> None:
            raise ValueError("synthetic readback rejection")

        monkeypatch.setattr("ascend.dicom.biological_rtstruct.validate_selected_contours", reject_readback)
        with pytest.raises(ValueError, match="synthetic readback rejection"):
            export_biological_rtstruct(case, destination, "layer31_mlq_effect", [10.0])
        assert not destination.exists()
        assert not list(root.glob(".export.tmp-*"))


def test_available_fields_require_current_materialised_results() -> None:
    with tempfile.TemporaryDirectory() as directory:
        case, _source = _prepared_case(Path(directory))
        assert [item.field_id for item in available_biological_rtstruct_fields(case)] == [
            "layer31_mlq_survival", "layer31_mlq_effect",
            "layer32_final_survival", "layer32_final_effect_equivalent", "layer32_additional_reduction",
            "layer32_scaled_nonlocal_effect", "layer32_nonlocal_exposure",
        ]


def test_layer32_nonlocal_consequence_exports_with_explicit_research_semantics() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case, _source = _prepared_case(root)
        result = export_biological_rtstruct(
            case, root / "export", "layer32_additional_reduction", [5.0], domain="field",
        )
        dataset = pydicom.dcmread(result.rtstruct_path)
        manifest = json.loads(result.manifest_path.read_text())
        assert str(dataset.StructureSetROISequence[0].ROIName) == "AS_NLR_GE_5"
        assert manifest["field"]["units"] == "% relative to LQ baseline"
        assert "Not toxicity" in manifest["field"]["research_warning"]
        assert manifest["contouring"]["domain"] == "field"


def test_direct_rtdose_threshold_matches_exported_effect_equivalent_roi() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        case, _source = _prepared_case(root)
        dose_path = Path(case.selected_objects["rtdose"])
        dose = pydicom.dcmread(dose_path)
        direct_dose = np.asarray(dose.pixel_array, dtype=np.float32) * float(dose.DoseGridScaling)
        threshold = 10.0
        expected_voxels = int(np.count_nonzero(direct_dose >= threshold))

        result = export_biological_rtstruct(
            case, root / "dose-threshold-export", "layer32_final_effect_equivalent", [threshold], domain="field",
        )
        qa = result.manifest["rois"][0]["qa"]
        assert qa["source_voxels"] == expected_voxels
        assert qa["roundtrip_voxels"] == expected_voxels
        assert qa["dice"] == 1.0
        assert qa["symmetric_difference_voxels"] == 0


def test_complete_dicom_to_layer31_to_deferred_rtstruct_export_workflow() -> None:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source = write_dicom_fixture(root / "dicom", ANISOTROPIC_GRIDS[0])
        controller = ApplicationController()
        case = controller.import_case(source, root / "case")
        configuration = CaseConfiguration.from_dict(json.loads((source / "validation_config.json").read_text()))
        controller.configure(configuration)
        assert controller.run_layer1().calculation_status in {"completed", "completed_with_warnings"}
        assert controller.run_layer22().calculation_status in {"completed", "completed_with_warnings"}
        gtv = next(
            item for item in case.layer1.result["manifest"]["roi_inventory"]
            if item["canonical_mapping"] == "GTV"
        )
        case.configuration.layer31_roi_parameters = [{
            "roi_identity": gtv["roi_identity"], "alpha_beta_gy": 10.0,
            "parameter_source": "synthetic validation", "parameter_source_type": "configured_reference",
            "parameter_set_version": "validation-v1", "assignment_method": "validation",
        }]
        case.configuration.layer31_mlq_tumour_parameters = {
            "parameter_set_id": "validation-tumour-v1", "parameter_source": "synthetic validation",
            "model_source": "specified validation equation", "alpha_per_gy": 0.3, "beta_per_gy2": 0.03,
            "delta_per_gy": 0.02, "repair_half_time": 0.5,
            "treatment_delivery_time": 0.2, "time_unit": "hours",
        }
        case.configuration.treatment_approach = "LRT_INTEGRATED"
        case.configuration.treatment_components = [{
            "component_id": "LRT", "component_type": "LRT", "fraction_count": 1,
            "source": "synthetic_validation",
        }]
        case.configuration.layer31_component_sources = [{
            "component_id": "LRT", "layer1_result_path": case.layer1.result_path,
            "fraction_dose_model": "identical_fractions",
        }]
        case.configuration_hash = canonical_hash(case.configuration.to_dict())
        case.save()
        layer31 = controller.run_layer31()
        assert layer31.calculation_status in {"completed", "completed_with_warnings"}
        assert layer31.result["layer3_1b_high_dose_sfrt_response"]["artifacts"]["materialisation_status"] == "not_materialised"
        assert "layer31_mlq_effect" in [item.field_id for item in available_biological_rtstruct_fields(case)]

        field = load_biological_rtstruct_field(case, "layer31_mlq_effect")
        threshold = float(np.median(field.values[field.gtv_mask]))
        exported = controller.export_biological_rtstruct(
            root / "export", "layer31_mlq_effect", [threshold], operator="ge", domain="gtv",
        )
        assert exported.rtstruct_path.is_file()
        assert exported.manifest["validation_status"] == "PASS"
        identity = controller.export_biological_rtstruct(
            root / "identity-export", "layer31_mlq_survival", [1.0], operator="le", domain="gtv",
        )
        identity_qa = identity.manifest["rois"][0]["qa"]
        assert identity_qa["source_voxels"] == int(np.count_nonzero(field.gtv_mask))
        assert identity_qa["roundtrip_voxels"] == int(np.count_nonzero(field.gtv_mask))
        assert identity_qa["dice"] == 1.0
        assert identity_qa["symmetric_difference_voxels"] == 0
        assert Path(
            case.layer3_1.result["layer3_1b_high_dose_sfrt_response"]["artifacts"]["survival_fields_path"]
        ).is_file()
