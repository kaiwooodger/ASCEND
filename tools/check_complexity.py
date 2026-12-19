"""Check decision counts in maintained package code without requiring Git history."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "ascend"
LIMITS = {"decisions": 7032, "maximum": 43, "at_least_25": 47, "at_least_15": 143}


def complexity(function: ast.FunctionDef) -> int:
    """Count boolean links separately and include nested blocks in the enclosing function."""
    return 1 + sum(
        len(node.values) - 1 if isinstance(node, ast.BoolOp) else 1
        for node in ast.walk(function)
        if isinstance(node, (ast.If, ast.IfExp, ast.For, ast.While, ast.ExceptHandler, ast.BoolOp, ast.comprehension))
    )


def measure(root: Path) -> dict[str, int]:
    """Exclude byte-locked snapshots, which cannot be refactored independently."""
    scores = [
        complexity(node)
        for path in root.rglob("*.py") if "legacy" not in path.relative_to(root).parts
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.FunctionDef)
    ]
    return {
        "decisions": sum(score - 1 for score in scores),
        "maximum": max(scores),
        "at_least_25": sum(score >= 25 for score in scores),
        "at_least_15": sum(score >= 15 for score in scores),
    }


if __name__ == "__main__":
    results = measure(ROOT)
    print(results)
    for metric, limit in LIMITS.items():
        if results[metric] > limit:
            raise SystemExit(f"{metric} increased to {results[metric]} (limit {limit})")
