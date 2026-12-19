# Contributing to ASCEND

ASCEND 2.4.2 changes must preserve scientific traceability, the repository data
boundary and cross-platform reproducibility. Contributions are accepted under the
repository's [MIT Licence](LICENSE).

## Before changing code

1. Read the [contributor workflow](docs/development/CONTRIBUTOR_WORKFLOW.md).
2. Read the [validation protocol](validation/validation_protocol.md) for scientific or acceptance-criteria changes.
3. Confirm that the work uses only synthetic, non-clinical fixtures.
4. Create a branch that follows the enforced naming and base-branch policy.
5. Read the current [validation status](docs/science/VALIDATION_STATUS.md) before changing a scientific or clinical claim.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[test,quality]'
```

On Windows, activate the environment with `.venv\Scripts\activate`.

## Required verification

```bash
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
python -m pytest -q
```

Pull requests must state the scientific impact, verification performed, schema or parameter changes, invalidation behaviour, and confirmation that no patient or private operational data is included.

Documentation-only changes must identify the ASCEND version and evidence boundary
they describe. Do not rewrite historical release records as current evidence.
Correct a historical error with a dated note or a current superseding document,
and retain the original release identity where it is needed for provenance.

New or revised user-facing documentation must use Australian/British English,
define abbreviations on first use, state units and coordinate conventions where
relevant, and distinguish computational verification, external benchmarking and
clinical validation. Do not infer scientific references, validation claims or
clinical applicability from implementation names.

## Data boundary

Never commit DICOM, identifiers, UIDs from clinical data, case directories, screenshots, logs, exports, masks, arrays, meshes, credentials, or machine-specific paths. A sensitive-data removal from the latest commit is insufficient if it entered Git history; purge the history and rotate affected credentials before publication.

## Review and support

Use public issues only for synthetic, non-identifiable defects, validation
discrepancies and support questions. Follow [SUPPORT.md](SUPPORT.md) for routing.
Security vulnerabilities and possible data exposure use the private process in
[SECURITY.md](SECURITY.md).

A contribution must not describe ASCEND as clinically validated or suitable for
clinical decision-making unless the repository contains the supporting evidence
and the claim has undergone explicit scientific review.
