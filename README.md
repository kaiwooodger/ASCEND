# ASCEND 2.4.4

[![ASCEND CI](https://github.com/kaiwooodger/ASCEND/actions/workflows/tests.yml/badge.svg)](https://github.com/kaiwooodger/ASCEND/actions/workflows/tests.yml)
[![Documentation](https://github.com/kaiwooodger/ASCEND/actions/workflows/documentation.yml/badge.svg)](https://kaiwooodger.github.io/ASCEND/)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

ASCEND (Automated Spatial Characterisation and Evaluation of Non-Uniform Dose)
is an open-source desktop workstation for lattice radiotherapy research.
Medical physicists can check a DICOM-RT export, measure how dose varies between
high-dose vertices and explore biological models. ASCEND records the plan,
structures, dose grid and model settings behind each result so another
researcher can reproduce the calculation.

![ASCEND workstation showing target coverage and peak and valley doses for a synthetic plan](docs/figures/synthetic-walkthrough/03-physical-metrics.png)

*Physical dose metrics for the four-vertex synthetic example in ASCEND 2.4.2.*

## Key capabilities

- **Validation** links the planning CT, contours, treatment plan and dose by their
  DICOM identifiers. Compare dose-volume histogram (DVH) endpoints with a
  treatment-planning system export and resolve discrepancies before analysis.
- **Dosimetry** measures target coverage, peak and valley doses, and individual
  vertex spacing. Inspect the spatial peak-to-valley dose ratio along connections
  between neighbouring vertices.
- **Radiobiology** uses each treatment component’s fraction history to calculate
  biologically effective dose and equivalent dose in 2 Gy fractions. Review
  model assumptions, warnings and applicability alongside the results.

## Quick installation

Download the installer or wheel and `SHA256SUMS.txt` from the
[2.4.4 release](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.4-retrospective).
[Verify the checksum](docs/getting-started/INSTALLATION.md) before installation.

**Windows x64** — Run Setup, then open **ASCEND** from the Start menu.
The installer includes Python and is unsigned. Windows SmartScreen may flag it.

**Python on Windows, macOS or Linux** — In a Python 3.11 or 3.12 virtual
environment, run these commands from the download directory on a graphical desktop.

```bash
python -m pip install ./ascend_lrt-2.4.4-py3-none-any.whl
ascend gui
```

## Phantom demonstration

1. In a fresh session, select **Import DICOM → Download phantom demo**.
   Choose a writable folder with about 300 MB free. ASCEND verifies the
   PHPROLRT01 download and fills in the DICOM and Eclipse paths.
2. Select **Import case**. Expect 164 CT images, one structure set, one plan
   and one dose grid linked in a single chain.
3. Check the plan label `Lattice_LLU2` and the nine structures in the Eclipse
   DVH export against the [phantom walkthrough](docs/getting-started/EXAMPLE_CASES.md#phprolrt01-phantom-demo).

The phantom checks import. Its plan is unapproved and its structure set lacks
a gross tumour volume. For a complete analysis, [run the synthetic case](docs/getting-started/EXAMPLE_CASES.md#run-a-synthetic-case).
Expect a mean peak dose of 20 Gy and a mean valley dose of 5 Gy, giving a
structure-based ratio of 4. The median ratio between neighbouring vertices is
2 because the local midpoint dose is 10 Gy.

## Documentation

- [Medical physicist guide](docs/getting-started/MEDICAL_PHYSICIST_GUIDE.md) covers workstation operation and input checks.
- [Mathematical methods](docs/science/SCIENTIFIC_KERNELS.md) connects equations to implementations and tests.
- [Independent reviewer guide](docs/getting-started/REVIEWER_GUIDE.md) covers reproducibility and source review.
- [Documentation site](https://kaiwooodger.github.io/ASCEND/) includes downloadable guides. The [2.4.4 changelog](CHANGELOG.md#244) records release changes.

## Scientific limitations

ASCEND is research software. It is not a treatment-planning system, medical
device or clinical decision-support system. Synthetic agreement does not
establish clinical validity. Model outputs must not be interpreted as patient
outcome predictions. Review the [validation evidence and outstanding comparisons](docs/science/VALIDATION_STATUS.md)
before interpreting results.

## Citation, contribution and licence

Use [CITATION.cff](CITATION.cff) when citing ASCEND. Record the version, exact
Git commit, configuration and input hashes, selected DICOM chain, parameter
identifiers, warnings and applicability states with each research result.

Follow the [contribution guide](CONTRIBUTING.md) and [data-handling policy](SECURITY.md).
Keep patient data and derived files out of the repository and public issues.
ASCEND is distributed under the [MIT Licence](LICENSE).
