# Combined treatment dose evaluation

## Conventional radiotherapy dose verification

Keep conventional radiotherapy (cERT) and lattice radiotherapy (LRT) fraction histories separate. Prefer matching dose grids. For differing grids, review [resampling limits and independent checks](AUXILIARY_DOSE_RESAMPLING.md) before accepting interpolation. ASCEND performs no registration.

This workflow applies to ASCEND 2.4.4. It describes research QA and component
provenance; it does not establish clinical dose accumulation.

Use the validated primary LRT case and its current Layer 1 result. In Module 1,
remove a previously registered cERT component when replacing it. The immutable
old artifact remains on disk for audit. Add the cERT `RTDOSE` and the `RTPLAN`
referenced by that dose; do not select the LRT files. The managed cERT intake
replaces the old cERT treatment component and Layer 3.1 source automatically.

For a cERT plan prescribed 45 Gy in 20 fractions, the imported `PLAN` RTDOSE is
the 45 Gy cumulative course dose. The registered component is `CERT`, with
`prescription_gy = rx_low_gy = 45`, `fraction_count = 20`, and derived
`dose_per_fraction_gy = 2.25`. Layer 3.1 uses repeated identical fractions:
each event has dose field `D_cERT / 20` and multiplicity 20. A 20 Gy single
fraction LRT source remains a separate event. The P/Q basis is therefore
`P = D_LRT + D_cERT` and `Q = D_LRT² + D_cERT² / 20`.

The cERT and LRT RTDOSE UIDs, RTPLAN UIDs, and decoded physical dose voxel
SHA-256 values must differ. These identities and the component fraction counts
are recorded in the fraction-history gate. Saving an older configuration row
cannot redirect a registered managed cERT component to the primary LRT dose.

Only managed cERT intake may accept a different Frame of Reference UID. This
exception requires the validated numerical dose grids to match exactly in
origin, orientation, frame offsets, spacing, and shape. It produces a warning
and provisional results, and records the assumption. It performs no image
registration, dose resampling, or coordinate transform. The cERT RTDOSE must
still reference its selected RTPLAN by SOP class and instance UID.

If the numerical grids differ, export compatible dose grids from the TPS or
perform a separately validated registration and resampling workflow before
voxelwise biological analysis. A UID override does not fix a grid mismatch.
