# ASCEND 1.9.0 biological RTSTRUCT validation

> Historical 1.9.0 evidence retained for provenance. ASCEND 2.4.2 preserves the
> workflow, but this report does not constitute a new 2.4.2 execution result.

Validation date: 2026-09-28

## Result

`PASS` for the implemented computational and DICOM round-trip scope.

The dedicated end-to-end harness used the repository's 1 mm isotropic
synthetic CT/RTSTRUCT/RTPLAN/RTDOSE chain and executed:

```text
DICOM import
  -> Layer 1
  -> Layer 2.2
  -> Layer 3.1 summary result
  -> deferred voxel-field materialisation
  -> CT-plane biological thresholding
  -> derived RTSTRUCT
  -> DICOM readback and ASCEND contour-reference validation
  -> contour-to-mask round trip
```

Recorded layer states were:

| Stage | Result |
|---|---|
| Layer 1 | `completed_with_warnings` |
| Layer 2.2 | `completed` |
| Layer 3.1 | `completed_with_warnings` |
| Field state before export | `not_materialised` |
| Field state after export | `materialised_on_request` |

The warnings are the expected research-model status of the synthetic workflow,
not RTSTRUCT-export failures.

## Geometric result

The harness exported one Layer 3.1 `-ln(SF)` ROI at an absolute threshold of
5.5746541023254395 over the GTV. The source contained 48 CT slices.

| Measurement | Result |
|---|---:|
| Exported modality | RTSTRUCT |
| Approval status | UNAPPROVED |
| Contour count | 24 |
| Source threshold voxels | 4160 |
| Reconstructed voxels | 4160 |
| Source volume | 4.16 cc |
| Reconstructed volume | 4.16 cc |
| Dice | 1.0 |
| Symmetric difference | 0 voxels |
| Centroid distance | 0.0 mm |
| Mean surface distance | 0.0 mm |
| Maximum surface distance | 0.0 mm |

Every contour referenced exactly one CT SOP Instance UID. The generated
RTSTRUCT used a new SOP Instance UID, remained in the source frame of reference,
and left the source RTSTRUCT byte-identical.

The known-ROI identity gate then exported the Layer 1 GTV rasterised from the
synthetic source RTSTRUCT by selecting `SF <= 1.0` inside the GTV. The export
and reconstructed contour mask both contained 4,224 voxels, with Dice 1.0,
zero differing voxels, zero centroid displacement, and zero mean or maximum
surface displacement.

The independent dose-isosurface gate bound the synthetic RTDOSE values to the
effect-equivalent test field, applied a direct 10 Gy threshold, and compared
the exported mask with `RTDOSE * DoseGridScaling >= 10 Gy`. Voxel counts were
identical and the contour round trip had Dice 1.0 with zero differing voxels.

## Automated coverage

The focused exporter suite contains eight tests covering:

1. separate axial CT-referenced RTSTRUCT generation and source immutability;
2. oblique patient-coordinate geometry and contour-plane identity;
3. source CT tamper rejection;
4. atomic cleanup when staged DICOM readback validation fails;
5. available-field gating;
6. Layer 3.2 non-local consequence export and explicit research semantics;
7. direct RTDOSE-threshold agreement with an exported effect-equivalent ROI;
8. complete DICOM-to-Layer-3.1-to-deferred-field-to-RTSTRUCT operation, including known-ROI identity export.

The Qt suite separately verifies the dedicated workflow page, disabled state
without a current biological field, threshold parsing, release identity, and
complete workstation construction.

Release-gate results:

| Gate | Result |
|---|---:|
| Exporter, GUI, workflow, release contract, and source integrity | 75 passed; 13 subtests passed |
| Repository suite without two sandbox-incompatible native VTK/PyVista rendering cases | 353 passed; 2 deselected; 40 subtests passed |
| Ruff and Python compilation | PASS |

The two deselected cases abort inside the sandbox's native rendering runtime.
They are existing display-path tests, do not call the RTSTRUCT exporter, and
remain enabled in the Linux/Xvfb GitHub release workflow.

Machine-readable end-to-end evidence is stored in
[`artifacts/workflow-validation.json`](artifacts/workflow-validation.json).

## Validation boundary

This evidence verifies ASCEND's DICOM construction, source identity, patient
coordinates, image references, readback, and internal geometric round trip. It
does not establish clinical validity of the biological models.

The automated environment did not contain an institutional Eclipse instance.
Eclipse import, display, structure volume, and export-back acceptance testing
against the exact deployed Eclipse version remains an external release-site
qualification step.
