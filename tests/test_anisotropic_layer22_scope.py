"""Verify Layer 2.2 grid-scope classification without silently changing geometry.

Computable extended grids retain their warning and validation-evidence boundary."""

from __future__ import annotations

import unittest

from ascend.validation.anisotropic.comparison import (
    ANISOTROPIC_GRIDS,
    validate_complete_dicom_pipeline,
    validate_grid,
)


class AnisotropicLayer22ScopeTests(unittest.TestCase):
    def test_anisotropic_input_at_or_below_2mm_runs_with_scope_warning(self) -> None:
        result = validate_grid(ANISOTROPIC_GRIDS[1])
        self.assertEqual(result["layer1"]["calculation_status"], "completed")
        self.assertEqual(result["layer2_1"]["status"], "PASS")
        self.assertEqual(result["layer2_2"]["calculation_status"], "completed_with_warnings")
        self.assertEqual(result["layer2_2"]["reason"], "anisotropic_grid_outside_original_validation_scope")

    def test_anisotropic_input_above_2mm_runs_with_unvalidated_warning(self) -> None:
        for grid in ANISOTROPIC_GRIDS[2:]:
            with self.subTest(grid=grid.name):
                result = validate_grid(grid)
                self.assertEqual(result["layer1"]["calculation_status"], "completed")
                self.assertEqual(result["layer2_1"]["status"], "PASS")
                self.assertEqual(result["layer2_2"]["calculation_status"], "completed_with_warnings")
                self.assertEqual(result["layer2_2"]["reason"], "regular_native_grid_above_2mm_unvalidated")

    def test_coarse_fixture_with_two_valid_edges_is_an_expected_fail_closed_result(self) -> None:
        result = validate_complete_dicom_pipeline(ANISOTROPIC_GRIDS[3])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["layer2_2_calculation_status"], "blocked")
        self.assertEqual(result["layer2_2_expected_status"], ["blocked"])
        self.assertEqual(
            result["layer2_2_error"],
            "Only 2 valid edges were available; at least 3 are required.",
        )


if __name__ == "__main__":
    unittest.main()
