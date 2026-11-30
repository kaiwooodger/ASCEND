# ASCEND 2.4.2 release record

Release date: 20 October 2026

## Identity

- Package version: `2.4.2`
- Release branch: `release/ascend-2-4-2`
- Intended release tag: `v2.4.2-retrospective` (not yet published)
- Supported Python: 3.11 and 3.12
- Licence: MIT

ASCEND 2.4.2 is the current package and documentation identity. The corresponding
GitHub release tag has not been published. The tag is created only after the
release branch is merged, required checks pass, and the working tree is clean.
Before tag publication, use the exact 40-character commit as the immutable
identity. Do not treat a branch name as a frozen release identifier.

## Release scope

ASCEND 2.4.2 adds ROI-scoped coverage validation for managed auxiliary cERT dose and incremental LRT biological comparison records. It preserves the separately validated LRT source, auxiliary cERT source, fraction histories, physical-dose evidence, and model provenance.

The release also separates Qt teardown from non-GUI validation jobs and deterministically shards Windows GUI tests to retain complete portability coverage within hosted-runner limits.

## Verification boundary

- Modules 1 and 2 retain the validated physical workflow scope recorded in the validation evidence.
- Module 3 and biological RTSTRUCT export are computationally verified research functions and are not clinically validated outcome models.
- ROI-scoped auxiliary coverage does not authorise registration, deformation, or extrapolation beyond the validated source grid.
- All retrospective outputs require version, commit, configuration hash, and parameter-set identifiers.

Read [VALIDATION_STATUS.md](VALIDATION_STATUS.md) for the current evidence boundary and [CHANGELOG.md](https://github.com/kaiwooodger/ASCEND/blob/main/CHANGELOG.md) for the complete change history.

## Build and verify

```bash
python -m pip install -e '.[test,quality]'
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/validation/provenance.py
python -m pytest -q
python -m build
```

The GitHub release workflow repeats verification, validates the wheel outside the checkout, creates SHA-256 checksums, and publishes the wheel and source archive. The release remains pending while required GitHub jobs cannot execute; local verification is recorded separately and does not replace the hosted platform matrix.

## Open-source terms

ASCEND 2.4.2 is distributed under the [MIT Licence](https://github.com/kaiwooodger/ASCEND/blob/main/LICENSE). The licence
permits use, copying, modification and redistribution subject to preservation of
the copyright and permission notice. Scientific applicability restrictions,
validation status and clinical-use limitations describe the evidence boundary;
they do not replace or narrow the software licence.
