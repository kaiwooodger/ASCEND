"""Exercise architecture gates against deliberately invalid synthetic source trees."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess

import pytest

from tools.check_architecture import check


def _repository(root: Path, sources: dict[str, str]) -> None:
    """Create a minimal Git inventory; no application or clinical fixtures are loaded."""
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    evidence = root / "docs/refactoring/evidence"
    evidence.mkdir(parents=True)
    (evidence / "baseline-architecture.json").write_text(
        json.dumps({"files": {}, "imports": {}, "cycles": []}), encoding="utf-8",
    )
    (evidence / "protected-hashes.json").write_text("{}", encoding="utf-8")
    for name, source in sources.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")


def test_current_repository_obeys_the_architectural_contract() -> None:
    """Keep new documentation, import-cycle and shared-interface violations out of CI."""
    assert check() == []


@pytest.mark.parametrize("source, expected", [
    ('"""Example adapter."""\nfrom ascend.layer3.lq.basis import _deterministic_npz\n', "private subsystem dependency"),
    ('"""Example adapter."""\ndef undocumented():\n    return 1\n', "new undocumented interface"),
])
def test_gate_rejects_new_private_imports_and_documentation_gaps(tmp_path: Path, source: str, expected: str) -> None:
    """Detect bad source without importing it or relying on lint suppression."""
    _repository(tmp_path, {"ascend/gui/example.py": source})
    assert any(expected in finding for finding in check(tmp_path))


def test_gate_rejects_new_cycles_and_presentation_science_imports(tmp_path: Path) -> None:
    """Treat static dependency cycles and GUI-to-calculation edges as review failures."""
    _repository(tmp_path, {
        "ascend/gui/example.py": '"""Example view."""\nfrom ascend.layer3 import calculation\n',
        "ascend/layer3/calculation.py": '"""Example service."""\nfrom ascend.gui import example\n',
    })
    findings = check(tmp_path)
    assert any("new import cycle" in finding for finding in findings)
    assert any("new presentation/science dependency" in finding for finding in findings)
