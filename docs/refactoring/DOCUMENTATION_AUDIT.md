# Documentation audit

The requested comprehensive documentation standard is **not yet met**. The
audit distinguishes a non-empty docstring from a scientifically adequate
contract. It must not be used to certify completeness from presence alone.

## Measured coverage

The inventory covers tracked Python in `ascend`, `tests`, `tools`, `benchmarks`
and `validation`. The `scientific/legacy` directory is excluded from docstring
coverage; its source remains protected. Names are classified as public when none
of their qualified components begins with an underscore.

| Presence measure | Baseline | Published implementation |
|---|---:|---:|
| Unlocked modules with docstrings | 176 / 216 | 232 / 233 |
| Public definitions with docstrings | 509 / 1,218 | 555 / 1,262 |
| All definitions with docstrings | 591 / 1,962 | 674 / 2,027 |

The one remaining module-level gap is `tests/test_source_integrity.py`, retained
byte-for-byte as an additional protected integrity contract. All unlocked
production modules have module docstrings. There are still 707 undocumented
public definitions: 264 in production, 412 in tests, 20 in validation utilities,
10 in tools and one in benchmarks. The full missing-definition inventory,
including private methods with meaningful logic, is retained in
`evidence/documentation-gaps.json`. No generic autofill was used to convert those
gaps into misleading coverage.

## Changes and rationale

New application, persistence, geometry, rendering and validation boundaries state
their ownership and exclusions. Scientific stage docstrings describe unchanged
ordering, borrowed arrays, applicability and artifact checks. Test/helper module
docstrings identify their verification purpose. These additions do not imply
that every pre-existing method in a changed module has a complete contract.

`CODE_DOCUMENTATION.md` previously claimed every public interface was documented
and that Layer 3 had no active implementation. Both claims conflicted with the
current source. It now links measured coverage and describes current gated
biological services. `VALIDATION_STATUS.md` distinguishes historical external
evidence from this branch's synthetic computational verification. Historical
cohort and voxel-comparison limitations remain intact. The documentation index
now separates current refactoring evidence from earlier release records.

The mandatory writing-style skill was applied. Connected-source searches did not
return suitable scientific writing references. The supplied instructions and
existing ASCEND technical documents were used as the fallback. This does not
assert independently verified authorship of every existing repository paragraph.

## Non-Python and configuration review

`ascend/web/static/app.js` has a module boundary comment and specific comments on
configuration preservation, result rendering and reset. It remains a compact,
largely undocumented browser adapter: asynchronous API errors, DOM updates and
individual event-handler contracts are not comprehensively described. Python AST
coverage does not measure JavaScript, HTML, CSS, YAML or TOML documentation.

`pyproject.toml` retains the established GUI installation and adds optional audit
dependencies. Workflow additions name the baseline, same-environment comparison,
coverage and source-install responsibilities. Configuration schemas and existing
scientific parameter metadata remain unchanged. No generated API site was added:
rendering incomplete docstrings would not close the substantive documentation
gap. Existing method and workflow guides remain the primary scientific reference.

## Remaining documentation work

Production gaps are concentrated in workstation widgets, biological viewers,
visualisation controllers/models, spatial sampling, fraction history and several
scientific result contracts. Private configuration and renderer methods also
need purpose, mutation, units/coordinate and failure-path explanations where
applicable. Test methods need descriptions of the condition and observable
behaviour under verification, rather than restatements of their names.

The inventory records absence, not prose accuracy. Existing short docstrings
need semantic review for array layout, precision, mutation, cache lifetime,
exceptions, parameter provenance and model applicability. Scientific references
must be checked against the actual implementation; they cannot be inferred from
function names. The remaining documentation work is unexecuted, not a successful
gate and not a task that the automated ratchet performs.

## Reproduction and maintenance

```bash
python -m pip install '.[audit]'
python tools/audit_architecture.py architecture.json
python tools/check_architecture.py
```

The ratchet prevents newly introduced undocumented symbols relative to the
baseline. It does not require every historical symbol to be fixed in one change,
and does not validate docstring content. Frozen kernel documentation belongs in
unlocked interfaces and methods guides, never in the frozen source files.
