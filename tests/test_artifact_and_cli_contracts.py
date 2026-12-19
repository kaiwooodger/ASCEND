"""Regression checks for file evidence, CLI diagnostics and response defaults."""

import json
import os
from unittest.mock import patch

from ascend import cli
from ascend.core.artifacts import ArtifactReference, write_json
from ascend.core.hashing import file_hash
from ascend.layer3.lq.service import _default_status


def test_artifact_tracks_bytes_and_rejects_missing_evidence(tmp_path):
    """Whitespace and escaping contribute to the digest, even for equivalent JSON."""
    path = tmp_path / "result.json"
    assert not ArtifactReference(path, None).verified()
    payload = {"β": 2, "alpha": 1}
    write_json(path, payload)
    assert path.read_bytes() == json.dumps(payload, indent=2).replace("\n", os.linesep).encode()
    reference = ArtifactReference(path, file_hash(path))
    assert reference.verified()
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert not reference.verified()
    path.unlink()
    assert not reference.verified()


def test_status_preserves_explicit_decisions_and_scope_defaults():
    """An absent branch assessment must not imply a successful calculation."""
    for fallback in ("BLOCKED", "NOT_ASSESSED"):
        record = {}
        _default_status(record, fallback)
        assert record["status"] == fallback
        record = {"calculation_status": "completed_with_warnings"}
        _default_status(record, fallback)
        assert record["status"] == "WARN"
        _default_status(record, "BLOCKED")
        assert record["status"] == "WARN"


def test_volume_diagnostics_preserve_failure_exit_code(tmp_path, capsys):
    """Investigation reports the discrepancy without overriding its failed result."""
    with patch.object(cli, "_load_case"), patch.object(cli, "ApplicationController") as controller:
        controller.return_value.diagnose_eclipse_volume_discrepancies.return_value = {
            "case_id": "test", "structures": [{"roi_name": "GTV", "diagnostic_interpretation": "review"}],
            "artifacts": {},
        }
        assert cli.main(["diagnose-eclipse-volumes", "--case", str(tmp_path)]) == 4
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "investigated_with_preserved_failures"
    assert report["classifications"] == {"GTV": "review"}
