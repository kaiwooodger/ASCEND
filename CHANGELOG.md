# Changelog

All notable ASCEND changes are recorded here. Tagged releases are immutable; retrospective analyses must record the exact tag and commit. Untagged branch updates require the exact commit.

## [Unreleased]

- Reconcile the package metadata, README, citation metadata and release guidance with the repository's MIT Licence, and add a reviewer-oriented documentation pathway for ASCEND 2.4.2.
- Add equal-component-sphere boundary-offset sensitivity utilities for Eclipse volume diagnostics without changing frozen comparison outcomes or claiming an inferred TPS contouring rule.
- Prepare the repository for public visibility with a 2.4.2 release record, documentation index, contributor guide, public security policy and dependency-update configuration. The earlier source-available wording was superseded by the MIT Licence reconciliation above.
- Remove obsolete internal review tooling and the superseded 1.3.5 root-level user guide from the publication tree.
- Raise the minimum supported Python version to 3.11 after Python 3.10 reached end-of-life and could no longer resolve the patched Pillow dependency required by the security gate.

## 2.4.4

- Publish a per-user Windows x64 installer with bundled Python and scientific dependencies.
- Download and verify the public PHPROLRT01 phantom from the Import DICOM page.
- Verify the installed executable, live phantom and uninstaller on a Windows runner before publishing.

## 2.4.3

- Add wheel installation instructions and the installed `ascend-download-phantom` command for the public PHPROLRT01 phantom.
- Verify the live phantom download from the built wheel during the tagged release workflow.
- Preserve the scientific methods and validation scope documented for 2.4.2.

## [2.4.2] - 2026-10-20

- Scope auxiliary cERT coverage validation to the biological ROI set required by the configured run while retaining explicit source, geometry, and coverage provenance.
- Add incremental LRT biological comparison records for composite-course interpretation without replacing the separately preserved cERT and LRT fraction histories.
- Synchronise package, export, citation, browser, and release-test version identity at 2.4.2.
- Shard the complete Windows GUI test workload deterministically so every portability test runs without exceeding a monolithic hosted-runner timeout.
- Destroy an already-loaded shared Qt application explicitly after the test session so native Qt/VTK teardown cannot convert a complete pass into a process-level crash without importing Qt into non-GUI validation jobs.

## [2.4.1] - 2026-10-08 (branch update; no release tag)

- Permit managed cERT-to-LRT resampling across differing Frame of Reference UIDs only after a separate explicit same-CT coordinate-identity attestation; the default remains a hard stop.
- Preserve both source UIDs, the identity assumption, attestation, original and mapped geometry hashes, bounded-resampling QA, and provisional Module 3 spatial warnings. No image registration or clinical validation is implied.

## [2.4.0] - 2026-10-08 (branch update; no release tag)

- Add explicit, same-Frame-of-Reference trilinear interpolation of a validated auxiliary cERT RTDOSE onto the primary LRT dose lattice when the exported grids differ.
- Require user confirmation, bounded edge coverage, validated physical units and source identity, distinct plan and dose sources, and immutable source/output geometry and dose hashes.
- Record resampling QA and provisional research warnings in the component artifact and Module 3 fraction-history gates; preserve separate cERT and LRT fractions.
- Keep exact-grid intake unchanged; do not perform registration, deformation, or implicit resampling.

## [2.3.3] - 2026-10-08

- Match the auxiliary cERT RTPLAN to the selected RTDOSE reference when both files are in one folder; start manual selection in the RTDOSE folder otherwise.
- Report the selected, referenced, and primary RTPLAN identities on linkage failure, and detect a stale primary Layer 1 plan selection.
- Preserve the distinct-source and fraction-history safeguards introduced after 2.3.2.

## [2.3.2] - 2026-10-07

- Accept Varian private RT Plan Storage `1.2.246.352.70.1.70` for managed auxiliary dose intake when the RTDOSE references the exact class and instance.
- Require Varian provenance, photon `BeamSequence`, `MLCX1` and `MLCX2`, no `IonBeamSequence`, and fraction-group evidence before private-class acceptance.
- Record private-class acceptance as a provisional warning in component, treatment-source, and Module 3 provenance.

## [2.3.1] - 2026-10-07

