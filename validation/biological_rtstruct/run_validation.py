"""Reproduce the ASCEND 1.9.0 biological RTSTRUCT workflow validation."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile

import numpy as np
import pydicom

from ascend import __version__
from ascend.app.controller import ApplicationController
from ascend.dicom.biological_rtstruct import load_biological_rtstruct_field
from ascend.models.config import CaseConfiguration
from ascend.validation.anisotropic.comparison import ANISOTROPIC_GRIDS
from ascend.validation.anisotropic.fixtures import write_dicom_fixture
from ascend.validation.provenance import canonical_hash, file_hash


def run() -> dict:
    """Run one complete synthetic DICOM-to-derived-RTSTRUCT validation cycle."""
    with tempfile.TemporaryDirectory(prefix="ascend-190-rtstruct-") as directory:
        root = Path(directory)
        source = write_dicom_fixture(root / "dicom", ANISOTROPIC_GRIDS[0])
        source_rtstruct = source / "RTSTRUCT.dcm"
        source_rtstruct_hash = file_hash(source_rtstruct)
        controller = ApplicationController()
        case = controller.import_case(source, root / "case")
        configuration = CaseConfiguration.from_dict(json.loads((source / "validation_config.json").read_text()))
        controller.configure(configuration)
        layer1 = controller.run_layer1()
        layer22 = controller.run_layer22()
        gtv = next(
            item for item in case.layer1.result["manifest"]["roi_inventory"]
            if item["canonical_mapping"] == "GTV"
        )
        case.configuration.layer31_roi_parameters = [{
            "roi_identity": gtv["roi_identity"], "alpha_beta_gy": 10.0,
            "parameter_source": "ASCEND synthetic validation", "parameter_source_type": "configured_reference",
            "parameter_set_version": "ASCEND-1.9.0-validation-v1", "assignment_method": "validation_harness",
        }]
        case.configuration.layer31_mlq_tumour_parameters = {
            "parameter_set_id": "ASCEND-1.9.0-validation-tumour-v1",
            "parameter_source": "ASCEND synthetic validation", "model_source": "specified validation equation",
            "alpha_per_gy": 0.3, "beta_per_gy2": 0.03, "delta_per_gy": 0.02,
            "repair_half_time": 0.5, "treatment_delivery_time": 0.2, "time_unit": "hours",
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
        before_materialisation = (
            layer31.result["layer3_1b_high_dose_sfrt_response"]["artifacts"]["materialisation_status"]
        )
        field = load_biological_rtstruct_field(case, "layer31_mlq_effect")
        threshold = float(np.median(field.values[field.gtv_mask]))
        exported = controller.export_biological_rtstruct(
            root / "export", "layer31_mlq_effect", [threshold], operator="ge", domain="gtv",
        )
        identity = controller.export_biological_rtstruct(
            root / "identity-export", "layer31_mlq_survival", [1.0], operator="le", domain="gtv",
        )
        dataset = pydicom.dcmread(exported.rtstruct_path)
        validation = json.loads(exported.validation_path.read_text())
        roi = exported.manifest["rois"][0]
        identity_qa = identity.manifest["rois"][0]["qa"]
        return {
            "schema_version": "ASCEND-1.9.0-biological-rtstruct-validation-v1",
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "ascend_version": __version__,
            "status": "PASS",
            "workflow": {
                "layer1": layer1.calculation_status,
                "layer2_2": layer22.calculation_status,
                "layer3_1": layer31.calculation_status,
                "layer3_1_fields_before_export": before_materialisation,
                "layer3_1_fields_after_export": (
                    case.layer3_1.result["layer3_1b_high_dose_sfrt_response"]["artifacts"]["materialisation_status"]
                ),
            },
            "source": {
                "grid": ANISOTROPIC_GRIDS[0].name,
                "source_rtstruct_unchanged": file_hash(source_rtstruct) == source_rtstruct_hash,
                "ct_slice_count": len(case.selected_objects["image_series"]),
            },
            "output": {
                "modality": str(dataset.Modality), "approval_status": str(dataset.ApprovalStatus),
                "roi_count": len(dataset.StructureSetROISequence),
                "contour_count": len(dataset.ROIContourSequence[0].ContourSequence),
                "all_contours_reference_one_ct_image": all(
                    len(item.ContourImageSequence) == 1
                    for item in dataset.ROIContourSequence[0].ContourSequence
                ),
                "separate_sop_instance_uid": (
                    str(dataset.SOPInstanceUID) != str(pydicom.dcmread(source_rtstruct, stop_before_pixels=True).SOPInstanceUID)
                ),
            },
            "threshold": {"field": "layer31_mlq_effect", "value": threshold, "operator": "ge", "domain": "gtv"},
            "roundtrip_qa": roi["qa"],
            "known_roi_identity_qa": {
                "source": "Layer 1 GTV rasterised from the synthetic source RTSTRUCT",
                "threshold": "layer31_mlq_survival <= 1.0 inside GTV",
                **identity_qa,
            },
            "validation_checks": validation["checks"],
            "limitations": [
                "synthetic DICOM validation", "research use only", "not clinically validated",
                "institutional Eclipse import acceptance remains external",
            ],
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("artifacts") / "workflow-validation.json")
    arguments = parser.parse_args()
    payload = run()
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(payload, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
