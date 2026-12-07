"""Exercise manifest integrity, interrupted writes and backup recovery."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ascend.models.case import ASCENDCase


class CaseRepositoryTests(unittest.TestCase):
    """Verify that case manifests survive failed and corrupted writes."""

    def test_interrupted_replacement_preserves_previous_manifest(self) -> None:
        """A failed atomic replacement must leave the prior manifest readable."""
        with tempfile.TemporaryDirectory() as directory:
            case = ASCENDCase(directory, case_id="FIRST")
            path = case.save()
            original = path.read_bytes()
            case.case_id = "SECOND"
            with patch("ascend.persistence.case_repository.os.replace", side_effect=OSError("interrupted")):
                with self.assertRaisesRegex(OSError, "interrupted"):
                    case.save()
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(ASCENDCase.load(path).case_id, "FIRST")
            self.assertEqual(list(Path(directory).glob(".ascend_case.*.tmp")), [])

    def test_corrupt_primary_recovers_prior_valid_manifest(self) -> None:
        """Loading a corrupt primary must recover the last valid save."""
        with tempfile.TemporaryDirectory() as directory:
            case = ASCENDCase(directory, case_id="FIRST")
            path = case.save()
            case.case_id = "SECOND"
            case.save()
            path.write_text("{truncated", encoding="utf-8")
            self.assertEqual(ASCENDCase.load(path).case_id, "FIRST")

    def test_invalid_manifest_without_backup_is_rejected(self) -> None:
        """Reject malformed case records when no recovery copy exists."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ascend_case.json"
            path.write_text(json.dumps({"case_root": directory}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "layer1 record"):
                ASCENDCase.load(path)


if __name__ == "__main__":
    unittest.main()
