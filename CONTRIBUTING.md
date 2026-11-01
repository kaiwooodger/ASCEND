# Contributing to ASCEND

ASCEND changes must preserve scientific traceability, the repository data boundary, and cross-platform reproducibility.

## Before changing code

1. Read the [contributor workflow](docs/CONTRIBUTOR_WORKFLOW.md).
2. Read the [validation protocol](validation/validation_protocol.md) for scientific or acceptance-criteria changes.
3. Confirm that the work uses only synthetic, non-clinical fixtures.
4. Create a branch that follows the enforced naming and base-branch policy.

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

## Data boundary

Never commit DICOM, identifiers, UIDs from clinical data, case directories, screenshots, logs, exports, masks, arrays, meshes, credentials, or machine-specific paths. A sensitive-data removal from the latest commit is insufficient if it entered Git history; purge the history and rotate affected credentials before publication.
