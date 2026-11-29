"""Verify Layer 1 DICOM preparation and downstream handoff as an integrated workflow.

Synthetic object chains exercise validation, geometry, masks and stored evidence."""

from __future__ import annotations

import json
import copy
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pydicom

from ascend.app.controller import ApplicationController
from ascend.layer1.artifacts import canonical_scientific_payload
from ascend.models.config import CaseConfiguration
from ascend.scientific.legacy import layer1_validated as locked
from ascend.validation.provenance import file_hash
from benchmarks.generate_eclipse_fixture import generate


class Layer1V2IntegrationTests(unittest.TestCase):
    def test_selective_raster_cache_and_locked_scientific_equivalence(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = generate(root / "source", 24, 24, 8, 8, 4)
            structure = pydicom.dcmread(source / "RTSTRUCT.dcm")
            structure.StructureSetROISequence[4].ROIName = "Heart"
            heart_contour = copy.deepcopy(structure.ROIContourSequence[0])
            heart_contour.ReferencedROINumber = 5
            structure.ROIContourSequence.append(heart_contour)
            structure.save_as(source / "RTSTRUCT.dcm", write_like_original=False)
            paths = {
                "rtdose": source / "RTDOSE.dcm", "rtstruct": source / "RTSTRUCT.dcm",
                "rtplan": source / "RTPLAN.dcm",
                "image_series": sorted(source.glob("CT_*.dcm")),
            }
            locked_result = locked.validate(paths, None, "", "", "simultaneous_integrated_lrt", "GTV")
            controller = ApplicationController()
            case = controller.import_case(source, root / "case")
            configuration = CaseConfiguration.from_dict(json.loads((source / "benchmark_config.json").read_text()))
            controller.configure(configuration)
            bound_gtv = dict(case.configuration.structure_bindings["GTV"])
            identity_configuration = CaseConfiguration.from_dict(case.configuration.to_dict())
            identity_configuration.structure_roles["GTV"] = "stale-display-name"
            controller.configure(identity_configuration)
            self.assertEqual(case.configuration.structure_bindings["GTV"], bound_gtv)
            first = controller.run_layer1()
            self.assertFalse(first.result["manifest"]["cache"]["cache_hit"])
            self.assertFalse(any("No TPS DVH reference CSV" in warning for warning in first.warnings))
            self.assertEqual(
                first.result["manifest"]["dvh_eligibility_schema_version"],
                "ASCEND-TPS-DVH-ROI-eligibility-v1",
            )
            self.assertEqual(len(first.result["manifest"]["dvh_verified_rois"]), 4)
            self.assertEqual(first.result["manifest"]["rtplan_delivery"]["status"], "available")
            self.assertEqual(
                first.result["manifest"]["rtplan_delivery"]["schema_version"],
                "ASCEND-RTPLAN-delivery-v2",
            )
            treatment_context = first.result["manifest"]["treatment_context"]
            self.assertEqual(treatment_context["schema_version"], "ASCEND-TreatmentContext-v2")
            self.assertEqual(len(treatment_context["treatment_context_hash"]), 64)
            self.assertFalse(treatment_context["provenance"]["implicit_dose_warping"])
            inventory = first.result["manifest"]["roi_inventory"]
            self.assertEqual(len(inventory), 8)
            self.assertEqual(sum(item["rasterisation_status"] == "rasterised" for item in inventory), 4)
            self.assertTrue(all(
                item["rasterisation_status"] == "not_rasterised" for item in inventory if item["roi_number"] > 4
            ))
            additional_identity = dict(next(item for item in inventory if item["original_name"] == "Heart")["roi_identity"])
            self.assertEqual({row["Structure"] for row in first.result["dvh_summary"]}, {"GTV", "PTVLOW", "VTVH", "VTVL"})
            for name in ("GTV", "PTVLOW", "VTVH", "VTVL"):
                with np.load(first.result["manifest"]["mask_export"]["path"], allow_pickle=False) as archive:
                    self.assertTrue(np.array_equal(archive[name], locked_result.mask_arrays[name]))
            case.layer1 = first
            second = controller.run_layer1()
            self.assertTrue(second.result["manifest"]["cache"]["cache_hit"])
            self.assertEqual(
                file_hash(first.result["manifest"]["mask_export"]["path"]),
                file_hash(second.result["manifest"]["mask_export"]["path"]),
            )
            self.assertEqual(
                file_hash(first.result["manifest"]["validated_native_dose"]["path"]),
                file_hash(second.result["manifest"]["validated_native_dose"]["path"]),
            )
            self.assertEqual(canonical_scientific_payload(first.result), canonical_scientific_payload(second.result))
            self.assertFalse(any(path.name.startswith(".tmp-") for path in (root / "case" / "validated").iterdir()))

            expanded = CaseConfiguration.from_dict(case.configuration.to_dict())
            expanded.layer1_rasterisation_rois = [additional_identity]
            controller.configure(expanded)
            self.assertIn(case.layer1.calculation_status, {"completed", "completed_with_warnings"})
            self.assertNotIn(additional_identity, case.configuration.layer1_rasterisation_rois)
            dvh_path = Path(case.configuration.tps_metrics_csv)
            dvh_path.write_text(
                dvh_path.read_text(encoding="utf-8")
                + f"ASCEND_BENCHMARK,{structure.SOPInstanceUID},5,Heart,D2,10,Gy\n"
                + f"ASCEND_BENCHMARK,{structure.SOPInstanceUID},5,Heart,D95,10,Gy\n",
                encoding="utf-8",
            )
            controller.configure(CaseConfiguration.from_dict(case.configuration.to_dict()))
            self.assertEqual(case.layer1.calculation_status, "stale")
            rerun = controller.run_layer1()
            selected = next(
                item for item in rerun.result["manifest"]["roi_inventory"]
                if item["roi_identity"] == additional_identity
            )
            self.assertEqual(selected["rasterisation_status"], "rasterised")
            analytical = CaseConfiguration.from_dict(case.configuration.to_dict())
            analytical.layer31c_oar_rois = [additional_identity]
            controller.configure(analytical)
            self.assertIn(case.layer1.calculation_status, {"completed", "completed_with_warnings"})
            self.assertIn(case.layer1_status, {"PASS", "WARN"})

    def test_uniform_anisotropic_grid_at_or_below_2mm_passes_layer22_grid_gate(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = generate(root / "source", 24, 24, 8, 8, 4)
            for path in [source / "RTDOSE.dcm", *source.glob("CT_*.dcm")]:
                dataset = pydicom.dcmread(path)
                dataset.PixelSpacing = [1.0, 2.0]
                dataset.save_as(path, write_like_original=False)
            controller = ApplicationController()
            case = controller.import_case(source, root / "case")
            controller.configure(CaseConfiguration.from_dict(json.loads((source / "benchmark_config.json").read_text())))
            layer1 = controller.run_layer1()
            self.assertNotEqual(layer1.calculation_status, "failed")
            layer21 = controller.run_layer21()
            self.assertIn(layer21.calculation_status, {"completed", "completed_with_warnings"})
            layer22 = controller.run_layer22()
            self.assertNotEqual(layer22.calculation_status, "outside_validated_scope")
            self.assertNotIn("spacing", (layer22.error or "").lower())


if __name__ == "__main__":
    unittest.main()
