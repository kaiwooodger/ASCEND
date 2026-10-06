# ASCEND 2.2.0

Release identifier: `ASCEND-2.2.0-MANAGED-AUXILIARY-COMPONENT-20261006`

Release date: 2026-10-06 Australia/Sydney

## Objective

ASCEND 2.2.0 replaces the second full-case cERT workaround with a validated,
dose-only auxiliary-component intake owned by the primary LRT case.

## Workflow

After primary LRT Module 1 validation, select **Add auxiliary treatment
component**, then select the cERT RTDOSE and its referenced RTPLAN. ASCEND
validates patient identity, plan linkage, Frame of Reference, physical dose,
native grid compatibility, planned fractions, and PLAN-total versus FRACTION
representation before atomically publishing:

`validated/components/cERT/<run-id>/component_dose_result.json`

The primary Layer 1 result remains the sole source of anatomical masks. Module
3 receives the primary LRT dose, managed cERT dose, and separate confirmed
fraction histories. No registration, resampling, deformation, or dose warping
is performed.

## Corrections

- Failed fraction-history gates are presented from top-level blocked results.
- Controller errors remain visible when no fraction history exists.
- Therapeutic-ratio and TCP rows are explicitly optional when not configured.
- cERT-only and auxiliary-component treatment semantics are explicit.
- Case storage uses a stable user-controlled name and the workstation lists
  saved cases directly.

## Scientific scope

The auxiliary intake changes workflow and source provenance. It does not
change the locked Layer 1 or Module 2 physical calculations, or the established
Module 3 LQ/MLQ equations. Auxiliary sources are accepted only on the exact
primary validated dose grid. Module 3 remains a computationally verified
research model and is not a clinically validated outcome predictor.
