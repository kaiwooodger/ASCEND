# Architecture decisions

These decisions describe the implemented branch, not a proposed directory
reorganisation. Scientific equations, model identifiers and external payloads
remain owned by their existing subsystems.

## Preserve the workstation composition model

Biology page builders and configuration/refresh methods mixed several stages in
single methods. Cohesive tab, control-group, configuration and presentation
stages were extracted inside the existing mixins. Widget attributes remain on
the same workstation; parent relationships, construction order, signal binding
and controller entry points are retained. A wholesale move into new page classes
would add ownership and signal-lifetime risk without establishing better science
boundaries. Characterisation tests cover tab order, widget ownership and gates;
existing GUI tests cover the wider workflows.

Qt test windows are explicitly closed and deferred deletion is drained between
tests after workers finish. `close()` alone retained hidden top-level widgets,
making subsequent stylesheet application increasingly expensive. This correction
is confined to the pytest lifecycle. It does not change production rendering or
demonstrate faster interactive use.

## Put shared operations under their owning subsystem

| Interface | Owner and contract | Compatibility |
|---|---|---|
| `decode_native_geometry` / `NativeGeometry` | DICOM representation adapter; patient LPS coordinates in mm, native frame order, float64 vectors; no resampling or new validation | Graph service retains `_geometry` alias |
| `write_deterministic_npz` | Persistence; sorted members, original dtypes and deterministic ZIP metadata; streamed temporary members | LQ basis retains `_deterministic_npz` alias |
| `vertex_normals`, `mesh_renderer`, `material` | Qt-only rendering primitives; caller retains scene ownership | Physical viewer retains private aliases |
| DVH endpoint/name contracts | Validation; parsed-record D2/D95 completeness, separate from parser and ROI identity binding | Existing eligibility imports remain available |

Layer 1's archive writer remains separate because its dtype coercion and atomic
publication semantics differ. The shared biological writer writes directly to
its target; callers retain staging-directory publication and concurrency duties.
No operation was consolidated merely because it had a similar name.

## Keep the application facade stable

`case_management` owns header selection and name-to-identity binding.
`configuration` owns staged reconciliation and ordered invalidation.
`auxiliary_dose` records independently validated component provenance and course
sources. `workflow` classifies downstream failures and persists state. Narrow
logging/invalidation callbacks express the controller-owned effects explicitly.

The controller retains public signatures, reset lifecycle, service instances and
export entry points. Existing cache and reporting services were reused; no empty
cache-management or export abstraction was introduced. Configuration remains
mutable during preparation, and exceptions retain their original ordering and
partial-effect semantics. This is not a new transaction guarantee.

## Bound scientific extraction to tested stages

Layer 3.1 groups ordered fraction-response branches in `FractionResponseStage`.
The tuple holds references to the existing branch/state objects, preserving
array ownership and avoiding field copies. Stored-field verification is separate
from regeneration, including hash/member checks and unchanged rejection paths.
Layer 3.2 separates graph comparison and peri-GTV shell aggregation. Auxiliary
intake separates patient/source identity checks from physical-dose decoding.

Floating-point expressions and their sequence were retained. No change was made
to the fraction-response algorithms in `response/course.py`. Larger decomposition
remains review work: a 30% complexity reduction was not achieved for every
scientific orchestrator, and transferring code into helpers is not evidence that
the total scientific reasoning burden has disappeared.

## Add narrow typing without migrating external schemas

`NativeGeometry`, `FractionResponseStage`, the mesh protocol and callback aliases
clarify internal shape/ownership and execution boundaries. Existing JSON mappings
remain compatible. New application/shared modules have targeted mypy coverage;
whole-package typing debt is reported rather than hidden with new broad ignores.
The existing repository-wide `follow_imports = "skip"` setting means a targeted
pass does not certify all transitive dependencies.

## Preserve default installation

The existing desktop installation retains Qt and visualisation dependencies.
Subprocess tests establish that controller/CLI imports do not require importing
Qt, PyVista, VTK or Tk. This is runtime import isolation, not a reduced-dependency
installation. A separate headless distribution would require a deliberate
packaging compatibility decision and is not advertised here.

Clean wheel and source-distribution tests construct the installed GUI and check
BED/EQD2 outside the checkout. An `audit` extra supplies optional measurement
tools. CI retains existing security and portability gates while adding focused
architecture, documentation, typing, coverage and exact-equivalence checks.

## Retain governance and unresolved evidence

PR #24 targeted the release integration branch and was left draft at the end of
the recorded refactoring execution. It and release-integration PR #25 were later
merged. The four frozen sources, their integrity contracts, acceptance criteria
and release identity were not changed by the architectural refactor. GitHub
Actions was prevented from executing by an account billing lock; local success
is not substituted for passing CI, and the later merge does not supply those
results. The licence conflict recorded during that work was subsequently resolved
by consistently declaring the existing MIT Licence in the package metadata,
citation metadata, release guidance and README. Incomplete API documentation
remains an explicit finding in the readiness assessment.
