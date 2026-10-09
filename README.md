# ASCEND 2.4.2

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

## Physical RTDOSE summation

The installed `ascend-sum-rtdose` utility creates a derived DICOM `MULTI_PLAN` RTDOSE from two complete-plan physical RTDOSE objects that already share one patient, Frame of Reference, and voxel geometry. It performs no registration, resampling, or dose warping.

```bash
ascend-sum-rtdose LRT_RTDose.dcm cERT_RTDose.dcm composite_RTDose.dcm
```

The output is suitable for physical composite-dose QA. It is not a substitute for the component inputs to Module 3. For LRT+cERT survival modelling, retain the validated primary LRT result and add cERT through the managed auxiliary-component intake below. ASCEND then preserves the two source doses and their separate fraction counts.

## Managed auxiliary cERT dose

ASCEND 2.4.2 does not require a second full ASCEND case when cERT is needed
only as a dose source for an already validated LRT case.

1. Open the validated primary LRT case.
2. Confirm that the selected primary LRT treatment component has its actual
   fraction count.
3. On Module 1 Validation, select **Add auxiliary treatment component**.
4. Select the cERT RTDOSE. ASCEND selects its referenced RTPLAN when exactly
   one matching plan is in the same folder; otherwise select that RTPLAN manually.
5. If the validated grids differ, explicitly confirm cERT-to-LRT physical-dose
   interpolation. Differing Frame of Reference UIDs require a separate explicit
   same-CT coordinate-identity attestation. If full-grid coverage fails, a
   separately confirmed ROI-scoped fallback requires every selected Module 3
   ROI inside the cERT grid. Uncovered exterior voxels are unavailable, not
   valid zero dose; full-volume biological maps and Module 3.2 are disabled.
   No image registration is performed.
6. Review the managed component record and resampling QA before configuring Module 3 tissue and
   tumour-model parameters.

The intake requires one internally consistent cERT RTDOSE/RTPLAN identity and
either the exact primary validated physical grid or an explicitly confirmed,
bounded resampling onto it. A differing Frame of Reference UID requires a second
same-CT attestation and remains provisional. It accepts a DICOM `PLAN` total or
`FRACTION` dose and records which representation was supplied. It never registers
or deforms dose. The immutable result is stored below
`validated/components/cERT/` in the primary case. Primary Layer 1 masks remain
the sole anatomical masks used by Module 3.

If the auxiliary RTDOSE and RTPLAN match each other but their PatientID differs
from the primary case, ASCEND permits an explicit same-patient attestation. The
GUI requires confirmation and permanently records the mismatch, attestation,
warning status, and both identifiers. RTDOSE–RTPLAN PatientID disagreement
and plan linkage remain blocked. A Frame-of-Reference mismatch remains blocked
for resampling unless the separate same-CT identity exception is confirmed.
Grid mismatch requires explicit confirmation and numerical QA.

Resampled cERT is a derived dose array in the managed component artifact, not
a newly generated DICOM RTDOSE. Module 3 retains separate LRT and cERT fraction
counts; the result is provisional research output. Verify the interpolated
physical dose and composite DVH independently against the TPS before biological
interpretation. See [auxiliary dose resampling](docs/AUXILIARY_DOSE_RESAMPLING.md).

Module 3 can optionally compare cERT alone with cERT + LRT on the same validated
GTV and separate fraction histories. The result reports modelled tumour-cell
survival differences and, when available, physical T_L V95 against the cERT
prescription. It is a counterfactual research calculation, not observed clinical
benefit or TCP.

Auxiliary intake accepts standard DICOM RT Plan Storage and the Varian private
RT Plan Storage class `1.2.246.352.70.1.70`. Private-class acceptance requires
matching RTDOSE class-and-instance references, Varian manufacturer provenance,
photon beams, both `MLCX1` and `MLCX2`, no ion-beam sequence, and fraction-group
evidence. Acceptance is recorded as a provisional warning.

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

Production results must record the ASCEND version, exact 40-character Git commit, configuration hash, and parameter-set identifiers. Version 2.4.2 is a branch update, not a GitHub Release or immutable tag; record the exact commit. The previous 2.3.3 release tag is `v2.3.3-retrospective`.

## Scope and safety

- Modules 1 and 2 carry the validated physical workflow scope recorded in the release evidence.
- Module 3 and biological RTSTRUCT export are computationally verified research functions, not clinically validated outcome models.
- Patient DICOM, identifiers, clinical screenshots, masks, dose arrays, meshes, and patient-level outputs must not be committed to this repository.
- JSON exports are authoritative; reports and CSV files are presentations of stored structured results.

See [the contributor workflow](docs/CONTRIBUTOR_WORKFLOW.md), [repository settings](docs/GITHUB_REPOSITORY_SETTINGS.md), and [validation status](docs/VALIDATION_STATUS.md).