- Permit a primary-versus-auxiliary PatientID mismatch only after explicit same-patient attestation in the managed cERT intake.
- Continue to block auxiliary RTDOSE–RTPLAN PatientID disagreement, RTPLAN linkage mismatch, Frame of Reference mismatch, and dose-grid mismatch.
- Store the primary and auxiliary PatientIDs, user attestation, warning state, and identity-validation outcome in the immutable component artifact.
- Propagate the identity warning through the managed component summary, treatment-source provenance, fraction-history gate, and Module 3 evidence.

## [2.3.0] - 2026-10-07

- Correct Module 3 auxiliary-component loading so managed `component_dose_result.json` sources satisfy the validated-dose contract instead of failing with `missing_validated_component_dose`.
- Prevent auxiliary dose-only sources from creating duplicate ROI-history instances; primary Layer 1 remains the sole anatomical identity and mask authority.
- Decode only masks required by the configured biological run instead of every rasterised structure in the Layer 1 archive.
- Cache fraction-event statistics, hashes, course-history hashes, and maximum-fraction fields to prevent repeated full-volume scans and allocations.
- Hash P/Q arrays in bounded chunks and stream deterministic cache archives instead of constructing full encoded byte copies in memory.
- Avoid the maximum-fraction dose volume when neither field materialisation nor a high-dose warning requires it.
- Release tumour-effect storage after survival conversion and omit six grid-sized TCP fields when full-map materialisation is disabled, including all TCP sensitivity iterations.
- Add regression contracts for managed auxiliary Module 3 execution, selective mask loading, cached volume evidence, and scalar-only TCP equivalence.

## [2.2.0] - 2026-10-06

- Add validated auxiliary treatment-component dose intake inside the primary LRT case without a second TPS-DVH, RTSTRUCT-mask, or case workflow.
- Validate patient identity, RTPLAN–RTDOSE linkage, Frame of Reference, physical dose type and units, finite non-negative dose, exact primary-grid compatibility, fraction count, and PLAN-total versus FRACTION-dose representation before publication.
- Publish immutable case-local `component_dose_result.json` and dose archives, then register primary LRT and auxiliary cERT sources automatically for fraction-resolved Module 3 calculation.
- Show top-level failed biological gates and controller errors instead of `No blocking reason recorded`; label therapeutic-ratio and TCP branches as optional when unconfigured.
- Add explicit cERT-only and auxiliary-component treatment modes, stable user-controlled case storage names, and saved-case discovery.

## [2.0.0] - 2026-10-02

- Replace the internal layer taxonomy throughout the Qt and browser interfaces with a purpose-led three-module workflow: Module 1 Validation, Module 2 Dosimetry, and Module 3 Radiobiology.
- Clarify navigation, page titles, action labels, prerequisites, viewer guidance, status summaries, and empty states without changing scientific service keys or stored result schemas.
- Apply a deterministic Qt 6 Fusion dark palette and refined component styling across macOS, Windows, and Linux.
- Add production installation, launch, operating, verification, and release instructions.
- Make biological RTSTRUCT structure-set labels, names, series descriptions, and descriptions identify the exported biological field, threshold rule, threshold range, and GTV or complete-field domain.

## [1.9.0] - 2026-09-28

- Add a separate Biological RTSTRUCT workstation page for thresholding current Layer 3.1 and Layer 3.2 voxel fields.
- Export a new unapproved research RTSTRUCT without modifying the source clinical structure set.
- Sample authoritative biological fields directly on the original CT planes in DICOM patient LPS coordinates and reference the exact source CT SOP Instance UID for every contour.
- Add source-hash, study, frame-of-reference, CT-plane, write/read, and mask round-trip validation gates that fail closed.
- Export a structured manifest and validation record with field identity, model provenance, thresholds, ROI mapping, geometry metrics, and research-use limitations.
- Validate axial and oblique geometry, source-tamper rejection, Layer 3.1 deferred field materialisation, Layer 3.2 non-local consequence export, and the complete DICOM-to-Layer-3.1-to-RTSTRUCT workflow.
- Correct the anisotropic release harness to accept its coarse-grid two-edge fixture as an expected fail-closed Layer 2.2 outcome without weakening the frozen three-edge scientific criterion.

## [1.8.9] - 2026-09-25

- Continue Layer 2.2 calculation on regular native RTDOSE grids with an axis above 2 mm instead of returning `outside_validated_scope`.
- Classify these results as `regular_native_grid_above_2mm_unvalidated` and retain explicit warnings that they are outside Layer 2.2 validation evidence.
- Preserve the native physical-coordinate calculations for centroids, distances, volumes, midpoint spheres, dose sampling, and graph construction.
- Carry the coarse-grid classification into Layer 3.1 research associations and the warning into Layer 3.2 while keeping Layer 3.1 dependent only on current Layer 1 evidence.
- Replace repeated identical-fraction full-volume copies with one float32 dose field plus multiplicity, skip unnecessary dose decoding when Layer 3 only requires masks, and accumulate P/Q and MLQ fields in bounded chunks.

