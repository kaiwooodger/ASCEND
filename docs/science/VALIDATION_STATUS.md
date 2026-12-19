# Validation status and remaining evidence

Applies to ASCEND 2.4.4. Historical case and platform evidence is identified
separately from current synthetic computational verification.

## Current computational verification

The architectural refactoring is assessed against source commit `da45258` using
synthetic fixtures. The local suite passed 404 tests and 40 subtests. Selected
physical/LQ/MLQ endpoints, native geometry and non-local field bytes matched the
baseline exactly. The four frozen kernels, integrity contracts and acceptance
criteria remained byte-identical. See the
[scientific integrity report](../refactoring/SCIENTIFIC_INTEGRITY_REPORT.md) for the
comparison scope and the [regression record](../refactoring/REGRESSION_VERIFICATION.md)
for platform and CI limitations. These checks do not extend external validation.

## Historical external and release evidence

The observations below are retained from earlier validation records. Their
external source datasets were not reprocessed during the synthetic refactoring
audit; they must not be interpreted as new evidence from this branch.

- Frozen Layer 1, Layer 2.1, and Layer 2.2 sources remain byte-identical.
- Existing PHPROLRT01 Layer 1 dose and masks remain bitwise identical to the validated baseline.
- Existing Layer 2.1 and Layer 2.2 numerical regression evidence remains unchanged.
- The native PySide6 GUI opens, renders all ten workflow pages, and exposes no scientific calculation code.
- The dedicated Eclipse synthetic 5V5 Layer-2.2B DICOM fixture completes through Layer 2.2 with explicit vertex provenance.
- The original PHPROLRT01 graph retains its three-component warning and is rendered for visual inspection.
- The four-case vertex-volume discrepancy is quantified under a declared equal-component-sphere sensitivity model: effective ASCEND source expansions are 0.143–0.254 mm for contour volume, 0.158–0.247 mm for CT-grid volume, and 0.161–0.265 mm for dose-grid volume.
- Aggregate vertex-volume ranking is `LR_04 > LR_02 > LR_05 > LR_06` for Eclipse and every ASCEND representation, with no analytic rank crossing under any uniform inward offset from 0.1 to 0.3 mm.

## PHPROLRT01 graph inspection

The stored graph contains three visibly separated nearest-neighbour subgraphs in the centroid projection. The five stored edges and their component colours are internally consistent with the frozen undirected 1-nearest-neighbour rule; the warning is therefore not a serialization or GUI artefact.

This does not prove that the three subgraphs represent the intended treatment lattice. The nodes were derived from 26-connected components of one aggregate VTV_H mask rather than explicit RTSTRUCT vertices. The `connected_components_derived` provenance and `graph_disconnected` warning must remain. The CC07–CC08 edge also has an iPVDR of approximately 9.46 because its local valley D50 is approximately 1.44 Gy, while the other four edge iPVDR values are approximately 1.34–1.44. The edge table exposes this result for case-level review without automatically excluding it.

## Eclipse DVH evidence located

The local evidence set contains:

- `<local-validation-evidence>/Layer1_Eclipse_DVH_Comparison.csv`
- `<local-validation-evidence>/Layer1_Eclipse_DVH_Comparison.json`
- `<local-validation-evidence>/Layer1_Eclipse_10Test_Debug.json`

For PHPROLRT01, the recorded comparison covers volume, D95, minimum, maximum, and mean dose for nine structures. The dose comparisons largely pass the stated provisional criteria. Recorded exceptions and warnings remain visible, including VTVH anatomical-volume disagreement and the Lung_subHD maximum-dose discrepancy.

This does not constitute the requested complete formal endpoint set. D90, D50, V95, and V100 are not present in the stored comparison table, and the case RTPLAN is unapproved. ASCEND must not label the Eclipse validation stage complete until those predetermined endpoints and acceptance criteria are supplied and evaluated on characterised cases.

The boundary-offset result closes the comparative rank-sensitivity question only. The offsets are exact algebraic equivalents under the declared model, not observed surface displacements or an inferred Eclipse algorithm. A global leave-one-case-out correction passes only two of four cases for every representation. The frozen Eclipse scalar-volume failures therefore remain unchanged, and external Eclipse voxel equivalence remains unassessed.

## Required external evidence

- A characterised LRT plan with independently confirmed Rx_L and Rx_H.
- Explicit vertex structures and, where applicable, an explicit planned valley structure.
- Eclipse exports for D95, D90, D50, Dmean, V95, and V100 with frozen agreement criteria.
- Identity-locked Eclipse binary segment masks or meshes on the declared native grid for like-with-like voxel and surface comparison.
- Test cases for simultaneous integrated, sequential-boost, and composite-dose contexts.
- At least one approved or formally designated research-reference plan if approval status is relevant to the validation claim.

## Biological implementation and interpretation

The earlier statement that Layer 3 had no implementation is obsolete. Current
Layer 3.1 contains fraction-history reconstruction, LQ BED/EQD2, MLQ response,
modelled therapeutic ratio and TCP services. Layer 3.2 contains the documented
non-local biological model. Their availability does not establish external
biological benchmarking, clinical outcome prediction, or NTCP validation.
Model-specific warnings, applicability gates and parameter provenance remain
authoritative. See [Layer 3.1 methods](LAYER31_LQ_BED_EQD2.md) and
[Layer 3.2 scope](LAYER32_NONLOCAL_EFFECT.md).
