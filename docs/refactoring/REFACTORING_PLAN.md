# Architectural refactoring plan

The reference is commit `da45258`, ASCEND 2.4.2. This work preserves the four
frozen scientific files and their integrity contracts. The machine-readable
inventory in `evidence/baseline-architecture.json` precedes production edits.

## Bounded changes and gates

| Boundary | Observed problem | Implementation and verification |
|---|---|---|
| GUI construction | Biology builders contain 261 and 471 lines, mixing controls, tabs and presentation | Extract cohesive construction stages in the existing mixin; retain window ownership, connection order and tab order; run Qt ownership and existing workflow tests |
| GUI configuration | Save/load methods combine widget interpretation, persistence and feedback | Extract widget-to-configuration and configuration-to-widget stages; retain exception and signal semantics; run configuration and GUI regression tests |
| Shared persistence | Six biological consumers import a private basis writer | Move the unchanged, dtype-preserving writer into a persistence module; retain the old import; test archive bytes, metadata and cleanup |
| Geometry | Viewer and non-local service import a private graph-service adapter | Give the existing adapter a documented DICOM interface; preserve float conversion, alias precedence and native frame order |
| Qt materials | Biology viewers import private physical-viewer rendering functions | Move renderer primitives to a Qt-only module with structural mesh typing and compatibility aliases |
| Controller | Configuration, auxiliary registration and workflow failure handling occupy one facade | Extract case/configuration and workflow responsibilities with explicit inputs and callbacks; preserve public signatures and ordered side effects |
| Scientific services | Applicability, calculation and artifact verification are interleaved | Extract bounded stages with unchanged expression order; compare existing synthetic results and failure pathways before proceeding |
| DVH imports | Three modules form a static cycle through endpoint checking | Place shared endpoint requirements below parsing and identity binding; retain existing import names |
| Packaging | Default installation promises a desktop application | Preserve installed GUI dependencies; verify headless import behaviour separately; do not advertise an unverified reduced-dependency installation |
| Quality | Ruff checks only fatal errors; coverage and documentation debt are unmeasured | Report baseline debt, add focused architecture/type/documentation checks and coverage artifacts without weakening existing gates |
| Documentation | Current documents contain historical Layer 3 claims | Correct claims against code and evidence, distinguish historical validation from current computational verification, and retain unresolved findings |

No new scientific models, changed tolerances, schema migrations or altered
parameter-set identifiers are intended. Extracted interfaces must state array
ordering, units and ownership where relevant. A source move alone does not
establish numerical equivalence.

## Review and repository policy

The implementation branch targets `release/architectural-publication-readiness`.
No pull request is merged and no release or tag is published by this work.
Changes remain independently reviewable commits. Clinical fixtures and generated
case artifacts stay outside the repository; committed evidence contains source
metrics, dependency versions and synthetic scalar summaries only.

## Completion evidence

The final report records actual verification, outstanding documentation debt,
platform evidence and measured complexity. A failed or unexecuted gate remains
visible. Documentation presence is not evidence of scientific adequacy; generated
identifier-to-English filler is not used to manufacture complete coverage.
