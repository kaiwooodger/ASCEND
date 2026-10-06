# ASCEND 2.3.0

Release identifier: `ASCEND-2.3.0-MEMORY-BOUNDED-AUXILIARY-RADIOBIOLOGY-20261007`

Release date: 2026-10-07 Australia/Sydney

## Objective

ASCEND 2.3.0 corrects the managed auxiliary cERT handoff into Module 3 and
reduces avoidable full-volume allocations in the fraction-history, LQ/MLQ, mask,
cache, and TCP execution paths.

## Corrected auxiliary-component contract

Module 3 now accepts the immutable
`validated/components/cERT/<run-id>/component_dose_result.json` artifact through
the same validated source-selection workflow as the primary LRT component. It
validates the managed artifact schema, eligibility, hashes, geometry, dose
representation, and fraction evidence. The primary Layer 1 result remains the
sole source of ROI identities and masks. An auxiliary dose-only source therefore
does not create a second set of anatomical ROI-history instances.

## Memory and runtime changes

- Only masks required by configured roles, tissue assignments, and OAR analyses
  are decoded from the Layer 1 archive.
- Fraction-event statistics and hashes, the course-history hash, and the maximum
  fraction-dose field are calculated once per reconstructed history.
- The maximum-fraction field is not allocated unless map materialisation or an
  enabled high-dose warning requires it.
- P/Q hashes are calculated in bounded chunks and deterministic NPZ cache output
  is streamed from temporary NPY members.
- MLQ tumour effect is released after conversion to survival instead of being
  retained beside the survival volume.
- TCP calculates endpoints from tumour-selected vectors. Its six whole-grid
  diagnostic fields are created only when full-map materialisation is enabled;
  sensitivity sweeps never create them.

These changes preserve the existing dose, fraction-event, LQ, MLQ, and Poisson
TCP equations. They alter storage and execution strategy, not model semantics.

## Verification scope

Regression coverage includes the complete managed cERT intake-to-Module-3 path,
fraction-specific P/Q values, selective mask decoding, cached volume evidence,
TCP scalar/full-map endpoint equivalence, and existing Module 3 numerical tests.

Module 3 remains computationally verified research software. Its survival and
TCP outputs are not clinically validated predictions.
