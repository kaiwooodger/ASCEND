# Regression verification

This record distinguishes local execution from GitHub runner execution. The
baseline is `da45258`; the implementation measured here is published as
`61e63a7`. Later report-only commits do not imply that a new platform run occurred.

## Local results

| Gate | Result and scope |
|---|---|
| Dependency consistency | `pip check` passed in the local Python 3.12 environment |
| Compilation | `compileall` passed for `ascend`, `tests`, `tools` |
| Repository boundary | Passed; no clinical files, generated arrays or credentials committed |
| Existing Ruff gate | Passed |
| Existing three-file mypy gate | Passed with repository configuration |
| Eight new application/shared typed boundaries | Passed with local `--python-version 3.12`; CI retains its Python 3.11 environment |
| New-interface Ruff F/I/B | Passed |
| Architecture and protected-source checks | Passed |
| JSON schemas, citation and GitHub workflow/issue schemas | Passed |
| Source security scan | Bandit medium/high-severity gate passed |
| Dependency security audit | Strict requirements audit passed; no known vulnerabilities reported at execution |
| Complete test suite | 404 passed, 40 subtests passed, zero failures/skips, 4,097 warnings |
| Exact synthetic equivalence | All three comparisons passed on the clean published implementation |
| Anisotropic formal CLI | Passed |
| Treatment-context formal CLI | Passed |
| Source and wheel build | Passed |
| Clean wheel install outside checkout | Passed; installed GUI construction and BED/EQD2 smoke |
| Clean source-distribution install outside checkout | Passed; isolated build, installed GUI and BED/EQD2 smoke |

The first clean-install attempts failed with network download timeouts. Retrying
with `PIP_DEFAULT_TIMEOUT=120` succeeded for both artifacts. No dependency was
removed or validation weakened. Those installed environments selected available
dependency versions independently of the existing test environment; their smoke
checks do not substitute for a complete dependency-matrix run.

The machine-readable `evidence/after-verification.json` includes the test timings,
memory and checks. Package evidence records the distribution digest and installed
module origin without publishing ephemeral host-specific paths.

## GitHub execution blocker

[PR #24](https://github.com/kaiwooodger/ASCEND/pull/24) targeted
`release/architectural-publication-readiness` and was still draft during this
verification. It was subsequently merged, followed by release-integration PR
#25 into `main`; that later merge does not create missing runner evidence. The
branch-policy, CI and formal-validation jobs failed before executing any steps.
GitHub's check annotation states:

> The job was not started because your account is locked due to a billing issue.

The annotation is recorded in `evidence/ci-execution-blocker.json` and is visible
on the [branch-policy run](https://github.com/kaiwooodger/ASCEND/actions/runs/46219152287).
The [CI run](https://github.com/kaiwooodger/ASCEND/actions/runs/46219152344) and
[formal-validation run](https://github.com/kaiwooodger/ASCEND/actions/runs/46219152321)
therefore provide no executed test evidence. Dependent jobs were skipped or
reported failure without steps. No logs existed for the unstarted job.

This is an account restriction, not a failing test assertion. It cannot be
resolved by modifying the application or relaxing gates. Cross-platform
equivalence, Linux/Windows packaging and minimum-Python verification remain
unexecuted until GitHub permits jobs to start. The later merge does not convert
these unstarted jobs into successful evidence.

## Reproduction

```bash
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
python tools/check_architecture.py
QT_QPA_PLATFORM=offscreen PYVISTA_OFF_SCREEN=true PYTHONHASHSEED=0 python -m pytest -q
python tools/refactoring_regression.py equivalence.json
python -m ascend.cli validate-anisotropic --output /tmp/ascend-anisotropic
python -m ascend.cli validate-treatment-context --output /tmp/ascend-treatment-context
python -m build
QT_QPA_PLATFORM=offscreen python tools/validate_built_wheel.py dist /tmp/ascend-wheel.json
QT_QPA_PLATFORM=offscreen python tools/validate_built_wheel.py dist /tmp/ascend-sdist.json --sdist
```

The CI workflow contains the extended typing/import/schema/security commands and
the established platform matrix. The baseline's whole-package typing diagnostic
and extended Ruff findings are not successful gates: they remain recorded debt.
No local platform result is relabelled as a passing GitHub result.