## [1.8.6] - 2026-09-24

- Added an explicit Layer 3.2 alpha/beta source selector for matching the current stored Layer 3.1B tumour inputs or using independent manual alpha and beta values.
- Added Layer 3.2 alpha/beta sensitivity controls that can reuse the complete Layer 3.1 range contract or use an independent tumour site, range, sample count, scaling rule, and rationale.
- Added per-sample Layer 3.2 baseline survival, final survival, biological iPVDR, and signed-shift outputs to the workstation, JSON export, and PDF report.
- Added source provenance, validation, dependency invalidation, and regression coverage for both matched and independent modes.

## [1.8.5] - 2026-09-23

- Added a disabled-by-default tumour-site alpha/beta sensitivity section with user-defined range, sample count, provenance, and an explicit hold-alpha or hold-beta scaling rule.
- Added stored per-sample alpha, beta, SF2, mean tumour surviving fraction, tumour EUD, and regional survivor decompositions.
- Added workstation, PDF, structured export, CSV export, validation, and regression-test coverage.

## [1.8.4] - 2026-09-23

- Added an explicit Layer 3.1B PDF table for vertex, valley, and remaining-tumour mean surviving fractions, tumour-volume fractions, and residual-survivor contributions.
- Added the contribution sum and numerical reconciliation residual to the report.
- Preserved the report-only contract: stored results are presented without recalculation, and the regional model outputs are not observed tumour outcomes.

## [1.8.3] - 2026-09-18

- Added Reset / new case to clear the active controller, inputs, mappings, results, viewers, session provenance, and all reusable case caches. Reset is unavailable during background operations. Saved case evidence and exports are preserved.
- Added an explicit per-OAR PDF table with normal-tissue EUD (Gy), mean surviving fraction (dimensionless), sampled volume, classification, and solver/applicability state. All stored OAR records are reported without recalculation.

## [1.8.2] - 2026-09-14

### Added

- Add an explicit, provenance-required manual override for tumour C1, C2, and C3 alpha and beta inputs. ASCEND derives alpha/beta and LQ SF2 from the entered values to prevent inconsistent parameter records.
- Add manual and RTPLAN-control-point delivery-time sources to both tumour and normal-tissue MLQ editors.
- Store the RTPLAN plan UID, delivery metadata schema, integration method, and resolved seconds per fraction with every RTPLAN-derived model input.

### Corrected

- Reproduce C1, C2, and N1-N3 values from Table 2 of the 2020 RSS Photon GRID white paper. Retain C3 from the separately identified 2022 GRID reference-table publication because the 2020 table contains no C3 column.
- Reject missing, invalid, unsupported, or internally inconsistent RTPLAN delivery-time evidence without falling back to a manual value.
- Prevent ReportLab table-cell overflow by bounding generic nested values and rendering complete BED/EQD2 histograms as page-splittable rows.

### Scientific scope

- Standard parameter provenance changed and therefore changes MLQ-derived results for scenarios whose stored values changed. Existing results become stale when the configuration is resaved and must be recalculated.
- User overrides are labelled exploratory and require a source or rationale. Layer 3.1 remains computationally verified research software, not a clinical outcome model.

## [1.8.1] — 2026-09-10

### Corrected

- Populate the optional Layer 2.1 OAR geometry, Layer 3.1C analytical OAR, and Layer 3.1 alpha/beta selectors directly from current TPS-DVH-verified RTSTRUCT identities.
- Remove the dependency on a current Layer 1 result when presenting eligible dropdown choices, which previously left those selectors empty after a valid DVH import or Layer 1 invalidation.
- Preserve an explicit placeholder selection so ASCEND does not silently assign an OAR or tissue parameter.
- Retain current identity selections across configuration refreshes when they remain DVH-verified.

### Safety and scientific scope

- Continue excluding every RTSTRUCT contour without a valid imported TPS DVH containing D2% and D95%.
- Continue requiring selected downstream identities to resolve to current rasterised Layer 1 masks at calculation time.
- No dose, geometry, physical-metric, or radiobiological formula changed.

## [1.8.0] — 2026-09-09

### Changed

