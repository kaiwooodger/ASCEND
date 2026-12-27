# Biological dose visualisation and RTSTRUCT export

First [inspect the biological dose distribution](LAYER31_SPATIAL_BIOLOGY_VIEWER.md) and check the selected endpoint, units and invalid regions. Use the export workflow below for threshold contours.

Applies to ASCEND 2.4.4.

## Purpose and scope

ASCEND 2.4.4 converts current, hash-verified Module 3 voxel fields into a new
derived RTSTRUCT for research visualisation in a DICOM-RT consumer. The output
contains threshold contours, not the complete scalar field. NPZ/VTI remains the
authoritative continuous biological result.

The exporter does not modify, append to, or overwrite the source clinical
RTSTRUCT. Every exported structure set is marked `UNAPPROVED` and carries the
description `RESEARCH MODELLED BIOLOGICAL CONTOURS - NOT CLINICALLY VALIDATED`.

## User workflow

1. Import one complete CT, RTSTRUCT, RTPLAN, and RTDOSE chain.
2. Complete Layer 1 validation.
3. Run Layer 3.1 and, when required, Layer 3.2.
4. Open **10. Biological RTSTRUCT** in the workstation.
5. Select a current biological field.
6. Enter one or more absolute thresholds separated by commas.
7. Confirm the threshold direction:
   - surviving fraction normally uses `less than or equal to`;
   - biological effect, effect-equivalent field, and non-local consequence normally use `greater than or equal to`.
8. Select the GTV-only or complete stored-field contour domain.
9. Select **Export validated biological RTSTRUCT** and choose the parent output directory.
10. Review the generated DICOM file, manifest, and validation record before importing the structure set into another system.

Each run creates a timestamped directory containing:

```text
ASCEND_BIO_RTSTRUCT.dcm
ASCEND_BIO_RTSTRUCT_manifest.json
ASCEND_BIO_RTSTRUCT_validation.json
```

The DICOM identity is field-specific so several ASCEND exports remain
distinguishable in Eclipse. For a Layer 3.1 effect export at thresholds 1, 2,
and 3 over the GTV, the structure set is identified as:

```text
StructureSetLabel:       AS_EFF_GE_1T3_G
StructureSetName:        ASCEND L3.1 MLQ effect >= 1,2,3 [GTV]
SeriesDescription:       ASCEND L3.1 MLQ effect >= 1,2,3 [GTV]
StructureSetDescription: RESEARCH MODELLED - NOT CLINICALLY VALIDATED; field=...; thresholds=...; units=...; domain=...
```

Each contained ROI retains its individual threshold name, such as
`AS_EFF_GE_1`, `AS_EFF_GE_2`, and `AS_EFF_GE_3`. In the compact
`StructureSetLabel`, `T` denotes the threshold range and the final `G` or `F`
denotes the GTV or complete-field domain. When the full range cannot fit the
16-character DICOM field, the label records the number of levels while the
complete thresholds remain visible in `StructureSetName` and the manifest.

## Available fields

| ASCEND field | Default rule | Interpretation boundary |
|---|---:|---|
| Layer 3.1 tumour MLQ surviving fraction | `SF <= threshold` | Modelled direct survival; not TCP |
| Layer 3.1 accumulated MLQ effect | `-ln(SF) >= threshold` | Provisional model effect |
| Layer 3.2 final surviving fraction | `SF_final <= threshold` | Local plus configured non-local model |
| Layer 3.2 final effect-equivalent field | `B_eq >= threshold` | Gy-equivalent model output; not absorbed dose |
| Layer 3.2 additional survival reduction | `100[1-exp(-sH)] >= threshold` | Not toxicity or measured cell kill |
| Layer 3.2 scaled non-local effect | `sH >= threshold` | Modelled log-survival decrement |
| Layer 3.2 cumulative non-local exposure | `H >= threshold` | Not measured concentration or biomarker |

Tumour EUD is intentionally excluded because it is a plan-level scalar and has
no valid spatial contour representation.

## Geometry and DICOM workflow

```text
hash-verified ASCEND biological field on RTDOSE geometry
        -> DICOM-LPS patient-space transform
        -> trilinear sample at every original CT pixel centre
        -> nearest-neighbour sample of the selected domain mask
        -> absolute binary threshold
        -> unsmoothed marching-squares contours on each CT plane
        -> CLOSED_PLANAR contour coordinates in DICOM patient LPS millimetres
        -> exact Contour Image reference to that CT SOP Instance UID
        -> new RTSTRUCT SOP and Series Instance UIDs
```

This CT-plane method is required because RTDOSE and CT origins, orientation,
spacing, dimensions, and slice positions can differ. Existing 3D display meshes
and STL exports are never used as RTSTRUCT inputs.

## Fail-closed validation

Export stops when any of the following checks fails:

- current Layer 3 result and field artifact are unavailable;
- field artifact hash differs from stored provenance;
- source CT, RTSTRUCT, or RTDOSE hash differs from Layer 1 provenance;
- selected CT files have invalid, duplicate, non-uniform, or inconsistent geometry;
- CT, RTDOSE, source RTSTRUCT, study, or frame-of-reference identity conflicts;
- a threshold produces no contours;
- reconstructed contours fail Dice, symmetric-difference, or centroid tolerances;
- written DICOM cannot be read back or no longer passes ASCEND contour-reference validation;
- the requested destination already contains files.

The validation JSON records source and reconstructed voxel counts, volume,
Dice coefficient, centroid distance, and mean and maximum surface distance for
every generated ROI. ASCEND writes and verifies all three files in a sibling
staging directory, then publishes the complete output directory with one
same-filesystem atomic rename. Failed exports do not publish a partial package.

## Import boundary

The generated file implements the DICOM RT Structure Set contract and is
computationally tested with ASCEND's synthetic classic-CT chains, including
oblique geometry. Import behaviour must still be checked against the exact
institutional TPS version before research deployment. ASCEND 2.4.4 does not
claim clinical validation, treatment-planning approval, or biological-model
calibration.
