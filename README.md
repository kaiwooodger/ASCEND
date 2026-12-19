# ASCEND 2.4.4

## Start here

- [Medical physicists](docs/getting-started/MEDICAL_PHYSICIST_GUIDE.md) can follow the workstation walkthrough.
- [Reviewers](docs/getting-started/REVIEWER_GUIDE.md) can reproduce the synthetic checks.
- [Developers](docs/development/CONTRIBUTOR_WORKFLOW.md) can check the contribution and verification requirements.

[Documentation site and PDF downloads](https://kaiwooodger.github.io/ASCEND/)

ASCEND stands for Automated Spatial Characterisation and Evaluation of Non-Uniform Dose.

ASCEND is an open-source, cross-platform Qt 6 workstation for DICOM-RT
validation, lattice-radiotherapy dosimetry and research radiobiology. It provides
one traceable path from selected DICOM objects and imported treatment-planning
evidence to physical metrics, spatial graph evidence and explicitly gated
biological-model outputs.

ASCEND is research software. It is not a treatment-planning system, medical
device or clinical decision-support system. Computational verification does not
establish clinical validity, and model outputs must not be interpreted as patient
outcome predictions.

## Statement of need

Lattice radiotherapy research combines DICOM object relationships, structure
identity, dose-grid geometry, treatment context, spatial dose heterogeneity and
model-dependent biological interpretation. A result cannot be reproduced from a
reported scalar alone: the selected plan/dose/structure chain, configuration,
scientific implementation, parameter set and applicability state must also be
known.

ASCEND is intended for medical physicists and research software contributors who
need these dependencies recorded and checked within one auditable workflow. It
does not replace the treatment-planning system. It imports planning-system
evidence, preserves authoritative DICOM identities, calculates the documented
research outputs and records why a calculation was completed, warned, blocked or
outside its validated scope.

## Current release identity

- Package version: `2.4.4`
- Supported Python versions: 3.11 and 3.12
- Supported operating systems: Windows, macOS and Linux
- Licence: [MIT](LICENSE)
- Release record: [ASCEND 2.4.4 changelog](CHANGELOG.md#243)
- Validation boundary: [current validation status](docs/science/VALIDATION_STATUS.md)
- Manuscript draft: [paper.md](paper.md) and [bibliography](paper.bib)

The [v2.4.4-retrospective release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective)
provides the Windows x64 installer, source archive and installable wheel. Research outputs should
record the exact 40-character Git commit alongside the `2.4.4` package version.

## Capabilities and boundaries

ASCEND presents three ordered modules:

1. **Validation** imports DICOM, resolves a selected relationship chain, binds
   treatment-planning-system DVH evidence, records treatment meaning, maps
   structures and creates the canonical native-dose archive.
2. **Dosimetry** calculates the six locked physical metrics, spatial PVDR,
   dose-gradient and saddle evidence, and individual-vertex QA.
3. **Radiobiology** calculates research LQ/MLQ response, tumour and normal-tissue
   summaries, TCP where configured, and the optional non-local model.

Disabled actions indicate an unmet prerequisite. Calculation status,
interpretation status, warnings and provenance are separate outputs. The
scientific and clinical limits of each module are documented in
[VALIDATION_STATUS.md](docs/science/VALIDATION_STATUS.md).

ASCEND 2.4.4 can attach cERT RTDOSE and RTPLAN evidence to an already validated
primary LRT case. Exact-grid intake remains preferred. A grid mismatch requires
explicit bounded interpolation consent; a Frame of Reference mismatch requires a
separate same-CT coordinate-identity attestation. ASCEND performs no image
registration, deformable mapping or implicit dose warping. Component dose and
fraction histories remain separate for fraction-resolved radiobiology.

## Installation

### Windows x64 installer

Download the `ASCEND-2.4.4-Windows-x64-Setup.exe` asset from the
[tagged release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective)
and verify it against `SHA256SUMS.txt`. Run Setup and open **ASCEND** from the
Start menu. Setup installs for the current user and includes Python. The
installer is unsigned, so Windows SmartScreen may display a warning.

In **Import DICOM**, select **Download phantom demo** and choose where to save
the public PHPROLRT01 case. ASCEND verifies the download before making it
available for import. See the [medical physicist workstation checklist](docs/getting-started/MEDICAL_PHYSICIST_GUIDE.md#install-ascend-on-a-windows-workstation)
for transfer, checksum verification, and the expected phantom results.

### Python wheel


Download the wheel from the [tagged release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective)
and verify it against the release's `SHA256SUMS.txt`. With Python 3.11 or 3.12,
install the downloaded wheel in a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install /path/to/ascend_lrt-2.4.4-py3-none-any.whl
ascend gui
```

On Windows, activate with `.venv\Scripts\activate` in Command Prompt.
For development, run `python -m pip install .` from the repository root in the
activated environment, then run `ascend gui`. The [medical physicist guide](docs/getting-started/MEDICAL_PHYSICIST_GUIDE.md)
covers the desktop workflow.
The [PHPROLRT01 phantom demo](docs/getting-started/EXAMPLE_CASES.md#phprolrt01-phantom-demo) provides a downloadable
non-patient DICOM-RT case for a guided first run.

The desktop workstation requires a graphical environment. Linux CI and other
headless GUI checks also require the applicable OpenGL/EGL runtime libraries.
Controller and command-line imports are tested without importing Qt, PyVista,
VTK or Tk; this does not constitute a reduced-dependency installation profile.

## Quick verification with synthetic data

The formal command-line checks generate only synthetic, non-clinical evidence:

```bash
python -m ascend.cli validate-anisotropic --output /tmp/ascend-anisotropic
python -m ascend.cli validate-treatment-context --output /tmp/ascend-treatment-context
```

Each command writes a structured report and returns a non-zero exit status when
its acceptance contract fails. The complete automated suite is run with:

```bash
python -m pip install -e '.[test,quality]'
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
python -m pytest -q
```

The [reviewer guide](docs/getting-started/REVIEWER_GUIDE.md) identifies the shortest path
through installation, synthetic verification, architecture, scientific integrity
and known limitations. Local results and hosted CI results are reported
separately.
The [installed-package smoke test](docs/getting-started/SMOKE_TEST.md) states its environment
requirements and the exact conditions for a passing wheel or source build.

## Basic operating sequence

1. Import a DICOM case directory or open an existing ASCEND case.
2. Select one UID-resolved DICOM relationship chain.
3. Import and verify a TPS DVH reference containing D2% and D95% endpoints.
4. Complete treatment configuration and structure-role mapping.
5. Run Module 1 and resolve every blocking finding.
6. Run Module 2 physical metrics, spatial PVDR and vertex QA.
7. Configure Module 3 only when its research-model assumptions apply.
8. Review calculation, interpretation, warning and provenance states.
9. Export the structured result and required report outputs.

Patient DICOM, case directories, logs, screenshots, masks, arrays, meshes and
patient-level exports must remain outside this repository. The
[security and data-handling policy](SECURITY.md) defines the public/private
reporting boundary.

## Documentation map

| Path | Purpose |
| --- | --- |
| [Documentation index](docs/index.md) | Current 2.4.4 user, scientific, architecture and validation documents |
| [Documentation site source](mkdocs.yml) | Curated GitHub Pages navigation and searchable documentation |
| [Reviewer guide](docs/getting-started/REVIEWER_GUIDE.md) | Installation, verification and evidence pathway for independent review |
| [Changelog](CHANGELOG.md#243) | Version identity and release scope |
| [Validation status](docs/science/VALIDATION_STATUS.md) | Computational, external and clinical evidence boundaries |
| [Code documentation](docs/reference/CODE_DOCUMENTATION.md) | Package responsibilities and measured API-documentation status |
| [Contributor workflow](docs/development/CONTRIBUTOR_WORKFLOW.md) | Branch policy, tests, review and data boundary |
| [Refactoring reports](docs/refactoring/FINAL_REFACTORING_REPORT.md) | Quantitative architecture, equivalence and remaining-debt evidence |
| [Historical records](docs/releases/HISTORICAL_RECORDS.md) | Release-specific and dated engineering documents retained for provenance |

The repository directories are `ascend/` for the installable application,
`tests/` for automated verification, `validation/` for frozen criteria and
synthetic evidence, `configs/` for versioned schemas, `benchmarks/` for synthetic
performance work, and `tools/` for repository and package verification.

## Citation and reproducibility

Citation metadata is in [CITATION.cff](CITATION.cff). Every production research
result must record:

- ASCEND version and exact Git commit;
- configuration hash;
- selected DICOM chain and relevant input hashes; and
- parameter-set identifiers and applicability/warning states.

The release workflow accepts `v2.4.4-retrospective` only when the tag matches the
package version and the required verification succeeds.

## Contributing and support

Contribution requirements are in [CONTRIBUTING.md](CONTRIBUTING.md). Public,
non-clinical usage questions and reproducible defects follow
[SUPPORT.md](SUPPORT.md). Security vulnerabilities or possible data exposure must
use [private vulnerability reporting](SECURITY.md).

## Licence

ASCEND is released under the [MIT Licence](LICENSE). The licence permits use,
copying, modification and redistribution subject to preservation of the copyright
and permission notice. Scientific applicability restrictions and clinical-use
limitations describe the evidence boundary; they do not alter the MIT terms.
