"""Measure source structure without importing ASCEND or modifying its code.

The report is evidence for review, not a correctness judgement. AST imports
include optional and type-only paths; cycles therefore require human inspection.
Radon and cognitive-complexity are optional audit dependencies, never runtime
requirements. Paths are repository-relative and no case data is inspected.
"""
from __future__ import annotations

import argparse
import ast
from collections import defaultdict
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import tokenize

ROOT = Path(__file__).resolve().parents[1]
SCOPES = ("ascend", "tests", "tools", "benchmarks", "validation")
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
CONTROL = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith, ast.Match)


def nesting(node: ast.AST, depth: int = 0) -> int:
    """Return maximum nested control-block depth, including exception handlers."""
    current = depth + int(isinstance(node, CONTROL))
    return max([current, *(nesting(child, current) for child in ast.iter_child_nodes(node))])


def definitions(tree: ast.AST, prefix: str = ""):
    """Yield qualified definitions, retaining nested functions for audit visibility."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, DEFINITIONS):
            name = f"{prefix}.{node.name}" if prefix else node.name
            yield name, node
            yield from definitions(node, name)
        else:
            yield from definitions(node, prefix)


def cycles(edges: dict[str, set[str]]) -> list[list[str]]:
    """Find strongly connected import groups; omit singleton non-recursive modules."""
    index = 0
    indices: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    active: set[str] = set()
    groups: list[list[str]] = []

    def visit(node: str) -> None:
        """Traverse one import component using Tarjan's low-link invariant."""
        nonlocal index
        indices[node] = low[node] = index
        index += 1
        stack.append(node)
        active.add(node)
        for target in sorted(edges.get(node, set())):
            if target not in indices:
                visit(target)
                low[node] = min(low[node], low[target])
            elif target in active:
                low[node] = min(low[node], indices[target])
        if low[node] == indices[node]:
            group = []
            while True:
                member = stack.pop()
                active.remove(member)
                group.append(member)
                if member == node:
                    break
            if len(group) > 1 or node in edges.get(node, set()):
                groups.append(sorted(group))

    for node in sorted(edges):
        if node not in indices:
            visit(node)
    return sorted(groups)


def audit(root: Path = ROOT) -> dict:
    """Inspect tracked Python sources and return JSON-compatible structural evidence.

    Documentation counts record presence only. Duplicate candidates compare ASTs
    without docstrings or definition names; they are not deletion instructions.
    Type coverage counts explicit argument/return annotations, excluding self/cls.
    """
    from radon.complexity import cc_visit
    from radon.metrics import mi_visit
    from radon.raw import analyze
    from cognitive_complexity.api import get_cognitive_complexity

    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
    paths = sorted(root / name for name in tracked if name.endswith(".py") and name.split("/")[0] in SCOPES)
    modules = {".".join(p.relative_to(root).with_suffix("").parts).removesuffix(".__init__"): p for p in paths}
    edges: dict[str, set[str]] = defaultdict(set)
    private = []
    duplicates: dict[str, list[str]] = defaultdict(list)
    files = {}
    for module, path in sorted(modules.items()):
        relative = path.relative_to(root).as_posix()
        with tokenize.open(path) as handle:
            source = handle.read()
        tree = ast.parse(source)
        locked = relative.startswith("ascend/scientific/legacy/")
        raw = analyze(source)
        functions = {}
        for name, node in definitions(tree):
            record = {"line": node.lineno, "lines": node.end_lineno - node.lineno + 1,
                      "kind": type(node).__name__, "documented": ast.get_docstring(node) is not None,
                      "public": all(not part.startswith("_") for part in name.split(".")),
                      "nesting": nesting(node)}
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
                args += [a for a in (node.args.vararg, node.args.kwarg) if a is not None]
                args = [a for a in args if a.arg not in ("self", "cls")]
                record.update(annotation_slots=len(args) + 1,
                              annotated=sum(a.annotation is not None for a in args) + int(node.returns is not None),
                              cognitive_complexity=get_cognitive_complexity(node))
                if record["lines"] >= 10 and not locked:
                    body = list(node.body)
                    if ast.get_docstring(node):
                        body = body[1:]
                    digest = hashlib.sha256(ast.dump(ast.Module(body=body, type_ignores=[])).encode()).hexdigest()
                    duplicates[digest].append(f"{relative}:{name}")
            functions[name] = record
        for block in cc_visit(source):
            key = block.name
            if key in functions:
                functions[key]["cyclomatic_complexity"] = block.complexity
            for method in getattr(block, "methods", []):
                key = f"{block.name}.{method.name}"
                if key in functions:
                    functions[key]["cyclomatic_complexity"] = method.complexity
        package = module if path.name == "__init__.py" else module.rpartition(".")[0]
        for node in ast.walk(tree):
            imports = []
            if isinstance(node, ast.Import):
                imports = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parts = package.split(".")
                    base = ".".join(parts[:len(parts) - node.level + 1] + ([base] if base else []))
                imports = [base, *(f"{base}.{alias.name}" for alias in node.names)]
                for alias in node.names:
                    if alias.name.startswith("_") and base.startswith("ascend.") and base != module:
                        private.append({"source": relative, "line": node.lineno, "target": base, "name": alias.name})
            for target in imports:
                if target in modules and target != module:
                    edges[module].add(target)
        files[relative] = {"bytes": path.stat().st_size, "physical_lines": raw.loc,
                           "logical_lines": raw.lloc, "source_lines": raw.sloc,
                           "maintainability_index": mi_visit(source, multi=True),
                           "locked": locked, "module_documented": ast.get_docstring(tree) is not None,
                           "definitions": functions}
    unlocked = [f for f in files.values() if not f["locked"]]
    defs = [d for f in unlocked for d in f["definitions"].values()]
    public = [d for d in defs if d["public"]]
    return {"schema_version": 1,
            "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
            "environment": {"python": platform.python_version(), "os": platform.platform(),
                            "tools": {name: importlib.metadata.version(name) for name in ("radon", "cognitive-complexity", "coverage")}},
            "summary": {"files": len(files), "bytes": sum(f["bytes"] for f in files.values()),
                        "physical_lines": sum(f["physical_lines"] for f in files.values()),
                        "logical_lines": sum(f["logical_lines"] for f in files.values()),
                        "unlocked_modules": len(unlocked), "documented_modules": sum(f["module_documented"] for f in unlocked),
                        "public_interfaces": len(public), "documented_public_interfaces": sum(d["documented"] for d in public),
                        "definitions": len(defs), "documented_definitions": sum(d["documented"] for d in defs),
                        "annotation_slots": sum(d.get("annotation_slots", 0) for d in defs),
                        "annotated_slots": sum(d.get("annotated", 0) for d in defs),
                        "private_imports": len(private)},
            "files": files, "imports": {k: sorted(v) for k, v in sorted(edges.items())},
            "cycles": cycles(edges), "private_imports": private,
            "duplicate_candidates": sorted(v for v in duplicates.values() if len(v) > 1)}


def main() -> None:
    """Write the explicitly requested evidence file; never rewrite source docstrings."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
