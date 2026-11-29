# Scientific integrity report

The refactored implementation was compared with baseline
`da4525821128969188574975e3800a30b4574d92`. The published implementation at
`61e63a7e319c4b147ebaa99a2f0dd8343ab0cbe2` reproduced all selected synthetic
scientific values exactly. This establishes bounded computational equivalence;
it does not extend external benchmarking or clinical validation.

## Protected source and acceptance contracts

All four frozen kernel files remain byte-identical. Their expected and observed
SHA-256 values are recorded in `evidence/protected-hashes.json`. The existing
`tests/test_source_integrity.py` and `validation/acceptance_criteria.json` also
remain byte-identical. Neither the hashes nor acceptance thresholds were changed
to accommodate extraction. `tools/check_architecture.py` checks this additional
record as well as the existing integrity tests.

The architecture retains the same scientific calls, equations, dose/volume
units, native DICOM ordering, fraction history, model and parameter identifiers,
precision, configuration hashing and output schemas. The changes are to
orchestration and dependency ownership. This statement is supported by the diff,
contract tests and regressions below, not a proof over every possible input.

## Exact comparisons

| Evidence | Result | Scope |
|---|---|---|
| Physical/LQ/MLQ synthetic metrics | Exact equality | All 14 metrics in the established cross-platform synthetic report |
| Reference geometry | Exact equality | Dose shape, spacing and GTV/valley voxel counts |
| Non-local outputs | Exact equality | Selected graph, regional, assay, sensitivity-status, geometry and warning payloads |
| Non-local arrays | Exact byte hashes | All 15 archived arrays, with dtype and shape retained |
| Deterministic NPZ contract | Passed | Sorted member order, dtype/shape, repeat bytes and failure cleanup |
| Geometry adapter contract | Passed | Legacy alias precedence and unchanged native frame order |
| Existing integrity, cache, export and applicability tests | Passed | Included in the complete local suite |

Representative unchanged values are physical iPVDR `4.0`, mean physical dose
`5.006478781988986` Gy, sBED D95 `7.5` Gy, sEQD2 D95 `6.25` Gy, MLQ mean survival
`0.11482093801025538`, MLQ EUD `5.000769465414592` Gy and four vertices. Their
interpretation remains subject to the synthetic fixture and model assumptions.
The complete values and field hashes are retained in
`evidence/after-equivalence.json`; no clinical arrays or DICOM files are committed.

The comparator selects scientific content explicitly. Commit IDs, environment
details, paths and run times are not forced to match. It obtains the actual Git
commit from the executing checkout and records a dirty-tree flag. The published
implementation comparison ran with a clean tree. Baseline capture in CI checks
out the pinned baseline and uses the same interpreter/dependencies as the new
code; the captured reference therefore cannot silently use the new sources.

## Additional verification and limits

The anisotropic and treatment-context synthetic formal-validation commands both
returned `PASS`. Existing clinical/external evidence was not reprocessed. The
complete local suite passed 404 tests and 40 subtests with no failures or skips;
the 4,097 existing warnings remain visible.

The new exact comparison covers one established physical/LQ/MLQ synthetic case
and one non-local fixture. It does not exercise every parameter combination,
clinical geometry or failure path. Existing regression tests provide additional
coverage, not exhaustive proof. Cross-platform CI did not execute because of the
GitHub account lock; Linux/Windows and Python 3.11 results for this branch remain
unverified. Existing cross-platform tolerances were retained and not broadened.

## Reproduction

```bash
python tools/check_architecture.py
QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_source_integrity.py tests/test_refactoring_contracts.py
python tools/refactoring_regression.py equivalence.json
python -m ascend.cli validate-anisotropic --output /tmp/ascend-anisotropic
python -m ascend.cli validate-treatment-context --output /tmp/ascend-treatment-context
```

For different dependency/platform environments, first capture the actual baseline
checkout with `ASCEND_SOURCE_ROOT=/path/to/baseline python
tools/refactoring_regression.py /tmp/ascend-baseline --capture-baseline`, then
compare using `--baseline /tmp/ascend-baseline`. A discrepancy remains a failure
to investigate; no fallback tolerance is introduced.
