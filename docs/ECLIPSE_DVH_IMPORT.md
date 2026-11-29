# Eclipse DVH reference import

ASCEND 2.4.2 Layer 1 accepts a canonical TPS endpoint CSV, one Eclipse cumulative-DVH text export, or a folder containing Eclipse `.txt` exports. Every imported structure must supply valid D2% and D95% dose endpoints.

The Eclipse path is configured under **Case configuration → Eclipse DVH reference (CSV, TXT, or folder)**. Select **Browse folder** when Eclipse produced multiple files for the same patient and plan.

## New-case workflow

Eclipse text exports depend on the ASCEND target-role mapping because Eclipse structure names do not carry GTV, T_L, VTV_H, or VTV_L semantics. For a new case:

1. Import and select the DICOM treatment chain.
2. Select the Eclipse text file or export folder.
3. ASCEND verifies D2% and D95%, binds each DVH structure to one RTSTRUCT ROI, and prefills the rasterisation scope.
4. Assign target roles only from the resulting DVH-verified ROI list and save the structure mappings.
5. Run Layer 1 to normalize the complete reference and create comparison artifacts.

If a text reference is selected before target roles are saved, ASCEND retains the path and reports endpoint mapping as pending. Saving the mappings automatically retries endpoint import. A successful reference parse with no eligible Dxx, Vxx%Rx, or VxxGy endpoint is reported separately from a deferred mapping; it is not reported as a successful zero-endpoint mapping.

## Identity and ambiguity gates

Import stops before validation when:

- the Eclipse Patient ID differs from the ASCEND DICOM Patient ID;
- the selected files contain more than one patient, course, plan, or total-dose normalization;
- the Eclipse plan label differs from the selected RTPLAN label;
- required patient, plan, or structure sections are absent;
- any imported structure lacks a valid D2% or D95% endpoint (`TPS_DVH_REQUIRED_ENDPOINTS`);
- a DVH structure is absent or ambiguous in the selected RTSTRUCT;
- a supplied RTSTRUCT UID or ROI number is incomplete or conflicts with the selected RTSTRUCT;
- redundant preferred exports disagree beyond 0.001 Gy or 0.01 cc.

Layer 1 remains blocked until one of the verified DVH structures is assigned to the required GTV role.

ASCEND does not infer structure meaning from export filenames. It reads every `Structure:` section and applies the explicit ASCEND structure-role configuration. Filename labels such as `CTV`, `vertices`, or `valleys` are not treated as evidence.

## Compatibility contract

Compatibility is case-independent but format-bounded. The importer supports arbitrary patient IDs, plan labels, and structure names when the file is an Eclipse text DVH export using English field labels. Supported variations include:

- one structure per file or all structures in every file;
- UTF-8 with or without BOM, UTF-16, and Windows-1252 text;
- decimal-point and decimal-comma numbers, including common thousands separators;
- `Gy`, `cGy`, `cm³`, `cc`, and `mL` units;
- direct dose or relative dose normalized through the exported total dose;
- absolute-dose-first or relative-dose-first cumulative curves;
- two-column dose/volume and three-column dose/relative-dose/volume curves;
- common Eclipse label variants for patient, plan, course, total dose, volume, minimum, maximum, and mean dose.

Binary Eclipse objects, screenshots, PDFs, differential DVHs, localized non-English field labels, and manually edited reports without stable headers are outside this contract. They are rejected rather than silently guessed. A new export variant requires a de-identified fixture and parser regression test before it enters the validated import contract.

## Metric normalization

The importer recognizes `Volume`, `D95`, `D2`, `Min Dose`, `Max Dose`, and `Mean Dose` for every exported structure. `D2`, `D2%`, `D_2%`, `D95`, `D95%`, and `D_95%` canonical endpoint labels are normalized to `D2` and `D95`. It normalizes:

- `cm³`, `cc`, and `mL` to `cc`;
- `Gy` directly;
- `cGy` to `Gy`;
- relative dose `%` to `Gy` only through the explicit Eclipse `Total dose [Gy]` field.

When redundant reports provide both direct Gy values and relative-dose percentages, direct Gy is preferred. Relative exports remain recorded as corroborating observations. Cumulative curves are accepted in either Eclipse column order and stored in normalized dose-first form.

If the total-dose normalization is absent, direct Gy/cGy metrics remain usable. Relative-dose metrics are marked not assessed and generate a Layer 1 warning; they are never converted using RTDOSE maximum or an inferred prescription.

## Validation pathway

The verified DVH-to-RTSTRUCT bindings are the complete Layer 1 rasterisation set. RTSTRUCT contours without imported DVHs are retained in the inventory as not verified and are excluded from rasterisation and downstream selectors. Layer 2 OAR selection and Layer 3.1 alpha/beta assignment require a current rasterised ROI with the same verification evidence.

Configured GTV metrics are bridged into the preserved Layer 1 TPS-agreement calculation. The broader Eclipse audit compares all one-to-one validated structures for volume, D95, D2, minimum, maximum, and mean dose. A comparison is marked `NOT_ASSESSED` rather than guessed when a structure has no validated mask or multiple RTSTRUCT ROIs were combined.

The external Eclipse audit does not replace ASCEND dose reconstruction, contour rasterization, mask QA, or the Layer 1 eligibility gate. It adds independent TPS agreement evidence without changing the preserved scientific calculations.

The current provisional agreement tolerances are 3% of the Eclipse value for volume and the larger of 0.2 Gy or 2% of the Eclipse value for dose. A tolerance exceedance is reported as `WARN`; identity, ambiguity, and mapping failures stop the import.

## Output artifacts

Each Layer 1 result stores:

- `eclipse_dvh_normalized.csv`;
- `eclipse_dvh_curves.csv`;
- `eclipse_dvh_audit.csv`;
- `eclipse_dvh_import.json`;
- SHA-256 hashes for every input export and generated audit artifact.

The Layer 1 GUI exposes these records under **Eclipse DVH audit** and **Import provenance**.
