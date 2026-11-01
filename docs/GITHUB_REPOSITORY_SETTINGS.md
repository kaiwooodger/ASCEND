# Public repository settings

Repository files cannot enforce every GitHub setting. Apply these controls before changing visibility to public.

## Visibility and security

- Set repository visibility to public only after the publication audit and full CI suite pass.
- Set `main` as the default branch.
- Enable private vulnerability reporting, secret scanning, push protection, Dependabot alerts, and dependency graph updates.
- Keep GitHub Pages disabled unless a separately reviewed documentation deployment is added.
- Set default workflow-token permissions to read-only and grant write access only in the release workflow.
- Require approval before workflows from first-time external contributors run.
- Review and remove obsolete remote branches before publication. Retain only branches needed for active development or release provenance.

## Main branch ruleset

Create a branch ruleset targeting `main` with:

- a required pull request;
- one approval;
- stale approval dismissal after new commits;
- Code Owner review;
- conversation resolution;
- an up-to-date branch before merge;
- force-push and deletion blocking; and
- no bypass except a documented emergency administrator path.

Require these status checks:

- `ASCEND cross-platform portability gate`
- `Branch naming policy`
- `PR source/base branch policy`
- `Layer 1 formal validation`
- `Layer 2.1 validation`
- `Layer 2.2 validation`
- `Layer 3.1 validation`
- `Layer 3.1D TCP validation`
- `Export schema`
- `Provenance tests`
- `Synthetic formal-validation commands`

`ASCEND cross-platform portability gate` is the stable aggregate check. It covers static quality, dependency and source security, minimum Python compatibility, Ubuntu/Windows/macOS execution, numerical equivalence, and isolated package validation.

## Public issues

Keep blank issues disabled. Use the repository issue forms and reject identifiable clinical evidence. Security vulnerabilities and data exposure reports use private vulnerability reporting.

Synchronise the labels in `.github/labels.yml`.

## ASCEND 2.4.2 release

After the release branch is merged and required checks pass on `main`, create the signed immutable tag:

```bash
git tag -s v2.4.2-retrospective -m "ASCEND 2.4.2 ROI-scoped cERT coverage and incremental LRT comparison"
git push origin v2.4.2-retrospective
```

The release workflow rejects a tag that does not match the package version, repeats verification, builds the wheel and source archive, verifies the wheel outside the checkout, creates SHA-256 checksums, and publishes the public GitHub release.

Every retrospective result must record:

```text
ascend_version: 2.4.2
git_commit: <40-character SHA>
configuration_hash: <SHA-256>
parameter_set_ids: [<versioned IDs>]
```

The cohort must remain on the frozen tag. Any correction requires a separate branch, pull request, validation cycle, and release tag.
