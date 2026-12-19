# ASCEND

ASCEND is a Python and Qt workstation for DICOM-RT validation, lattice radiotherapy dosimetry, and research radiobiology. It links the selected imaging and treatment evidence to calculated outputs, model parameters, warnings, and applicability states.

!!! info "Download the documentation"
    - [Medical physicist guide (PDF)](pdf/docs/getting-started/MEDICAL_PHYSICIST_GUIDE.pdf)
    - [Eclipse DVH import instructions (PDF)](pdf/docs/workflows/ECLIPSE_DVH_IMPORT.pdf)
    - [All documentation PDFs](PDF_DOWNLOADS.md), including validation and historical records

## Start here

- [PHPROLRT01 phantom demo](getting-started/EXAMPLE_CASES.md#phprolrt01-phantom-demo) gives a downloadable, non-patient case and a first-use walkthrough.
- [Using ASCEND as a medical physicist](getting-started/MEDICAL_PHYSICIST_GUIDE.md) covers the desktop workflow and synthetic practice data.
- [Independent reviewer guide](getting-started/REVIEWER_GUIDE.md) gives the shortest route to a working installation and synthetic checks.
- [Smoke test](getting-started/SMOKE_TEST.md) records the prerequisites and passing results for an installed wheel or source distribution.
- [DICOM ingestion](workflows/DICOM_INGESTION_V2.md) and [Eclipse DVH import](workflows/ECLIPSE_DVH_IMPORT.md) describe the input workflow.
- [Scientific methods](science/LAYER31_LQ_BED_EQD2.md) explains selected physical and biological calculations.
- [Validation status](science/VALIDATION_STATUS.md) records the evidence boundary and outstanding external comparisons.
- [Scientific kernel reference](science/SCIENTIFIC_KERNELS.md) maps equations to implementations and tests.
- [Contributor workflow](development/CONTRIBUTOR_WORKFLOW.md) describes development, review and verification.
- [Release and engineering history](releases/HISTORICAL_RECORDS.md) distinguishes historical findings from current guidance.

## Building the documentation

Install `requirements-docs.txt`, run `python tools/build_documentation_pdfs.py` and then
`zensical build --strict`. Commit the Markdown and catalogue changes. CI regenerates
the PDF files for the site and bundles them with releases.

ASCEND is research software. It is not a treatment-planning system, medical device, or clinical decision-support system. Synthetic agreement does not establish clinical validity, and model outputs must not be read as patient-outcome predictions.

The source code, issue tracker, and [Manuscript draft](https://github.com/kaiwooodger/ASCEND/blob/main/paper.md) are in the [ASCEND repository](https://github.com/kaiwooodger/ASCEND). The current package version is 2.4.4.
