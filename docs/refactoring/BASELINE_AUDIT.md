# Scientific and architectural baseline

The baseline is `da45258` on the upstream `main` branch, ASCEND 2.4.2, inspected
on 29 November 2026 (Australia/Sydney). Production sources were unchanged during
the baseline run. Additional characterisation tests and audit tooling were
written separately before production extraction.

## Environment and scope

The local interpreter was CPython 3.12.14 on macOS 27.2.1 ARM64. Exact installed
dependency versions are in `evidence/baseline-dependencies.json`; no virtual
environment paths are included. The tracked-source audit covers `ascend`,
`tests`, `tools`, `benchmarks` and Python validation utilities.

There are 221 tracked Python files, 2,690,691 bytes, 51,968 physical lines and
35,696 logical lines across those scopes. Production `ascend` contains 166 files,
2,138,141 bytes, 40,989 physical lines and 28,025 logical lines. Historical size
estimates are therefore not used as current measurements.

`evidence/baseline-architecture.json` contains per-module and per-definition
lengths, nesting, Radon cyclomatic complexity, cognitive complexity,
maintainability index, import edges, strongly connected components, private
imports, exact AST duplicate candidates, annotation presence and documentation
presence. Class spans include their methods. The import graph includes deferred
and type-only imports; its cycles are structural candidates, not proof of an
import-time failure. Exact AST comparison does not identify all semantic
repetition. Dynamic Qt methods and slots cannot be classified as dead code from
static references alone.

## Verification

The complete unmodified suite passed: **395 tests, 40 subtests, no failures or
skips**, with **4,097 warnings**, in **2,202.98 seconds**. Wall time was 2,204.59 s;
maximum resident set size was 1,264,156,672 bytes. macOS separately reported a
2,206,534,608-byte peak physical footprint. These are different OS measures and
must not be interchanged. Existing warnings include Qt deprecations and
scikit-image/NumPy array-shape deprecations; they were not suppressed.

The required dependency, compilation, boundary, Ruff and three-file mypy gates
passed. Both synthetic formal-validation CLI commands passed. All four frozen
source hashes and the existing integrity-test/acceptance files are recorded in
`evidence/protected-hashes.json`. `baseline-scientific.json` records the exact
source commit and physical/LQ/MLQ synthetic endpoints. `baseline-nonlocal.json`
records non-local scalar outputs and per-array byte hashes without committing
array artifacts. Existing cross-platform evidence remains historical until the
new branch's CI completes.

Branch and statement coverage are recorded in `baseline-coverage.json` and the
compact `baseline-verification.json`. The extended Ruff F/I/B/C90 audit found
254 findings. Whole-package mypy with the repository's Python 3.11 target stopped
at installed NumPy 2.5 stub syntax requiring Python 3.12. Repeating the diagnostic
with `--python-version 3.12` reported 1,261 errors in 73 files. Neither diagnostic
was converted into a successful gate. Vulture reported four unused placeholder
arguments at its 80% confidence threshold; those API parameters are retained.

The full suite spent substantial time applying Qt stylesheets to retained test
widgets. This is a measured test-resource issue, not evidence of a scientific
kernel regression. A baseline run was allowed to finish before any correction.

## Reproduction

Install the repository development environment and audit packages, then run:

```bash
python -m pip install 'coverage>=7,<8' 'radon>=6,<7' 'cognitive-complexity>=1,<2' 'vulture>=2,<3'
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
QT_QPA_PLATFORM=offscreen PYVISTA_OFF_SCREEN=true PYTHONHASHSEED=0 python -m coverage run --branch --source=ascend -m pytest -q
python -m coverage json -o baseline-coverage.json
python tools/audit_architecture.py baseline-architecture.json
ruff check ascend tests tools --select F,I,B,C90 --output-format json
vulture ascend --exclude ascend/scientific/legacy --min-confidence 80
python tools/benchmark_refactoring.py baseline-performance.json
ASCEND_GIT_COMMIT=$(git rev-parse HEAD) python -m tests.cross_platform_report baseline-scientific.json
python -m ascend.cli validate-anisotropic --output /tmp/ascend-anisotropic
python -m ascend.cli validate-treatment-context --output /tmp/ascend-treatment-context
```

Use a checkout of the baseline commit for before/after reproduction. Audit tools
introduced in this branch can be invoked against that checkout; do not substitute
new production sources or falsify provenance to align result metadata.
