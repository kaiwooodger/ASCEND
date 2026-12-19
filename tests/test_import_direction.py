"""Ratchet direct imports across presentation, calculation and validation boundaries."""

import ast
from importlib.util import resolve_name
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "ascend"
SCIENCE = {"layer1", "layer2", "layer3", "scientific"}
UI = {"gui", "web", "cli"}
BASE = {"core", "dicom", "models", "treatment", "persistence"}
# Public compatibility path, explicit validation entry points and reference readers.
EXCEPTIONS = {
    ("dicom.biological_rtstruct", "app.biological_rtstruct"),
    ("app.controller", "validation.eclipse_harness"),
    ("app.controller", "validation.volume_diagnostics"),
    ("cli", "validation.anisotropic"),
    ("cli", "validation.treatment_context"),
    ("validation.anisotropic.comparison", "app.controller"),
    ("validation.layer31", "layer3.lq.metrics"),
    ("validation.layer31", "layer3.lq.validation"),
    ("validation.layer31", "layer3.response.mlq"),
    ("validation.layer31", "layer3.tcp.service"),
    ("visualization.graph", "scientific.legacy"),
    ("visualization.biology.field_adapter", "scientific.legacy"),
}


def _imports(path: Path, module: str):
    """Resolve relative and local imports, including from-package imports."""
    package = module if path.stem == "__init__" else module.rpartition(".")[0]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            if base == "ascend":
                yield from (f"ascend.{alias.name}" for alias in node.names)
            else:
                yield base


def test_import_direction() -> None:
    """Reject new reverse dependencies and stale exceptions, including inside functions."""
    violations = set()
    for path in ROOT.rglob("*.py"):
        module = ".".join(path.relative_to(ROOT.parent).with_suffix("").parts).removesuffix(".__init__")
        source = module.removeprefix("ascend.")
        area = source.split(".")[0]
        forbidden = set()
        if area in UI:
            forbidden |= SCIENCE
        if area in BASE:
            forbidden |= SCIENCE | UI | {"app", "visualization"}
        if area in SCIENCE:
            forbidden |= UI | {"app"}
        if area in {"layer1", "layer2"}:
            forbidden.add("layer3")
        if area == "layer1":
            forbidden.add("layer2")
        if area == "visualization":
            forbidden |= SCIENCE | UI | {"app"}
        if area == "validation":
            forbidden |= UI | {"app", "layer1", "layer2", "layer3"}
        else:
            forbidden.add("validation")
        for target in _imports(path, module):
            if target.startswith("ascend.") and target.split(".")[1] in forbidden:
                violations.add((source, target.removeprefix("ascend.")))
    assert violations == EXCEPTIONS
