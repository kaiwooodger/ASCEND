# ASCEND 1.9.0

Release identifier: `ASCEND-1.9.0-BIOLOGICAL-RTSTRUCT-INTEROPERABILITY-20260928`

## Biological RTSTRUCT export

ASCEND now has a separate **Biological RTSTRUCT** workstation page. It exports
absolute thresholds from current Layer 3.1 and Layer 3.2 biological fields as a
new CT-referenced, unapproved research RTSTRUCT. The source clinical structure
set is read-only and remains byte-identical.

The exporter operates on authoritative voxel fields. It samples each field in
DICOM patient coordinates on the original CT planes, extracts unsmoothed planar
contours, and references the exact CT SOP Instance UID associated with each
contour. Display meshes, VTK isosurfaces, and STL files are excluded from the
scientific export path.

Every export includes a JSON manifest and an independent validation record.
Source hashes, study identity, frame of reference, CT geometry, field identity,
model provenance, threshold direction, contour counts, DICOM write/read status,
and mask round-trip measurements are retained.

## Safety boundary

The exported structure set is labelled as research-modelled and not clinically
validated. Layer 3.2 effect-equivalent values are not absorbed dose. Non-local
exposure and consequence fields are not toxicity, measured cell kill, measured
concentration, biomarkers, or clinical-outcome probabilities.

## Validation scope

Automated validation covers:

- axial and oblique CT-plane geometry;
- DICOM-LPS coordinate and exact CT-image references;
- independent output SOP and Series Instance UIDs;
- source RTSTRUCT immutability;
- Layer 3.1 survival and `-ln(SF)` export;
- Layer 3.1 deferred full-field materialisation;
- Layer 3.2 non-local consequence export;
- source-DICOM tamper rejection;
- threshold-to-contour-to-mask round-trip agreement;
- the complete synthetic DICOM → Layer 1 → Layer 2.2 → Layer 3.1 → RTSTRUCT workflow;
- separate workstation-page construction and fail-closed control state.

The exact institutional Eclipse release was not available to the automated
test environment. DICOM and ASCEND round-trip validation therefore do not
replace an institutional Eclipse import acceptance test.

## Release verification

- Focused exporter, GUI, workflow, release-contract, and source-integrity gate:
  `75 passed`, `13 subtests passed`.
- Repository suite excluding the two native VTK/PyVista rendering tests that
  abort in the sandbox graphics runtime: `353 passed`, `2 deselected`,
  `40 subtests passed`.
- Ruff, Python compilation, source-diff whitespace validation, wheel/sdist
  construction, and isolated wheel validation completed before tagging.

The two excluded native-rendering cases are pre-existing display-path tests;
they do not execute the DICOM RTSTRUCT exporter. They remain part of GitHub's
Linux/Xvfb release workflow.

The release harness also verifies that its 1 × 2 × 2.5 mm synthetic grid
blocks the Layer 2.2 plan endpoint when only two edge-local valley samples meet
the frozen support rule. The harness treats this explicit evidence-insufficiency
block as the expected safe result; the three-valid-edge criterion is unchanged.
