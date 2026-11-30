# ASCEND 2.4.2 reviewer guide

This guide provides a reproducible route through ASCEND for an independent
software reviewer. It identifies what can be verified from the public repository,
what remains external, and which JOSS-readiness requirements are not yet met.

The [manuscript draft](https://github.com/kaiwooodger/ASCEND/blob/main/paper.md), [bibliography](https://github.com/kaiwooodger/ASCEND/blob/main/paper.bib), and
[architecture figure](figures/ascend-developer-architecture-joss.png) are
included in this repository. The draft retains author and disclosure items
requiring verification before submission.

## Review identity

- Software and documentation version: `2.4.2`
- Python: 3.11 and 3.12
- Licence: [MIT](https://github.com/kaiwooodger/ASCEND/blob/main/LICENSE)
- Repository: <https://github.com/kaiwooodger/ASCEND>
- Immutable 2.4.2 tag: not yet published

Use the exact commit under review. The version string alone is insufficient while
`v2.4.2-retrospective` remains unpublished. Historical `*-retrospective` tags
identify earlier frozen states and must not be used as substitutes for 2.4.2.

## What ASCEND is intended to establish

ASCEND connects a selected DICOM-RT relationship chain, imported TPS DVH
evidence, treatment configuration and structure identity to physical
lattice-radiotherapy metrics and gated research-radiobiology outputs. Its primary
research-software contribution is the explicit preservation of identity,
applicability, configuration and provenance across those stages.

The software does not replace a treatment-planning system, perform image
registration or establish clinical outcome validity. The distinction between
computational verification, external benchmarking and clinical validation is
maintained in [VALIDATION_STATUS.md](VALIDATION_STATUS.md).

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

On Windows, use `.venv\Scripts\activate`. Launch the workstation with `ascend
gui`. Qt workstation construction requires a desktop environment; Linux headless
execution requires the OpenGL/EGL and Xvfb packages installed by the CI workflow.

The [installed-package smoke test](SMOKE_TEST.md) specifies the wheel and
source-distribution prerequisites, commands, expected JSON values and failure
conditions. Run it before interpreting a successful source-checkout test as
evidence that the distributed package installs correctly.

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
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
python tools/check_architecture.py
QT_QPA_PLATFORM=offscreen PYVISTA_OFF_SCREEN=true PYTHONHASHSEED=0 python -m pytest -q
```

The architectural-refactoring comparison recorded 404 passing tests and 40
passing subtests on macOS/Python 3.12, with exact equality for the selected
physical/LQ/MLQ metrics, native geometry and non-local array hashes. Read the
[scientific integrity report](refactoring/SCIENTIFIC_INTEGRITY_REPORT.md) and
[regression record](refactoring/REGRESSION_VERIFICATION.md) before interpreting
that result. It is bounded synthetic evidence, not clinical validation.

## Source and architecture review

The four protected scientific sources are in `ascend/scientific/legacy`. Their
SHA-256 contracts are enforced without editing those files. Service adapters own
input validation, applicability, provenance, persistence and presentation. The
current dependency direction and remaining coupling are documented in the
[dependency analysis](refactoring/ARCHITECTURAL_DEPENDENCY_ANALYSIS.md) and
[architecture decisions](refactoring/ARCHITECTURE_DECISIONS.md).

Reviewers should also inspect:

- [code and package responsibilities](CODE_DOCUMENTATION.md);
- [DICOM ingestion](DICOM_INGESTION_V2.md);
- [Layer 3.1 methods and restrictions](LAYER31_LQ_BED_EQD2.md);
- [Layer 3.2 model status](LAYER32_NONLOCAL_EFFECT.md);
- [validation protocol](https://github.com/kaiwooodger/ASCEND/blob/main/validation/validation_protocol.md);
- [contribution policy](https://github.com/kaiwooodger/ASCEND/blob/main/CONTRIBUTING.md); and
- [AI assistance record](refactoring/AI_ASSISTANCE_RECORD.md).

## Data boundary

The public repository contains code, synthetic fixtures, schemas, criteria and
non-identifiable summaries. Clinical DICOM and patient-derived artifacts remain
in the approved clinical environment. Reviewers must not request or attach
patient material to a public issue. The repository boundary check rejects common
medical-image, array, mesh, credential and machine-path artifacts.

## JOSS readiness status

The repository is available for technical review but is not represented as ready
for JOSS submission. As at 29 November 2026:

- the MIT licence is present and consistently declared;
- package installation, local tests and synthetic equivalence have recorded
  evidence;
- GitHub-hosted jobs remain unable to start because the account is locked for a
  billing issue;
- the repository has approximately three months of public history, below the
  current JOSS six-month pre-review requirement;
- the 2.4.2 tag and immutable archive/DOI are absent;
- no author-approved `paper.md` is present;
- research-impact and state-of-the-field statements require author-supplied
  evidence; and
- API documentation remains incomplete, as quantified in the
  [documentation audit](refactoring/DOCUMENTATION_AUDIT.md).

These findings are submission blockers, not software-test failures. The current
[JOSS readiness assessment](refactoring/JOSS_READINESS_ASSESSMENT.md) separates
completed evidence from author, infrastructure and publication work.
