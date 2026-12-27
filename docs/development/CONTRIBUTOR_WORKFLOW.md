# Contributing to ASCEND

Applies to ASCEND 2.4.4 and subsequent changes until superseded by a reviewed
policy update. Contributions are made under the repository's MIT Licence.

## Branch naming

Use this format:

```text
<type>/<kebab-case-description>
```

Allowed types are `feature`, `fix`, `docs`, `chore`, `refactor`, `test`, `release`, and `hotfix`.

Accepted examples:

- `feature/layer31-benchmark-refresh`
- `hotfix/validation-schema-regression`

Rejected examples:

- `Feature/layer31-benchmark-refresh`
- `bugfix_layer31`
- `feat/layer31-benchmark-refresh`

Descriptions must be lowercase and hyphen-separated. Underscores, dots, spaces, uppercase variants, and prefix aliases are rejected by CI.

## Source and base branches

- Pull requests into `main` must originate from `release/*` or `hotfix/*`.
- `release/*` and `hotfix/*` branches must target `main`.
- Pull requests into a non-`main` branch may use any valid branch type.

The `Branch naming policy` and `PR source/base branch policy` checks enforce these rules.

## Change boundaries

- Keep scientific kernels separate from GUI, controller, reporting, and persistence adapters.
- Do not edit frozen scientific snapshots unless the change explicitly creates a new validated version and updates its integrity contract.
- Record schema, configuration, parameter-set, acceptance-criteria, and cache-invalidation effects.
- Add deterministic tests for every behavioural change.
- Use only synthetic, non-clinical fixtures.
- Never commit DICOM, patient identifiers, clinical UIDs, screenshots, logs, exports, masks, dose arrays, meshes, credentials, or machine-specific paths.

## Local verification

Install development dependencies:

```bash
python -m pip install -e '.[test,quality]'
```

Run the checks that match CI:

```bash
python -m pip check
python -m compileall -q ascend tests tools
python tools/audit_repository_boundary.py
ruff check ascend tests tools
mypy ascend/models/status.py ascend/treatment/models.py ascend/core/provenance.py ascend/core/hashing.py ascend/core/dvh_contracts.py
python tools/check_architecture.py
python -m pytest -q
```

## Pull requests

Each pull request must identify:

- the bounded change and affected modules;
- scientific and clinical-scope impact;
- verification performed;
- schema, configuration, or parameter-set changes;
- expected invalidation behaviour;
- release-note or documentation changes; and
- confirmation that the repository data boundary remains intact.

Documentation changes must identify the version and evidence boundary they
describe. Reviewer-facing changes must update the documentation index and avoid
presenting historical test counts or external evidence as current verification.
Licence, citation, release and package metadata must remain mutually consistent.

Required checks and review controls are listed in [GITHUB_REPOSITORY_SETTINGS.md](GITHUB_REPOSITORY_SETTINGS.md).

Usage questions, public defects and private security reports follow
[SUPPORT.md](https://github.com/kaiwooodger/ASCEND/blob/main/SUPPORT.md).

## Build the documentation

From the repository root in a Python virtual environment, run the same checks as the documentation workflow.

```bash
python -m pip install -r requirements-docs.txt
python tools/build_documentation_pdfs.py
python tools/build_documentation_pdfs.py --check
python tools/check_documentation.py
zensical build --strict
```

Commit the Markdown sources and regenerated catalogues in `docs/PDF_DOWNLOADS.md`
and `docs/records/`. CI generates the PDFs. Link supporting pages from their
workflow and dated reports from the [historical archive](../releases/HISTORICAL_RECORDS.md).
Keep the [AI assistance disclosure](../refactoring/AI_ASSISTANCE_RECORD.md) available to reviewers.
