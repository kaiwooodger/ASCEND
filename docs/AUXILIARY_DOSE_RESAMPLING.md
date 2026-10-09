# Auxiliary cERT physical-dose resampling (ASCEND 2.4.2)

## Scope

This path maps a separately validated cERT physical RTDOSE onto the primary LRT RTDOSE lattice inside the LRT case. It creates a derived numerical dose archive, not a DICOM RTDOSE. It does not perform image registration or deformation. The output is provisional research data, not clinically validated dose accumulation.

## Intake and acceptance gates

Select **Add auxiliary treatment component** in the validated primary LRT case, then choose the cERT RTDOSE and the exact RTPLAN it references. The normal auxiliary intake checks RTDOSE–RTPLAN identity and linkage, patient identity or explicit primary-versus-auxiliary attestation, physical Gy dose, finite non-negative voxels, distinct LRT/cERT dose and plan identifiers, course fraction count, and `PLAN`-total versus `FRACTION` representation. It does not reuse the primary LRT dose merely because the plan names differ.

An exact grid remains the preferred path. If the grid differs, the workstation presents the differing fields and requires explicit confirmation. Differing `FrameOfReferenceUID` values remain blocked by default. Only managed cERT intake permits a second, separate same-CT coordinate-identity attestation; this assumes an identity transform, not registration. The original UIDs and attestation are retained in the component artifact. Source and target geometry are validated independently. By default, ASCEND blocks a target point more than half a source voxel outside any source axis or a target volume with over 2% of voxels outside the source grid. These software limits are not clinical acceptance criteria.

If full-grid coverage fails, an additional explicit ROI-scoped option is available. It requires every currently selected, rasterised and TPS-DVH-verified Module 3 mask voxel inside the cERT source grid. The union includes configured target/region roles, tissue-parameter ROIs and OARs. The original full-grid rejection remains the default, and any uncovered selected ROI remains blocked.

## Method and stored QA

For each primary-grid voxel, the algorithm constructs its DICOM patient-coordinate position from `ImagePositionPatient`, `ImageOrientationPatient`, `PixelSpacing`, and `GridFrameOffsetVector`; projects that position into the source cERT grid; and performs trilinear interpolation. Descending source-frame order is preserved. A target coordinate marginally outside the source grid, within the acceptance limits, uses nearest-boundary support. The implementation processes one target frame at a time and stages output in a disk-backed array before immutable archive publication.

The managed `component_dose_result.json` records the original and primary geometry identities and hashes, original and derived dose voxel hashes, algorithm version, interpolation and edge rules, source/target shapes and spacing, outside-voxel count/fraction, maximum extrapolation by axis, touched source faces and their maximum dose, and output dose extrema. For a differing-UID exception it also stores both UIDs and the attestation. `stored_dose_is_resampled` distinguishes the derived archive from the source DICOM UID. The Module 3 treatment history carries that QA and marks the spatial gate `WARN`; it does not silently call the geometries identical. The primary Layer 1 ROI masks and identities remain authoritative. LRT and cERT retain separate source doses and confirmed fraction counts before nonlinear biological calculation.

ROI-scoped artifacts also store a hash-verified dose-availability mask and the exact selected ROI identities and mask hashes. Exterior voxels contain a zero storage placeholder but are explicitly *unavailable*, not zero physical dose. Module 3 rechecks the original ROI selection and Layer 1 mask hashes before calculation; a change blocks the component. Full-volume biological maps, map exports and Module 3.2 are blocked for this mode. Only endpoints sampled within the verified ROI scope are interpretable as provisional research outputs.

## Required independent QA

Inspect the resampling warning and numerical QA for each case. Verify the physical cERT dose and summed LRT+cERT dose on the primary geometry against a TPS calculation or independently validated comparator, including CTV coverage, peripheral-dose and OAR DVHs, high-gradient regions, and boundaries where extrapolation occurred. A shared Frame of Reference does not prove that the anatomy or patient setup is equivalent. If meaningful anatomy has moved or the grid coverage gate fails, perform a separately validated registration/accumulation workflow outside this feature. Do not infer clinical validity from a passing software gate.
