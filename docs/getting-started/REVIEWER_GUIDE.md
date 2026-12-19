# ASCEND 2.4.4 reviewer guide

This guide provides a reproducible route through ASCEND for an independent
software reviewer. It identifies what can be verified from the public repository
and what remains external.

The [manuscript draft](https://github.com/kaiwooodger/ASCEND/blob/main/paper.md), [bibliography](https://github.com/kaiwooodger/ASCEND/blob/main/paper.bib), and
[architecture figure](../figures/ascend-developer-architecture.png) are
included in this repository.

## Review identity

- Software and documentation version: `2.4.4`
- Python: 3.11 and 3.12
- Licence: [MIT](https://github.com/kaiwooodger/ASCEND/blob/main/LICENSE)
- Repository: <https://github.com/kaiwooodger/ASCEND>
- Immutable 2.4.4 tag: [v2.4.4-retrospective](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective)

Use the tagged commit `e526ee2f3479d26925e84c9ba7ebf45c7b6b4804` for release
review. Later changes on `main` do not alter this frozen release. Historical
`*-retrospective` tags identify earlier frozen states.

## What ASCEND is intended to establish

ASCEND connects a selected DICOM-RT relationship chain, imported TPS DVH
evidence, treatment configuration and structure identity to physical
lattice-radiotherapy metrics and gated research-radiobiology outputs. Its primary
research-software contribution is the explicit preservation of identity,
applicability, configuration and provenance across those stages.

The software does not replace a treatment-planning system, perform image
registration or establish clinical outcome validity. The distinction between
computational verification, external benchmarking and clinical validation is
maintained in [VALIDATION_STATUS.md](../science/VALIDATION_STATUS.md).

## Installation and first execution

From a clean checkout:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test,quality]'
python -m pip check
ascend --help
```

On Windows, use `.venv\Scripts\activate`. Launch the workstation with
`./run_ascend.py` on macOS or Linux, or `python run_ascend.py` on Windows. The
[medical physicist guide](MEDICAL_PHYSICIST_GUIDE.md) describes the desktop
workflow. Qt workstation construction requires a desktop environment; Linux headless
execution requires the OpenGL/EGL and Xvfb packages installed by the CI workflow.

The [installed-package smoke test](SMOKE_TEST.md) specifies the wheel and
source-distribution prerequisites, commands, expected JSON values and failure
conditions. Run it before interpreting a successful source-checkout test as
evidence that the distributed package installs correctly.

## Run Modules 1 to 3

The [synthetic case walkthrough](EXAMPLE_CASES.md#run-a-synthetic-case) generates the inputs,
runs all three modules and shows where to inspect the results in the workstation.

Layer 1 requires a DVH reference. The calculations use DICOM-RT independently
of the TPS vendor. For a TPS other than Eclipse, transfer the required endpoints
and DICOM identifiers to the canonical CSV described in the
[DVH import guide](../workflows/ECLIPSE_DVH_IMPORT.md).

## Objective synthetic checks

Run the two formal command-line workflows:

```bash
python -m ascend.cli validate-anisotropic --output /tmp/ascend-anisotropic
python -m ascend.cli validate-treatment-context --output /tmp/ascend-treatment-context
```

Then run the repository and complete-suite checks:

```bash
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/core/provenance.py ascend/core/hashing.py ascend/core/dvh_contracts.py
python tools/check_architecture.py
QT_QPA_PLATFORM=offscreen PYVISTA_OFF_SCREEN=true PYTHONHASHSEED=0 python -m pytest -q
```

The architectural-refactoring comparison recorded 404 passing tests and 40
passing subtests on macOS/Python 3.12, with exact equality for the selected
physical/LQ/MLQ metrics, native geometry and non-local array hashes. Read the
[scientific integrity report](../refactoring/SCIENTIFIC_INTEGRITY_REPORT.md) and
[regression record](../refactoring/REGRESSION_VERIFICATION.md) before interpreting
that result. It is bounded synthetic evidence, not clinical validation.

## Source and architecture review

The four protected scientific sources are in `ascend/scientific/legacy`. Their
SHA-256 contracts are enforced without editing those files. Service adapters own
input validation, applicability, provenance, persistence and presentation. The
current dependency direction and remaining coupling are documented in the
[dependency analysis](../refactoring/ARCHITECTURAL_DEPENDENCY_ANALYSIS.md) and
[architecture decisions](../refactoring/ARCHITECTURE_DECISIONS.md).

Reviewers should also inspect:

- [code and package responsibilities](../reference/CODE_DOCUMENTATION.md);
- [DICOM ingestion](../workflows/DICOM_INGESTION_V2.md);
- [Layer 3.1 methods and restrictions](../science/LAYER31_LQ_BED_EQD2.md);
- [Layer 3.2 model status](../science/LAYER32_NONLOCAL_EFFECT.md);
- [validation protocol](https://github.com/kaiwooodger/ASCEND/blob/main/validation/validation_protocol.md);
- [contribution policy](https://github.com/kaiwooodger/ASCEND/blob/main/CONTRIBUTING.md); and
- [AI assistance record](../refactoring/AI_ASSISTANCE_RECORD.md).

## Data boundary

The public repository contains code, synthetic fixtures, schemas, criteria and
non-identifiable summaries. Clinical DICOM and patient-derived artifacts remain
in the approved clinical environment. Reviewers must not request or attach
patient material to a public issue. The repository boundary check rejects common
medical-image, array, mesh, credential and machine-path artifacts.
