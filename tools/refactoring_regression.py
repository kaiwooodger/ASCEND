"""Compare synthetic scientific values exactly while retaining truthful source identity.

The comparator selects scientific fields explicitly. Commit IDs, paths and run
identifiers are reported separately and are never rewritten to make values agree.
Generated DICOM and arrays remain in disposable synthetic fixture directories.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(os.environ.get("ASCEND_SOURCE_ROOT", Path(__file__).resolve().parents[1])).resolve()
sys.path.insert(0, str(ROOT))


def nonlocal_evidence() -> dict:
    """Return scalar evidence and C-order array digests from the established synthetic case."""
    import numpy as np
    from ascend.layer3.nonlocal_effect.service import Layer32Service
    from tests.test_layer32_nonlocal import prepared_case

    with tempfile.TemporaryDirectory(prefix="ascend-refactor-equivalence-") as folder:
        case = prepared_case(Path(folder))
        result = Layer32Service().run(case).result
        keys = (
            "graph_summary", "edge_metrics", "edge_profiles", "gtv_biological_context",
            "peri_gtv_spill_shells", "oar_biological_spill", "modelled_regional_exposure_and_consequence",
            "alpha_beta_sensitivity", "assay_observables", "geometry", "warnings",
        )
        fields = {key: result[key] for key in keys}
        fields["array_hashes"] = {}
        with np.load(result["artifacts"]["fields_path"], allow_pickle=False) as archive:
            for key in archive.files:
                array = archive[key]
                fields["array_hashes"][key] = {
                    "shape": list(array.shape), "dtype": str(array.dtype),
                    "sha256": hashlib.sha256(array.tobytes(order="C")).hexdigest(),
                }
        # JSON round-trip gives tuple-containing geometry the same representation
        # as the recorded baseline, without changing any numeric value.
        return json.loads(json.dumps(fields))


def main() -> int:
    """Write evidence and fail if any selected scientific value or array byte differs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", type=Path, default=ROOT / "docs/refactoring/evidence")
    parser.add_argument("--capture-baseline", action="store_true", help="Record this checkout as a same-environment reference")
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    os.environ["ASCEND_GIT_COMMIT"] = commit
    from tests.cross_platform_report import generate_report

    scientific = generate_report()
    nonlocal_result = nonlocal_evidence()
    if args.capture_baseline:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "baseline-scientific.json").write_text(json.dumps(scientific, indent=2) + "\n")
        (args.output / "baseline-nonlocal.json").write_text(json.dumps(nonlocal_result, indent=2) + "\n")
        print(f"Recorded synthetic baseline from {commit}")
        return 0
    baseline = json.loads((args.baseline / "baseline-scientific.json").read_text())
    baseline_nonlocal = json.loads((args.baseline / "baseline-nonlocal.json").read_text())
    comparisons = {
        "physical_lq_mlq_metrics_exact": scientific["metrics"] == baseline["metrics"],
        "reference_geometry_exact": scientific["reference_geometry"] == baseline["reference_geometry"],
        "nonlocal_fields_and_arrays_exact": nonlocal_result == baseline_nonlocal,
    }
    report = {"source_commit": commit, "baseline_commit": baseline["ascend_commit"],
              "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)),
              "comparisons": comparisons, "status": "PASS" if all(comparisons.values()) else "FAIL",
              "scientific": scientific, "nonlocal": nonlocal_result}
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "comparisons": comparisons}, indent=2))
    return 0 if all(comparisons.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
