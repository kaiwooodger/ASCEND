# ASCEND 2.4.2 release record

Release date: 20 October 2026

## Identity

- Package version: `2.4.2`
- Release branch: `release/ascend-2-4-2`
- Release tag: [v2.4.2-retrospective](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.2-retrospective)
- Tagged commit: `5b73178ab59de17808d5e5f258191ce3e858d88d`
- Retrospective publication: 3 December 2026
- Supported Python: 3.11 and 3.12
- Licence: MIT

ASCEND 2.4.2 is the current package and documentation identity. The tagged commit
is the immutable release identity; the branch name is not. The GitHub release
contains the wheel, source archive and SHA-256 checksums.

## Release scope

ASCEND 2.4.2 adds ROI-scoped coverage validation for managed auxiliary cERT dose and incremental LRT biological comparison records. It preserves the separately validated LRT source, auxiliary cERT source, fraction histories, physical-dose evidence, and model provenance.

The release also separates Qt teardown from non-GUI validation jobs and deterministically shards Windows GUI tests to retain complete portability coverage within hosted-runner limits.

## Verification boundary

- Modules 1 and 2 retain the validated physical workflow scope recorded in the validation evidence.
- Module 3 and biological RTSTRUCT export are computationally verified research functions and are not clinically validated outcome models.
- ROI-scoped auxiliary coverage does not authorise registration, deformation, or extrapolation beyond the validated source grid.
- All retrospective outputs require version, commit, configuration hash, and parameter-set identifiers.

Read [VALIDATION_STATUS.md](../science/VALIDATION_STATUS.md) for the current evidence boundary and [CHANGELOG.md](https://github.com/kaiwooodger/ASCEND/blob/main/CHANGELOG.md) for the complete change history.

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

The [GitHub release workflow](https://github.com/kaiwooodger/ASCEND/actions/runs/47013815808) passed. It repeated verification, validated the wheel outside the checkout, created SHA-256 checksums, and published the wheel and source archive. The [main branch CI matrix](https://github.com/kaiwooodger/ASCEND/actions/runs/47012253071) also passed before tagging.

## Open-source terms

ASCEND 2.4.2 is distributed under the [MIT Licence](https://github.com/kaiwooodger/ASCEND/blob/main/LICENSE). The licence
permits use, copying, modification and redistribution subject to preservation of
the copyright and permission notice. Scientific applicability restrictions,
validation status and clinical-use limitations describe the evidence boundary;
they do not replace or narrow the software licence.
