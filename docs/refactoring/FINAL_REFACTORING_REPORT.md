# Architectural refactoring execution report

**Status: implemented changes locally verified; overall request incomplete.**
The branch has not passed GitHub CI because the account is locked for billing.
Comprehensive interface documentation also remains incomplete. This report is a
record of achieved and outstanding work, not a declaration that the definition
of done or publication requirements have been satisfied.

The baseline is `da4525821128969188574975e3800a30b4574d92`. The measured published
implementation is `61e63a7e319c4b147ebaa99a2f0dd8343ab0cbe2`, with tree
`63b4c2813301f111d999a40733d7c4555a8fb69f`. Its production/test source matches
the locally verified implementation; the publication record explains commit
identity differences. [PR #24](https://github.com/kaiwooodger/ASCEND/pull/24)
was draft against the release integration branch when this report was completed.
It and PR #25 were subsequently merged. That later repository action does not
change the verification status recorded here.

## Architecture and implemented changes

The original controller combined case selection, staged configuration,
auxiliary-dose registration, workflow state and dispatch. Large GUI builders and
refresh/configuration methods mixed distinct presentation responsibilities.
Biological consumers imported geometry, persistence and Qt rendering through
private interfaces in unrelated services/viewers. A DVH parser/eligibility cycle
crossed ingestion and identity-binding responsibilities.

| Area | Implemented change | Primary modules |
|---|---|---|
| GUI | Named tab/control, configuration and stored-result presentation stages with existing ownership | `workstation_biology_pages`, `workstation_configuration`, `workstation_refresh` |
| Application | Stable facade delegating case selection, configuration, auxiliary registration and dispatch | `controller`, new `case_management`, `configuration`, `auxiliary_dose`, `workflow`, `contracts` |
| Shared boundaries | Public native-geometry, deterministic-array and Qt primitive interfaces; compatibility aliases | `dicom/stored_geometry`, `persistence/arrays`, `gui/qt3d_primitives` and consumers |
| Validation | Parser-independent endpoint/name contracts; import cycle removed | `validation/dvh_contracts`, `dvh_eligibility`, `reference_import`, `eclipse_dvh` |
| Scientific orchestration | Ordered response grouping, stored-field verification, graph/spill aggregation and auxiliary identity/decode stages | `layer3/lq/service`, `layer3/nonlocal_effect/service`, `layer1/component_dose` |
| Quality and packaging | Architecture/protected-source/doc ratchet, narrow typing, coverage, exact comparison, clean sdist smoke | Audit/regression tools, tests, `pyproject.toml`, existing workflows |
| Test lifecycle | Release retained Qt test widgets between cases | `tests/conftest.py` |
| Documentation | Measured baseline and reports, boundary contracts, test-module purposes, corrected current Layer 3 claims | `docs/refactoring`, documentation index and status guides |

The [dependency analysis](ARCHITECTURAL_DEPENDENCY_ANALYSIS.md) includes before
and after diagrams. [Architecture decisions](ARCHITECTURE_DECISIONS.md) records
ownership, alternatives and compatibility constraints. The exact changed-file
inventory is in `evidence/changed-files.json`; the PR contains reviewable commits.

## Quantitative changes

| Measurement | Baseline | Refactored |
|---|---:|---:|
| Tracked Python files in audited scopes | 221 | 238 |
| Python bytes | 2,690,691 | 2,753,937 |
| Physical / logical lines | 51,968 / 35,696 | 53,383 / 36,477 |
| Production Python bytes | 2,138,141 | 2,160,945 |
| Production physical / logical lines | 40,989 / 28,025 | 41,550 / 28,278 |
| Production private imports | 14 | 3 |
| Static import cycles | 1 | 0 |
| Annotated argument/return slots | 4,113 / 4,229 | 4,294 / 4,412 |
| Documented unlocked modules | 176 / 216 | 232 / 233 |
| Documented public definitions | 509 / 1,218 | 555 / 1,262 |

Annotation presence rose from approximately 97.26% to 97.33%; this is not an
estimate of type correctness. Eight new application/shared modules pass targeted
mypy locally. Whole-package typing was not repaired. Source size increased as
interfaces, contracts and tests were added; fewer lines was not the objective.

| Priority method | Lines before → after | Cyclomatic before → after | Cognitive before → after |
|---|---:|---:|---:|
| Controller `configure` | 152 → 3 | 60 → 1 | 40 → 0 |
| Controller auxiliary registration | 137 → 26 | 16 → 1 | 7 → 0 |
| Build Layer 3.1 page | 470 → 68 | 1 → 1 | 0 → 0 |
| Build Layer 3.2 page | 260 → 80 | 2 → 1 | 1 → 0 |
| Save configuration | 226 → 29 | 61 → 10 | 51 → 8 |
| Load configuration | 230 → 117 | 83 → 36 | 86 → 28 |
| Main refresh | 177 → 25 | 45 → 3 | 33 → 3 |
| Layer 2.1 refresh | 185 → 79 | 42 → 19 | 37 → 11 |
| Layer 2.2 refresh | 123 → 53 | 31 → 16 | 30 → 14 |
| Layer 3.1 `run` | 288 → 245 | 58 → 53 | 73 → 65 |
| Materialise visualisation fields | 128 → 85 | 65 → 40 | 68 → 42 |
| Layer 3.2 `run` | 375 → 313 | 63 → 45 | 58 → 40 |
| Validate auxiliary dose | 431 → 349 | 102 → 73 | 116 → 85 |

These are the orchestrator measurements. Logic remains in extracted helpers;
the facade reductions do not measure total subsystem simplification. Linear GUI
construction had low complexity despite its length. The proposed 30% reduction
was not met for Layer 3.1 `run`, Layer 3.2 `run` or auxiliary-dose validation.
Further decomposition needs a scientific/test rationale, not numerical targeting.

## Verification and performance

The complete suite passed 404 tests and 40 subtests, preserving all 4,097 reported
warnings. Frozen sources, integrity contracts and acceptance criteria remain
byte-identical. Exact synthetic metric, geometry and non-local scalar/array
comparisons passed. Both synthetic formal CLI workflows, source/wheel build and
clean installed GUI/science smoke checks passed locally.

Statement coverage rose from 74.1307% to 74.3156%; branch coverage stayed at
54.1755%. Uncovered statements did not decrease. Suite elapsed time fell from
2,202.98 s to 59.22 s because test-owned Qt windows were released. This does not
establish scientific or interactive GUI acceleration. Nine-repeat synthetic
workflow and controller-import medians differed by less than 0.4%; initial slower
timings and the follow-up are both retained in the
[performance report](PERFORMANCE_COMPARISON.md).

## Outstanding work and risks

1. GitHub jobs cannot start while the account is locked for billing. The latest
   branch must pass the existing platform/security/package/formal matrix after
   execution is restored. Local macOS checks cannot establish Windows/Linux or
   minimum-Python compatibility.
2. There are 707 undocumented public definitions and additional undocumented
   private logic. Existing prose also needs scientific adequacy review. The
   requested 100% documentation standard has not been achieved.
3. Whole-package typing, extended lint findings, high-complexity scientific
   methods and three production private imports remain. The new checks prevent
   specific regressions rather than certifying the entire codebase.
4. Headless imports are verified, but a reduced-dependency install is not
   implemented. Default desktop dependencies remain intact.
5. Exact comparison covers selected synthetic cases, not every scientific input.
   External clinical/TPS evidence and historical validation gaps are unchanged.
   Large-field memory and interactive responsiveness are not newly benchmarked.
6. The refactor identified conflicting MIT and proprietary licence declarations.
   The author subsequently selected MIT and the current README, package metadata,
   citation metadata and 2.4.2 release guidance now agree with `LICENSE`.
7. A manuscript, complete disclosure review, research-use evidence and public
   development-history assessment are not supplied by architectural tests.

Human review should focus on invalidation/exception ordering, mutable
configuration effects, Qt worker/object lifetime across platforms, scientific
stage inputs and array ownership, provenance equivalence exclusions and the
remaining documentation contracts. The refactoring execution made no merge,
release, tag change, clinical-validation claim or publication-readiness
certification; subsequent merges are identified above.