- Made imported treatment-planning-system DVHs the sole authority for RTSTRUCT ROI eligibility.
- Rasterise every and only the ROIs matched to imported DVHs; unmatched contours are excluded from Layer 1 and every downstream selector.
- Restrict Layer 3.1 alpha/beta assignments and spatial-field analysis to DVH-verified, rasterised ROI identities.
- Prefill the rasterisation scope, downstream ROI menus, and supported protocol-native endpoints from the imported DVH.

### Validation

- Require every imported structure DVH to contain valid D2% and D95% dose endpoints; otherwise fail with `TPS_DVH_REQUIRED_ENDPOINTS`.
- Bind DVHs to immutable RTSTRUCT SOP Instance UID and ROI number identities, using a unique normalised structure name only when the source lacks explicit identity fields.
- Detect DVH source, patient, RTSTRUCT, ROI, and persisted-verification changes before Layer 1 calculation.
- Record DVH verification evidence on each ROI inventory entry and exclude unverified entries from Layers 2 and 3.

### Scientific scope

- ROI eligibility and workflow safety contracts changed. Locked dose, geometry, physical-metric, and radiobiological formulae are unchanged.

## [1.6.8] — 2026-09-09

### Added

- Added a coherent A4 PDF report assembled from current stored ASCEND results without recalculation.
- Added grouped export-screen checkboxes for report overview, RTPLAN delivery, individual Layer 2.1 primary metrics, supporting physical evidence, biological/modelled results, warnings, and provenance.
- Added select-all and clear-all controls and persisted the selected report sections in the case configuration.

### Corrected

- Shortened Layer 1 publication, archive, cache, and cache-materialisation staging names so ASCEND-managed temporary paths remain below the legacy Windows path limit for ordinary case roots.
- Retained same-filesystem atomic publication and abandoned-staging cleanup while removing long run identifiers, cache hashes, duplicated artifact names, and full UUIDs from temporary path components.

### Reporting contract

- Keep calculation status, applicability, units, warnings, limitations, interpretation boundaries, and provenance adjacent to the selected results.
- Refuse unknown report sections, an empty selection, and stale stored results.
- Preserve the 1.6.6 RTPLAN control-point beam-on calculation and all locked scientific metric definitions.

## [1.6.6] — 2026-09-09

### Corrected

- Replaced the single-rate RTPLAN beam-on estimate with interval-by-interval integration over the beam `ControlPointSequence`.
- Converted each consecutive cumulative-meterset-weight increment to MU using its referenced `BeamMeterset`, then divided by the `DoseRateSet` active at the interval's starting control point.
- Preserve DICOM control-point inheritance while refusing to borrow a dose rate from the interval end point.
- Fail closed when meterset weights, control-point order, dose rate, final weight, referenced meterset, or primary dosimeter units cannot support a valid calculation.

### Evidence and presentation

- Record the effective dose-rate source control point, cumulative MU, interval MU, interval dose rate, and interval beam-on seconds in RTPLAN delivery metadata version 2.
- Report control-point beam-on time separately from `BeamDeliveryDurationLimit` and retain pre-1.6.6 estimated-time field names as compatibility aliases.
- Label the workstation result as control-point beam-on time and state that it excludes setup, imaging, mechanical-transition, and inter-beam overhead.

### Scientific scope

- Beam-on time is derived from planned RTPLAN metadata. It is not a treatment-record measurement of delivered time.
- Physical dose, Layer 2 metrics, Layer 3 biological calculations, and the 1.6.5 identity-bound anatomical-mask contract are unchanged.

## [1.6.5] — 2026-09-08

### Corrected

- Split the former overloaded OAR configuration into `layer1_rasterisation_rois`, `layer21_oar_geometry_rois`, and `layer31c_oar_rois`.
- Removed all Layer 3.1C name and canonical-name fallback matching. Layer 3.1C now resolves only RTSTRUCT SOP Instance UID plus ROI number against the current rasterised Layer 1 inventory.
- Removed the GTV normal-tissue fallback. Layer 3.1C is `NOT_ASSESSED` when no analytical OAR is selected.
- Made a partially unresolved multi-OAR selection block the whole Layer 3.1C branch with `ROI_REQUIRES_LAYER1_RASTERISATION`.
- Restricted Layer 3.1C display names, canonical mask keys, mask hashes, and structure provenance to values derived from the matched Layer 1 inventory.

### Workflow

