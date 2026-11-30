---
title: 'ASCEND: reproducible DICOM-RT analysis for lattice radiotherapy research'
tags:
  - Python
  - medical physics
  - radiotherapy
  - DICOM-RT
  - dosimetry
  - radiobiology
  - lattice radiotherapy
  - reproducibility
authors:
  - name: Kai Woodger
    orcid: "0009-0004-0626-4899"
    affiliation: 1
  - name: Leyla Moghaddasi
    affiliation: 2
  - name: Maegen Stewart
    affiliation: 2
  - name: Jeremy Booth
    affiliation: 2
affiliations:
  - name: "Institute of Medical Physics, School of Physics, University of Sydney, Sydney, Australia"
    index: 1
  - name: "Northern Sydney Cancer Centre, Royal North Shore Hospital, St Leonards, Australia"
    index: 2
date: "29 November 2026" # Draft preparation date; submission date not supplied.
bibliography: paper.bib
---

# Summary

Lattice radiotherapy (LRT) delivers spatially separated high-dose regions within a tumour. Evaluating these heterogeneous distributions requires the dose data, structure definitions, treatment context, and analysis assumptions to remain linked.

`ASCEND` is a Python/Qt desktop application for treatment-planning-system (TPS)-independent LRT research on Windows, macOS, and Linux. Three ordered modules combine DICOM-RT validation, physical dosimetry, and research radiobiology. Results retain source identities, configuration, model parameters, warnings, and applicability states, allowing investigators to trace each endpoint to its inputs and calculation conditions [@ascend2026].

# Statement of need

LRT metrics depend on how peak and valley regions, structure roles, dose-grid geometry, and fractionation are defined. Biological estimates introduce further model and parameter choices. These dependencies must be retained to reproduce or compare results.

`ASCEND` provides medical physicists and research-software contributors with one workflow for checking these inputs, calculating physical and biological endpoints, and reviewing their interpretation. Its contribution is the integration of LRT-specific definitions, identity checks, and applicability controls across the analysis, with structured evidence available for independent inspection.

# State of the field

PyMedPhys provides general medical-physics analysis tools [@biggs2022pymedphys], `pydicom` supports DICOM manipulation [@pydicom], and `dicompyler-core` provides DICOM-RT and dose–volume histogram (DVH) analysis [@dicompylercore]. SlicerRT offers a broader imaging and radiation-therapy research environment [@pinter2012slicerrt]. Eclipse's scripting API supports data access and automation within a proprietary TPS [@varianesapi].

ASCEND's requirement is a common LRT workflow spanning imported TPS evidence, fixed physical-metric definitions, and gated biological interpretation. This application-level scope motivates a dedicated workstation built on existing Python libraries. Exported DICOM-RT supports operation independently of an installed TPS; general-purpose libraries supply components rather than the complete workflow described here.

Non-local signalling studies provide the biological context [@cahoon2021; @woodger2026sfrt]. ASCEND implements an optional reaction–diffusion model adapted from Woodger's work, but excludes its anatomical vascular-sink extension. These publications do not establish validation of ASCEND itself.

# Software design

Validation resolves a selected DICOM relationship chain, binds TPS DVH evidence, confirms treatment configuration and structure roles, and creates the native-dose archive. Dosimetry calculates six fixed physical metrics, spatial peak-to-valley dose ratio, gradient and saddle evidence, and vertex quality assurance. Radiobiology provides linear-quadratic and modified-linear-quadratic response, tumour and normal-tissue summaries, tumour control probability where configured, and optional non-local signalling.

The Qt, command-line, and optional browser interfaces share an application controller, keeping case management separate from scientific calculation (Figure \autoref{fig:architecture}). Four Layer 1/2 kernels remain protected by SHA-256 integrity tests. Extensions use service modules around these kernels, preserving established numerical behaviour while allowing interface and workflow changes. This choice constrains in-place scientific modification and requires explicit verification of extensions.

Configuration hashes, software identity, parameter provenance, and atomic artifact publication support reproducibility. Calculation and interpretation states are separate, preventing successful execution from implying model applicability. Auxiliary-dose interpolation requires explicit confirmation; differing frames of reference require a separate same-CT coordinate-identity attestation. No image registration is performed, and component doses and fraction histories remain separate biological inputs.

![ASCEND developer architecture. Solid arrows show grouped input and call relationships; the dashed arrow denotes persistence and export. Scientific services are separated from presentation and case management. Asterisks identify hosted checks and release archiving pending for snapshot 3922801.\label{fig:architecture}](docs/figures/ascend-developer-architecture-joss.png)

# Research impact statement

