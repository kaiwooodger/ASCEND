# ASCEND 2.0.0

ASCEND is a Qt 6 workstation for DICOM-RT validation, lattice-radiotherapy dosimetry, and research radiobiology. It separates the workflow into three purpose-led modules:

1. **Module 1 — Validation:** import DICOM, verify the selected object chain, bind TPS DVH evidence, configure treatment meaning, map structures, and create the canonical native-dose archive.
2. **Module 2 — Dosimetry:** calculate the six locked physical metrics, spatial PVDR, dose-gradient evidence, saddle evidence, and individual-vertex QA.
3. **Module 3 — Radiobiology:** calculate research LQ/MLQ response, tumour and normal-tissue summaries, TCP, and the optional non-local model.

Module 3 outputs are computational research models. They are not clinically validated predictions and must not be used as a treatment decision without independent validation and institutional approval.

## Install

ASCEND requires Python 3.10 or newer. Use a dedicated virtual environment.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
```

On Windows, activate with `.venv\\Scripts\\activate`. For development and verification, install `.[test,quality]` instead of `.`.

## Launch

```bash
ascend gui
```

Alternative entry points:

```bash
python run_ascend.py
python -m ascend gui
```

ASCEND uses a consistent Qt 6 Fusion dark theme on macOS, Windows, and Linux.

## Operating sequence

1. Import a DICOM case directory or open an existing ASCEND case.
2. Select one DICOM relationship chain.
3. Import and verify a TPS DVH reference containing D2% and D95% endpoints.
4. Complete treatment configuration and structure-role mapping.
5. Run Module 1 validation and resolve every blocking finding.
6. Run Module 2 physical dose metrics, then spatial PVDR and vertex QA.
7. Configure and run Module 3 only when the research-model assumptions apply.
8. Review calculation, interpretation, warning, and provenance states.
9. Export the structured result and selected report outputs.

The interface preserves this order in its navigation. Disabled or blocked actions indicate an unmet prerequisite; the adjacent status and warning panels state the required correction.

## Verification

```bash
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
python -m pytest -q
```

Linux headless GUI tests require Xvfb and the OpenGL/EGL runtime libraries used by the CI workflow.

## Release identity

Production results must record the ASCEND version, exact 40-character Git commit, configuration hash, and parameter-set identifiers. The immutable 2.0.0 release tag is `v2.0.0-retrospective`. GitHub Actions reruns the complete verification suite, builds the wheel and source archive, verifies the wheel outside the checkout, creates SHA-256 checksums, and publishes the GitHub release.

## Scope and safety

- Modules 1 and 2 carry the validated physical workflow scope recorded in the release evidence.
- Module 3 and biological RTSTRUCT export are computationally verified research functions, not clinically validated outcome models.
- Patient DICOM, identifiers, clinical screenshots, masks, dose arrays, meshes, and patient-level outputs must not be committed to this repository.
- JSON exports are authoritative; reports and CSV files are presentations of stored structured results.

See [the contributor workflow](docs/CONTRIBUTOR_WORKFLOW.md), [repository settings](docs/GITHUB_REPOSITORY_SETTINGS.md), and [validation status](docs/VALIDATION_STATUS.md).