- Added separate workstation editors for Layer 1 rasterisation requests, Layer 2.1 OAR geometry masks, and Layer 3.1C analytical OAR masks.
- Populated downstream OAR selectors only from current Layer 1 inventory records whose `rasterisation_status` is `rasterised`.
- Limited Layer 1 invalidation to Layer 1 rasterisation-set changes. Layer 2.1 geometry-only changes stale Layer 2.1; Layer 3.1C selection changes stale Layer 3.1 and Layer 3.2 while leaving Layer 1 current.

### Compatibility

- Preserved `oar_structures` as migration input for pre-1.6.5 case files. It is not consumed by scientific services.
- Legacy identity-bound OAR records migrate to the separated fields. Legacy name-only records are not promoted into Layer 3.1C analytical scope.

### Scientific scope

- Layer 1 remains the sole owner of RTSTRUCT contour interpretation and native-dose-grid anatomical mask creation.
- Layer 3.1 never creates, reconstructs, propagates, or name-resolves anatomical masks.
- Physical and radiobiological formulae are unchanged.

## [1.6.1] — 2026-09-07

### Changed

- Removed the custom Layer 2.2 per-vertex radial-shell dose profiles, background correction, r80/r50/r20 crossings, radial penumbra, and maximum radial-gradient outputs.
- Added whole-plan Paddick gradient-index reporting in the ICRU Report 91 stereotactic-treatment context: `GI = PIV_half / PIV` at 50% and 100% of configured Rx_H.
- Replaced the radial-profile interface and exports with PIV half, PIV, GI, and a native-grid 25%–125% Rx_H isodose-volume profile.
- Made Rx_H and treatment-component changes invalidate Layer 2.2 because the new gradient result depends on prescription context.

### Safety and interpretation

- GI is not assigned to individual vertices; this avoids non-standard allocation of overlapping low-dose wash in multi-target plans.
- Missing Rx_H, empty PIV, dose-grid boundary contact, multiple targets, and sub-cc target context produce explicit unavailable states or warnings.
- GI remains a plan-comparison descriptor, not a clinical pass/fail threshold. Lower GI is interpreted only for matched target volume and similar conformity.

### Scientific scope

- The hash-locked six-metric Layer 2.1 implementation and locked Layer 2.2 graph, midpoint-sphere, iPVDR, and saddle calculations are unchanged.
- The ICRU 91-context gradient extension uses native RTDOSE voxels and physical voxel volumes without interpolation, smoothing, or inferred patient contour.

## [1.6.0] — 2026-09-02

### Added

- Added `Individual vertex QA` as a dedicated Physical workflow page directly below Layer 2.2.
- Consolidated the hover graph overview, vertex profiles, per-vertex dose QA, vertex layout and global FWHM, saddle graphs, and OAR geometry into six sub-tabs.
- Added linked vertex and edge selectors. Graph clicks, profile selection, QA-table rows, vertex-layout clicks, saddle rows, and OAR rows synchronise the same stored identity across the workspace.
- Added hover evidence for Layer 2.2 graph nodes and edges and visible selection highlighting for graph and Layer 2.1 vertex-layout markers.
- Added a dedicated interactive workspace guide.

### Changed

- Layer 2.1 now retains primary metrics, supporting context, and provenance on its original page; vertex-specific presentation is grouped in the unified workspace.
- Layer 2.2 retains calculation controls and the hash-verified 3D masks/dose viewer on its original page; graph/profile/saddle presentation is grouped in the unified workspace.

### Scientific scope

- The unified page consumes stored Layer 2.1 and Layer 2.2 records and performs no scientific recalculation.
- The hash-locked six-metric Layer 2.1 implementation and validated Layer 2.2 graph implementation are unchanged.

## [1.5.0] — 2026-08-31

### Added

- Added a dedicated third Layer 2.1 section, `Vertices layout`, matching the Layer 2.2 graph interaction pattern with projection, zoom, pan, rotation, fit, labels, and stored nearest-neighbour connections.
- Added hover QA menus for vertex D95, V95 relative to RxH, mean/maximum dose, volume, nearest-vertex distance, local FWHM, native-axis FWHM widths, and warnings.
- Added per-vertex local FWHM evidence from linearly interpolated half-local-maximum dose profiles through each vertex dose maximum.
- Added a Global FWHM tab reporting the average, median, minimum, maximum, and individual native-axis values.

### Changed

