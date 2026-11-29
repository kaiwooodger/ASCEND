# Test and coverage report

The complete suite passed before and after production changes. Both measurements
used CPython 3.12.14 on macOS ARM64, coverage.py 7.17.5, branch measurement and
`--source=ascend`. Frozen kernels are included in test coverage but excluded from
documentation/type-edit objectives.

| Measurement | Baseline | Refactored |
|---|---:|---:|
| Passed tests | 395 | 404 |
| Passed subtests | 40 | 40 |
| Failed / skipped tests | 0 / 0 | 0 / 0 |
| Reported warnings | 4,097 | 4,097 |
| Executed statements | 17,609 | 17,780 |
| Measured statements | 23,754 | 23,925 |
| Statement coverage | 74.1307% | 74.3156% |
| Unexecuted statements | 6,145 | 6,145 |
| Executed / measured branches | 3,581 / 6,610 | 3,581 / 6,610 |
| Branch coverage | 54.1755% | 54.1755% |

Statement coverage increased by approximately 0.185 percentage points as
executed extracted wrappers/stages were added. The absolute number of uncovered
statements and branches did not decrease. This is not evidence of improved
scientific branch coverage. The combined coverage percentage printed by
coverage.py includes both statements and branches; it must not be substituted
for either separate percentage above.

## Added regression scope

Four characterisation tests precede the relevant extractions: deterministic
array archive contracts, cleanup after archive failure, geometry alias/frame
ordering, and Qt ownership/tab/applicability behaviour. A subprocess headless
test rejects imports of graphical runtimes while exercising the controller/CLI.
Four architecture tests exercise forbidden dependencies, cycle detection,
documentation regression and protected-source enforcement.

Existing GUI, controller, treatment-context, auxiliary dose, fraction-event,
biology, provenance, cache, export and source-integrity tests remain in the full
run. Scientific-stage targeted verification passed 116 tests; the GUI set passed
51 tests after refresh extraction. These targeted runs supplement rather than
replace the complete suite.

`tests/conftest.py` now releases test-owned top-level Qt widgets after waiting for
the worker pool. It preserves the shared application until session shutdown.
This removes accumulated test windows and the resulting stylesheet cost. The
assertion on worker completion prevents cleanup from silently masking unfinished
work. No test assertions, warning filters or scientific tolerances were removed.

## Evidence and limits

Per-file statement/branch totals are retained in `evidence/baseline-coverage.json`
and `evidence/after-coverage.json`; full line/arc reports are reproducible with the
commands below. Evidence is summarised to avoid committing large redundant
execution arrays. Test coverage describes executed code, not correctness or the
adequacy of scientific sampling. Negative-path coverage and unexercised scientific
branches remain review priorities.

Linux, Windows and Python 3.11 coverage for this branch are pending. GitHub jobs
failed before starting because the account is locked for billing; no runner
coverage artifact exists for this revision. Local macOS results do not replace
the existing cross-platform gate.

```bash
QT_QPA_PLATFORM=offscreen PYVISTA_OFF_SCREEN=true PYTHONHASHSEED=0 \
  python -m coverage run --branch --source=ascend -m pytest -q
python -m coverage json -o coverage.json
python -m coverage report
```
