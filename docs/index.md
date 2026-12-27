# ASCEND

ASCEND helps medical physicists and researchers evaluate lattice radiotherapy plans.
The workstation connects each result to the selected DICOM-RT files, dose grid,
structure contours and model parameters.

## Start here

- **Medical physicists** — [Install ASCEND and open the phantom](getting-started/INSTALLATION.md). Check the plan, structures and dose against a public Eclipse export.
- **Researchers** — [Explore the methods and validation evidence](science/SCIENTIFIC_KERNELS.md). Trace equations to code and tests, then check where each model applies.
- **Developers and reviewers** — [Reproduce the example and inspect the implementation](getting-started/REVIEWER_GUIDE.md). Compare synthetic results with expected values across all three modules.

![ASCEND showing physical dose metrics for a synthetic lattice plan](figures/synthetic-walkthrough/03-physical-metrics.png)

*Physical dose metrics for the synthetic example in ASCEND 2.4.2.*

ASCEND is for research only. It cannot approve treatment plans or predict patient
outcomes. Computational agreement does not establish clinical validity.