- Encoded individual vertices with a low-to-high FWHM colour gradient; marker size now independently represents vertex volume.
- Removed empty-result expansion from Layer 1 evidence tabs, Layer 2.2 graph controls, Layer 3.1 fraction history, and Layer 3.2 parameter/result tables.

### Scientific scope

- FWHM and vertex-layout values are optional supporting QA evidence and are not clinical endpoints.
- The hash-locked six-metric Layer 2.1 implementation and validated Layer 2.2 graph calculation are unchanged.

## [1.4.1] — 2026-08-27

### Changed

- Embedded the Layer 3.1 spatial viewer directly in the ASCEND workstation and removed the dedicated top-level viewer window.
- Replaced separate slice and CAD tabs with one dense 2×2 treatment-planning workspace containing transverse, sagittal, coronal, and 3D biological/CAD panes.
- Added top endpoint tabs and bottom workspace tabs while retaining one authoritative field, colour-range, anatomy, ROI, and crosshair state.
- Linked mouse zoom, pan, and 3D rotation changes across the four panes in addition to the shared orientation, zoom, rotation, and fit toolbar.
- Moved detailed 3D mode, geometry, opacity, build-status, and export controls into an optional non-modal CAD controls dialog.
- Expanded the embedded Map workspace with a 600-pixel viewer minimum and a focused tab layout that collapses duplicated page chrome, increasing four-pane height without reopening a detached window.
- Restored the visible vertex/valley/other-GTV residual-survival contribution figure to Step 15 and linked its segments back to the corresponding unified-viewer masks.
- Made Layer 3.1 CAD open as orthogonal biological-effect slices while retaining volume, surface, isosurface, and combined modes in the optional CAD controls.
- Removed Layer 3.2 comparison-page padding and the white graph canvas, reduced per-panel chrome, and expanded synchronized side-by-side maps into the available workspace.

### Scientific scope

- No physical-dose, BED, EQD2, MLQ, EUD, TCP, mask, geometry, or validation calculation changed.
- A revision-to-revision kernel audit reproduced the frozen Layer 3.1B synthetic SF and EUD exactly in ASCEND 1.3.5, 1.4.0, and 1.4.1.

## [1.4.0] — 2026-08-27

### Corrected

- Maximised the main workstation and unified Layer 3.1 viewer against the current monitor's available geometry, with responsive splitter allocation that prioritises the slice and CAD canvases.
- Opened the unified Layer 3.1 spatial viewer as a dedicated top-level window and repaired cross-runtime field materialisation identity checks.
- Added explicit default normal-cell kinetic preset selection for N1–N3 workstation scenarios.
- Evaluated Layer 3.1C normal-tissue survival over validated configured OAR masks and added per-OAR normal-tissue survival-equivalent EUD summaries.

### Changed

- Reworked Layer 3.1 into responsive map, whole-tumour result, and regional-explanation stages.
- Replaced fixed-width result panels and oversized graphics minima with resizable splitters and vertically scrolling control panels.
- Added one linked orientation, zoom, rotation, and fit toolbar for the 2D slice and 3D CAD views.
- Made the shared endpoint and anatomy selectors authoritative across both 2D and CAD displays.
- Changed CAD scalar-bar labels to a high-contrast near-white colour on the dark viewport.

### Performance

- Coalesced continuous CAD interactions to 30 frames per second and renders a reduced-resolution preview while dragging.
- Restores a full-quality frame after interaction and debounces expensive mesh and opacity refreshes.
- Reuses loaded immutable biological volumes and disables costly volume shading in the cross-platform off-screen renderer.

### Scientific scope

- No Layer 3.1 dose, BED, EQD2, MLQ, EUD, TCP, mask, or geometry calculation was changed.
- The physical workflow remains validated through Layer 2.2. Layer 3.1 remains computationally verified research software and is not clinically validated.

## [1.3.5] — 2026-08-24

### Added

- Spatial MLQ-Poisson TCP research branch with explicit gates and provenance.
- Optional Layer 3.2 execution switch, disabled by default.
- Git-commit identity in shared provenance and canonical exports.
- Formal validation contracts, export schema, retrospective protocol, CI workflows, Codespaces configuration, and release packaging.

### Validation

- Physical workflow validated through Layer 2.2.
- Layers 3.1A–D computationally verified but not clinically validated.
- Complete pre-freeze suite: 210 tests passed before repository-governance tests were added.

### Safety

- Clinical data, case state, derived arrays, meshes, logs, and screenshots are excluded from Git.
- Layer 3.2 research outputs are excluded from calculation and export unless explicitly enabled.
