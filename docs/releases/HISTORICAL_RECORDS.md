# Historical engineering and release records

ASCEND retains dated and version-specific records so that earlier scientific and
engineering decisions remain auditable. These documents describe the version or
date in their title. They do not override the current ASCEND 2.4.4 release record,
validation status or reviewer guide.

## Release records

Files named `RELEASE_<version>.md` describe the named historical state. The
current package record is [RELEASE_2.4.4.md](RELEASE_2.4.4.md). A release record
does not prove that a Git tag or GitHub Release exists; confirm immutable tags on
the repository's Releases page and record the exact commit.

## Dated scientific and workflow audits

The following files preserve findings from their stated implementation state:

- `ASCEND_1.8.1_DROPDOWN_PREFILL_REPORT.md`;
- `DICOM_RT_TO_LAYER31_WORKFLOW_AUDIT_2026-09-08.md`;
- `GUI_WHITESPACE_AUDIT_1.5.0.md`;
- `LAYER31_SCIENTIFIC_KERNEL_AUDIT_2026-08-25.md`;
- `LAYER31_SCIENTIFIC_KERNEL_AUDIT_2026-08-27.md`;
- `MODULE3_MEMORY_PERFORMANCE_AUDIT_2.3.0.md`; and
- `RELEASE_FREEZE_1.3.5.md`.

Statements such as “not implemented”, “removed”, historical Python support and
historical test counts apply only to the identified state. Current Layer 3 and
platform status are described in [VALIDATION_STATUS.md](../science/VALIDATION_STATUS.md).

## Superseded architecture and performance records

`ARCHITECTURE_BASELINE.md`, `ASCEND_ARCHITECTURAL_REFACTOR_REPORT.md`,
`PERFORMANCE_BASELINE.md` and `REGRESSION_REPORT.md` are retained as source
evidence. The current architectural comparison and measured limitations are in
[`refactoring/`](../refactoring/FINAL_REFACTORING_REPORT.md).

Historical evidence must not be silently rewritten to agree with later code.
Where a statement is obsolete, current documentation identifies the superseding
source and preserves the original version boundary.
