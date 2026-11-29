"""Reject new documentation debt and prohibited cross-boundary dependencies.

The baseline inventories existing debt rather than granting blanket exceptions.
Checks use ASTs without importing Qt or scientific modules. Static call/import
rules supplement scientific tests; they cannot prove that a GUI contains no
mathematics or resolve every dynamic import.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import subprocess

try:
    from tools.audit_architecture import cycles, definitions
except ModuleNotFoundError:
    from audit_architecture import cycles, definitions

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "docs/refactoring/evidence/baseline-architecture.json"
SCOPES = {"ascend", "tests", "tools", "benchmarks", "validation"}
FORBIDDEN_PRIVATE = {
    ("ascend.layer2.graph.service", "_geometry"),
    ("ascend.layer3.lq.basis", "_deterministic_npz"),
    ("ascend.gui.layer22_viewer", "_material"),
    ("ascend.gui.layer22_viewer", "_mesh_renderer"),
}


def missing_documentation(relative: str, tree: ast.Module) -> set[str]:
    """Return exact module/definition locations lacking a docstring."""
    missing = set()
    if ast.get_docstring(tree) is None:
        missing.add(f"{relative}:<module>")
    for name, node in definitions(tree):
        if ast.get_docstring(node) is None:
            missing.add(f"{relative}:{name}")
    return missing


def check(root: Path = ROOT) -> list[str]:
    """Return deterministic findings; existing documentation gaps remain explicit."""
    baseline = json.loads((root / BASELINE.relative_to(ROOT)).read_text(encoding="utf-8"))
    allowed_missing = set()
    for relative, record in baseline["files"].items():
        if not record["module_documented"]:
            allowed_missing.add(f"{relative}:<module>")
        allowed_missing.update(f"{relative}:{name}" for name, item in record["definitions"].items()
                               if not item["documented"])
    candidates = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root,
    ).decode().split("\0")
    paths = sorted({root / name for name in candidates if name.endswith(".py")
                    and name.split("/")[0] in SCOPES and (root / name).is_file()})
    modules = {".".join(path.relative_to(root).with_suffix("").parts).removesuffix(".__init__"): path for path in paths}
    graph: dict[str, set[str]] = {}
    findings = []
    protected = json.loads((root / "docs/refactoring/evidence/protected-hashes.json").read_text())
    for relative, expected in protected.items():
        if hashlib.sha256((root / relative).read_bytes()).hexdigest() != expected:
            findings.append(f"protected source or contract changed: {relative}")
    baseline_edges = baseline["imports"]
    for module, path in modules.items():
        relative = path.relative_to(root).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if "ascend/scientific/legacy/" not in relative:
            findings.extend(f"new undocumented interface: {name}"
                            for name in missing_documentation(relative, tree) - allowed_missing)
        package = module if path.name == "__init__.py" else module.rpartition(".")[0]
        targets = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                targets.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parts = package.split(".")
                    base = ".".join(parts[:len(parts) - node.level + 1] + ([base] if base else []))
                targets.add(base)
                targets.update(f"{base}.{alias.name}" for alias in node.names)
                if relative.startswith("ascend/"):
                    findings.extend(f"private subsystem dependency: {relative} -> {base}.{alias.name}"
                                    for alias in node.names if (base, alias.name) in FORBIDDEN_PRIVATE)
        graph[module] = {target for target in targets if target in modules and target != module}
        if module.startswith(("ascend.gui.", "ascend.reporting.", "ascend.web.")):
            new_edges = graph[module] - set(baseline_edges.get(module, []))
            findings.extend(f"new presentation/science dependency requires review: {module} -> {target}"
                            for target in new_edges if target.startswith(("ascend.layer", "ascend.scientific")))
    original_cycles = {tuple(group) for group in baseline["cycles"]}
    findings.extend("new import cycle: " + " -> ".join(group) for group in cycles(graph)
                    if tuple(group) not in original_cycles)
    return sorted(findings)


def main() -> int:
    """Print reviewable violations and expose a fail-closed CI exit status."""
    findings = check()
    if findings:
        print("\n".join(findings))
        return 1
    print("Architecture and documentation ratchet passed; existing debt remains in the baseline audit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
