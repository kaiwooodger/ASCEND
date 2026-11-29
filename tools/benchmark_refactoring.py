"""Measure a synthetic workflow, repeated basis access and cold controller imports.

Run in a quiet environment with identical dependency versions before and after a
refactor. Timings are observations, not CI thresholds. Fixtures are generated in
a temporary directory; only aggregate timings and source identity are written.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def benchmark(repeats: int) -> dict:
    """Return individual timings and medians; retain cache-hit evidence per repeat."""
    from ascend.layer3.lq.service import Layer31Service
    from tests.cross_platform_report import generate_report
    from tests.helpers import synthetic_case

    samples = []
    for _ in range(repeats):
        start = perf_counter()
        report = generate_report()
        workflow = perf_counter() - start
        with tempfile.TemporaryDirectory(prefix="ascend-refactor-benchmark-") as directory:
            case = synthetic_case(Path(directory))
            service = Layer31Service()
            start = perf_counter()
            first, _ = service.build_basis(case)
            cold_basis = perf_counter() - start
            start = perf_counter()
            second, _ = service.build_basis(case)
            warm_basis = perf_counter() - start
            if first.basis is None or second.basis is None:
                raise RuntimeError("Synthetic basis construction was blocked.")
            hit = second.basis.cache_hit
        start = perf_counter()
        subprocess.run([sys.executable, "-c", "import ascend.app.controller"], check=True, cwd=ROOT,
                       stdout=subprocess.DEVNULL)
        cold_import = perf_counter() - start
        samples.append({"workflow_seconds": workflow, "cold_basis_seconds": cold_basis,
                        "warm_basis_seconds": warm_basis, "cold_import_seconds": cold_import,
                        "cache_hit": hit})
    return {"schema_version": 1, "source_commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "python": platform.python_version(), "os": platform.platform(), "samples": samples,
            "median_seconds": {key: statistics.median(row[key] for row in samples)
                               for key in samples[0] if key.endswith("seconds")},
            "metrics": report["metrics"],
            "memory": "Full-suite maximum RSS is measured separately; this timing harness does not measure peak allocation."}


def main() -> None:
    """Write aggregate synthetic evidence for the explicitly requested destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    args.output.write_text(json.dumps(benchmark(args.repeats), indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
