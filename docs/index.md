# ASCEND

ASCEND is a Python and Qt workstation for DICOM-RT validation, lattice radiotherapy dosimetry, and research radiobiology. It links the selected imaging and treatment evidence to calculated outputs, model parameters, warnings, and applicability states.

The documentation is organised for researchers and independent reviewers:

- [Installation and use](JOSS_REVIEWER_GUIDE.md) gives the shortest route to a working installation and synthetic checks.
- [Smoke test](SMOKE_TEST.md) records the prerequisites and passing results for an installed wheel or source distribution.
- [DICOM ingestion](DICOM_INGESTION_V2.md) and [Eclipse DVH import](ECLIPSE_DVH_IMPORT.md) describe the input workflow.
- [Scientific methods](LAYER31_LQ_BED_EQD2.md) explains selected physical and biological calculations.
- [Validation status](VALIDATION_STATUS.md) records the evidence boundary and outstanding external comparisons.
- [Documentation map](https://github.com/kaiwooodger/ASCEND/blob/main/docs/README.md) lists further current guidance and historical records.

ASCEND is research software. It is not a treatment-planning system, medical device, or clinical decision-support system. Synthetic agreement does not establish clinical validity, and model outputs must not be read as patient-outcome predictions.

The source code, issue tracker, and [JOSS manuscript draft](https://github.com/kaiwooodger/ASCEND/blob/main/paper.md) are in the [ASCEND repository](https://github.com/kaiwooodger/ASCEND). The current package version is 2.4.2. The [readiness assessment](refactoring/JOSS_READINESS_ASSESSMENT.md) distinguishes completed evidence from publication work.
