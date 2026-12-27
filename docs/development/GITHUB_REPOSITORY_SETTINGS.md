# Public repository settings

ASCEND is a public repository. Repository files cannot enforce every GitHub
setting, so maintainers must verify these controls in GitHub before relying on
them for release or publication evidence.

## Visibility and security

- Keep repository visibility public for external review, issue reporting and pull requests.
- Set `main` as the default branch.
- Enable private vulnerability reporting, secret scanning, push protection, Dependabot alerts, and dependency graph updates.
- Set GitHub Pages publishing source to GitHub Actions after the documentation
  deployment workflow has been reviewed and merged. Restrict deployment to
  `main` through the `github-pages` environment.
- Set default workflow-token permissions to read-only and grant write access only in the release workflow.
- Require approval before workflows from first-time external contributors run.
- Review and remove obsolete remote branches periodically. Retain branches needed for active development or release provenance; a merged branch is not an immutable release.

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

The portability gate checks the work selected for the pull request. It rejects
failed or cancelled jobs and unexpected skips. The former layer, export,
provenance and synthetic checks run as named steps in the scientific validation
job. Require the aggregate status instead of individual step names. The
development push status cannot satisfy the pull request gate.

Tagged releases require all three operating systems, both Python versions,
numerical equivalence, formal validation, security checks, package and installer
verification. Publication also checks the tag, live phantom and documentation.

## Public issues

Keep blank issues disabled. Use the repository issue forms and reject identifiable clinical evidence. Security vulnerabilities and data exposure reports use private vulnerability reporting.

Maintain issue labels for bugs, validation discrepancies, documentation and
security triage. Repository labels are GitHub settings and are not asserted by a
non-existent local label manifest.

## ASCEND 2.4.2 release

The [v2.4.2-retrospective tag](https://github.com/kaiwooodger/ASCEND/releases/tag/v2.4.2-retrospective)
points to `5b73178ab59de17808d5e5f258191ce3e858d88d`. The full main branch
matrix passed before the annotated tag was published.

The release workflow rejects a tag that does not match the package version, repeats verification, builds the wheel and source archive, verifies the wheel outside the checkout, creates SHA-256 checksums, and publishes the public GitHub release.

Every retrospective result must record:

```text
ascend_version: 2.4.2
git_commit: <40-character SHA>
configuration_hash: <SHA-256>
parameter_set_ids: [<versioned IDs>]
```

The cohort must remain on the frozen tag. Any correction requires a separate branch, pull request, validation cycle, and release tag.
