# ASCEND documentation

This index separates current ASCEND 2.4.2 guidance from historical release and engineering records.

The [site configuration](../mkdocs.yml) builds a searchable GitHub Pages view
of selected current guides with Zensical. From the repository root, install
`requirements-docs.txt` and run `zensical build --strict` to check the site.
GitHub Actions publishes it after a successful build on `main`.

The [PDF download catalog](PDF_DOWNLOADS.md) links to current and validation PDFs.
Historical PDFs have separate [engineering](records/engineering.md) and
[release](records/releases.md) indexes. After editing
documentation, run `python tools/build_documentation_pdfs.py` from the repository
root and commit the updated PDFs and indexes. The documentation workflow checks
that the committed PDFs match their sources.

## Start here

- [PHPROLRT01 phantom demo](EXAMPLE_CASES.md#phprolrt01-phantom-demo)
- [Using ASCEND as a medical physicist](MEDICAL_PHYSICIST_GUIDE.md)
- [Project overview and setup](../README.md)
- [Independent reviewer guide](JOSS_REVIEWER_GUIDE.md)
- [Installed-package smoke test requirements](SMOKE_TEST.md)
- [JOSS manuscript draft](../paper.md) and [bibliography](../paper.bib)
- [ASCEND 2.4.2 release record](RELEASE_2.4.2.md)
- [Current validation status](VALIDATION_STATUS.md)
- [Code and package map](CODE_DOCUMENTATION.md)
- [Contributor workflow](CONTRIBUTOR_WORKFLOW.md)
- [Support and issue routing](../SUPPORT.md)
- [Public repository settings](GITHUB_REPOSITORY_SETTINGS.md)

## Data and validation workflows

- [DICOM ingestion](DICOM_INGESTION_V2.md)
- [Eclipse DVH import](ECLIPSE_DVH_IMPORT.md)
- [Eclipse DVH validation](ECLIPSE_DVH_VALIDATION.md)
- [Eclipse volume diagnostics](ECLIPSE_VOLUME_DIAGNOSTICS.md)
- [Auxiliary cERT source QA](AUXILIARY_CERT_SOURCE_QA.md)
- [Auxiliary dose resampling](AUXILIARY_DOSE_RESAMPLING.md)
- [Biological RTSTRUCT export](BIOLOGICAL_RTSTRUCT_WORKFLOW.md)

## Scientific modules

- [Module 2.1 supporting outputs](LAYER21_SUPPORTING_OUTPUTS.md)
- [Module 3.1 fraction-event model](LAYER31_FRACTION_EVENT_ENGINEERING_REPORT.md)
- [Module 3.1 LQ, BED, and EQD2](LAYER31_LQ_BED_EQD2.md)
- [Module 3.1 spatial viewer](LAYER31_SPATIAL_BIOLOGY_VIEWER.md)
- [Module 3.2 non-local effect](LAYER32_NONLOCAL_EFFECT.md)
- [OAR zero-distance handling](OAR_VERTEX_ZERO_DISTANCE_AUDIT.md)

## Architecture and performance

- [Current architectural refactoring status](refactoring/FINAL_REFACTORING_REPORT.md)
- [Dependency graph and boundaries](refactoring/ARCHITECTURAL_DEPENDENCY_ANALYSIS.md)
- [Architectural decisions](refactoring/ARCHITECTURE_DECISIONS.md)
- [Scientific integrity and equivalence](refactoring/SCIENTIFIC_INTEGRITY_REPORT.md)
- [Documentation completeness](refactoring/DOCUMENTATION_AUDIT.md)
- [Statement and branch coverage](refactoring/TEST_COVERAGE_REPORT.md)
- [Measured performance comparison](refactoring/PERFORMANCE_COMPARISON.md)
- [Regression commands and execution status](refactoring/REGRESSION_VERIFICATION.md)
- [AI assistance and human review record](refactoring/AI_ASSISTANCE_RECORD.md)
- [Refactoring baseline](refactoring/BASELINE_AUDIT.md)
- [Bounded refactoring plan](refactoring/REFACTORING_PLAN.md)

The following records describe earlier engineering states. The current reports
above identify their reference commit and do not overwrite historical evidence.

- [Architecture baseline](ARCHITECTURE_BASELINE.md)
- [Architecture refactor record](ASCEND_ARCHITECTURAL_REFACTOR_REPORT.md)
- [Performance baseline](PERFORMANCE_BASELINE.md)
- [Regression report](REGRESSION_REPORT.md)
- [Module 3 memory and performance audit](MODULE3_MEMORY_PERFORMANCE_AUDIT_2.3.0.md)

## Historical records

Files named `RELEASE_<version>.md`, dated audit reports, figure sources, and version-specific engineering reports are retained for provenance. They describe the named historical release and do not override the current 2.4.2 documentation or validation status.

Use the [historical-records guide](HISTORICAL_RECORDS.md) to distinguish those
documents from current instructions. The existence of a release record does not
establish that its corresponding Git tag has been published.