ASCEND's development programme includes comparisons with TPS exports and spatial lattice analysis. Historical records include an Eclipse comparison across nine structures and a synthetic five-vertex DICOM fixture completing physical graph analysis. Outstanding endpoint and volume discrepancies remain documented [@ascendvalidation]. These records demonstrate research use during development, without establishing external adoption or complete TPS agreement.

Public synthetic fixtures, acceptance criteria, and regression reports provide reproducible materials for investigating geometry, treatment-context interpretation, and preservation of scientific outputs. Their value is the ability to inspect and repeat the analysis with explicit input and model provenance.

# Verification

At the cited version 2.4.2 snapshot (`3922801`), the recorded macOS/CPython 3.12.14 suite passed 404 tests and 40 subtests without failures or skips. Statement and branch coverage were 74.3% and 54.2%, respectively; the report retains 4,097 warnings [@ascendcoverage]. Synthetic comparisons preserved selected physical and biological endpoints, geometry, and non-local array hashes [@ascendvalidation].

Configured checks include static analysis, targeted type checking, architecture audits, and kernel-integrity tests. Hosted jobs did not execute for this revision, so these local results do not establish cross-platform verification.

# Installation and use

From the repository root, install `ASCEND` with Python 3.11 or 3.12 in an isolated environment [@ascend2026]:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[test,quality]"
python -m pip check
```

On Windows, use `.venv\Scripts\activate` in Command Prompt. Launch the workstation with `ascend gui`. The isolated-package smoke test installs the built wheel outside the checkout, constructs the GUI, checks analytical BED/EQD2 values, and writes a JSON report:

```bash
python -m build --outdir ../ascend-practice/dist
python tools/validate_built_wheel.py ../ascend-practice/dist ../ascend-practice/smoke.json
```

The distribution directory must contain exactly one wheel. Success requires a zero exit status and a JSON report with `gui_constructed: true`, BED values of 7.5 and 60 Gy, and EQD2 values of 6.25 and 50 Gy. Interactive use requires a desktop environment; headless GUI checks require suitable Qt and graphics libraries. The [smoke-test guide](docs/SMOKE_TEST.md) records the full prerequisites and pass criteria.

Synthetic practice data are generated locally. The small DICOM fixture includes linked CT, RTSTRUCT, RTPLAN, and RTDOSE objects, a synthetic DVH reference, and configuration:

```bash
python benchmarks/generate_eclipse_fixture.py ../ascend-practice/dicom --profile small
ascend discover ../ascend-practice/dicom
```

This fixture supports import practice; prescriptions are unspecified, so downstream calculations may remain blocked. For downstream dosimetry practice, create a saved synthetic case in a Python session at the repository root:

```python
from pathlib import Path
from tests.helpers import synthetic_case

case = synthetic_case(
    Path("../ascend-practice/analysis").resolve(),
    explicit_vertices=True, include_oar=True,
)
```

Use a new destination directory. Open the generated `ascend_case.json` in the GUI, or run `ascend resume ../ascend-practice/analysis/ascend_case.json --layer physical`. This fixture supplies test-only Layer 1 and DVH-verification records; it does not establish external agreement. Additional synthetic checks are available through `validate-anisotropic` and `validate-treatment-context`, each invoked as `python -m ascend.cli <command> --output <directory>`.

For DICOM analysis, select the plan–dose–structure chain, bind TPS DVH evidence containing D2% and D95%, and confirm prescriptions, fractionation, and structure roles. Complete Validation before Dosimetry, then configure Radiobiology where applicable. Review calculation status, interpretation status, and warnings before export, retaining the software commit, configuration hash, source identities, and model parameters with the results.

# Limitations

`ASCEND` is research software, not a treatment-planning system, medical device, or clinical decision-support system. Synthetic agreement establishes computational consistency, not external or clinical validation. Biological outputs are model-dependent estimates and must not be interpreted as patient-outcome predictions. Unresolved Eclipse-DVH endpoints and interpretation limits are documented in the validation record [@ascendvalidation].

# Acknowledgements

ASCEND uses the Python scientific-computing ecosystem and Qt. Dependency and third-party notices are maintained in the repository.

<!-- Author-supplied funding, sponsor involvement and conflict-of-interest
statements remain outstanding; see completion-notes.txt. -->

# AI usage disclosure

OpenAI Codex, identified in the development record as a GPT-6-based agent, assisted with refactoring, test creation, documentation, manuscript drafting, and editing. An immutable model-build identifier was unavailable. Verification included source inspection, automated tests, synthetic comparisons, and reference checks; its scope and limits are recorded in `docs/refactoring/AI_ASSISTANCE_RECORD.md`.

<!-- Before submission, the authors must confirm their review, editing and
validation of AI-assisted outputs and responsibility for core design decisions.
This draft does not assert that this human review has occurred. -->

# References
