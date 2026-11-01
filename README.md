# ASCEND 2.4.2

ASCEND is a cross-platform Qt 6 workstation for DICOM-RT validation, lattice-radiotherapy dosimetry, and research radiobiology.

> [!WARNING]
> ASCEND is research software. It is not approved for diagnosis, treatment planning, treatment delivery, clinical decision-making, or patient management. Module 3 outputs are computational research models, not clinically validated predictions.

## Workflow

ASCEND presents the analysis in three ordered modules:

1. **Validation:** import DICOM, verify the selected object chain, bind TPS DVH evidence, configure treatment meaning, map structures, and create the canonical native-dose archive.
2. **Dosimetry:** calculate the six locked physical metrics, spatial PVDR, dose-gradient evidence, saddle evidence, and individual-vertex QA.
3. **Radiobiology:** calculate research LQ/MLQ response, tumour and normal-tissue summaries, TCP, and the optional non-local model.

Disabled actions indicate an unmet prerequisite. The adjacent status and warning panels identify the required correction.

## Requirements

- Python 3.10 or newer
- Windows, macOS, or Linux
- A desktop environment for the Qt workstation
- OpenGL/EGL runtime libraries when running Linux GUI tests headlessly

## Install and launch

Create an isolated environment and install ASCEND from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
ascend gui
```

On Windows, activate the environment with `.venv\Scripts\activate`.

Equivalent launch commands are:

```bash
python -m ascend gui
python run_ascend.py
```

## Basic operating sequence

1. Import a DICOM case directory or open an existing ASCEND case.
2. Select one DICOM relationship chain.
3. Import and verify a TPS DVH reference containing D2% and D95% endpoints.
4. Complete treatment configuration and structure-role mapping.
5. Run Module 1 and resolve every blocking finding.
6. Run Module 2 physical metrics, spatial PVDR, and vertex QA.
7. Configure Module 3 only when its research-model assumptions apply.
8. Review calculation, interpretation, warning, and provenance states.
9. Export the structured result and required report outputs.

Patient DICOM, case directories, logs, screenshots, masks, arrays, meshes, and patient-level exports must remain outside this repository.

## Repository map

| Path | Purpose |
| --- | --- |
| `ascend/` | Installable application, scientific services, GUI, CLI, reporting, and validation code |
| `tests/` | Unit, integration, GUI, release-contract, and portability tests |
| `validation/` | Frozen criteria, schemas, synthetic references, validation protocol, and evidence |
| `configs/` | Versioned schemas and non-clinical example configurations |
| `docs/` | Architecture, workflows, validation status, release records, and technical notes |
| `benchmarks/` | Synthetic benchmark generators and runners |
| `tools/` | Repository audit, package validation, comparison, and documentation utilities |
| `.github/` | Issue forms, pull-request policy, dependency updates, and CI/release workflows |
| `BASELINE_MANIFEST.json` | Frozen historical scientific-source baseline; `release_version` is the baseline version, not the current package version |

Start with the [documentation index](docs/README.md). The current release record is [ASCEND 2.4.2](docs/RELEASE_2.4.2.md), and the present evidence boundary is recorded in [validation status](docs/VALIDATION_STATUS.md).

## Managed auxiliary cERT dose

ASCEND 2.4.2 can attach cERT RTDOSE and RTPLAN evidence to an already validated primary LRT case. Exact-grid intake remains preferred. Grid mismatch requires explicit bounded interpolation confirmation; Frame of Reference mismatch requires a separate same-CT coordinate-identity attestation. ASCEND performs no image registration or deformation.

The immutable component result preserves source identity, fraction history, geometry, resampling QA, coverage, and warnings. Module 3 retains separate LRT and cERT fraction counts. See [auxiliary dose resampling](docs/AUXILIARY_DOSE_RESAMPLING.md) and [auxiliary source QA](docs/AUXILIARY_CERT_SOURCE_QA.md).

The `ascend-sum-rtdose` command creates a derived physical `MULTI_PLAN` RTDOSE only when both complete-plan inputs already share patient, Frame of Reference, and voxel geometry:

```bash
ascend-sum-rtdose LRT_RTDose.dcm cERT_RTDose.dcm composite_RTDose.dcm
```

It performs no registration, resampling, or dose warping and does not replace the separate component inputs required for fraction-resolved radiobiology.

## Development and verification

Install development dependencies:

```bash
python -m pip install -e '.[test,quality]'
```

Run the local checks used by CI:

```bash
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
python -m pytest -q
```

Contribution rules and branch policy are in [CONTRIBUTING.md](CONTRIBUTING.md). Security and data-exposure reports follow [SECURITY.md](SECURITY.md).

## Release identity and citation

The source and package version are `2.4.2`. Every production research result must record:

- the ASCEND version;
- the exact 40-character Git commit;
- the configuration hash; and
- all parameter-set identifiers.

The release workflow accepts the signed tag `v2.4.2-retrospective` only when it matches the package version and the full verification suite succeeds. Until that tag is published, cite the exact commit from the release branch. Citation metadata is in [CITATION.cff](CITATION.cff).

## Licence

The source is publicly inspectable but remains proprietary. Public visibility does not grant permission to copy, modify, redistribute, deploy, or use ASCEND outside the terms in [LICENSE](LICENSE).
