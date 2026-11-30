# JOSS readiness assessment

ASCEND 2.4.2 is available for independent technical review but is not yet ready
for JOSS submission. This assessment records repository evidence and unresolved
requirements as at 30 November 2026. Editorial eligibility and acceptance remain
decisions for JOSS.

The current [JOSS submission guidance](https://joss.readthedocs.io/en/latest/submitting.html)
requires an open-source research package, a repository-hosted paper, demonstrated
research significance and sustained public development. The
[review criteria](https://joss.readthedocs.io/en/latest/review_criteria.html)
also cover installation, examples, API documentation, tests, community pathways,
software design, related work, research impact and AI disclosure.

## Current evidence

| Area | Repository evidence | Status and remaining work |
|---|---|---|
| Open-source licence | Complete MIT Licence; `pyproject.toml`, `CITATION.cff`, README and release guidance declare MIT | Requirement addressed; retain notices in redistributed copies |
| Research purpose | DICOM-RT validation, lattice-radiotherapy dosimetry and gated research-radiobiology workflow | Statement of need is documented; author must support significance and related-work claims with citations |
| Installation | Standard Python build, editable/deployed installation instructions, isolated wheel and source-distribution smoke evidence | Hosted Linux/Windows/minimum-Python execution remains blocked by the account state |
| Objective verification | Frozen hashes, synthetic formal commands, exact refactoring comparison and 404-test local record | Bounded computational evidence; no extension of external or clinical validation |
| Architecture | Stable controller facade, explicit shared boundaries, reduced private imports and removed detected static cycle | High-complexity scientific orchestration and whole-package typing debt remain |
| Documentation | README, reviewer guide, workflows, methods, validation boundary, contribution and support routes | API audit still identifies 707 undocumented public definitions plus substantive private-contract review |
| Release identity | Package, source and documentation identify version 2.4.2 | `v2.4.2-retrospective`, immutable archive and DOI are absent |
| Public development | Public repository, issues, pull requests and earlier tags exist | Repository created 24 August 2026; current six-month pre-review history requirement is not yet met |
| Paper | Repository-root `paper.md`, `paper.bib` and an architecture figure now form a concise draft with related work, design rationale, usage and a bounded impact statement | Authors must verify authorship, affiliations, funding, conflicts of interest, research-use evidence and final text; the draft is not approved for submission |
| AI disclosure | Manuscript and assistance record identify tools, work performed and verification scope | Human authors must review and validate assisted outputs and confirm core design decisions before the submission disclosure is complete |

## Submission blockers

1. Restore GitHub-hosted execution and obtain passing required checks on the
   exact submission commit. Current jobs fail before starting because the account
   is locked for a billing issue.
2. Retain active public development until the repository meets the JOSS public
   history requirement. Commit concentration, external engagement and research
   use remain editorial evidence rather than documentation assertions.
3. Complete or explicitly scope the API documentation expected for independent
   review. The current audit must remain visible until that work is verified.
4. Complete author review of `paper.md`, especially co-authorship and affiliation
   details, research-impact evidence, funding and conflict declarations, and the
   AI disclosure's required human-review statement. Existing synthetic and
   historical comparison evidence does not establish independent adoption.
5. Publish a verified 2.4.2 tag only after the exact tag commit passes the release
   gates, then create an immutable archive and DOI at the appropriate JOSS stage.

## Scientific interpretation boundary

Computational verification, independent external benchmarking and clinical
validation remain distinct. Exact agreement with ASCEND's own synthetic baseline
does not establish biological correctness for clinical cases or validate patient
outcome prediction. Current evidence and unresolved external requirements are
recorded in [VALIDATION_STATUS.md](../VALIDATION_STATUS.md).

## Reviewer pathway

The [ASCEND 2.4.2 reviewer guide](../JOSS_REVIEWER_GUIDE.md) provides installation,
synthetic verification, architecture and evidence-navigation steps. The
[manuscript draft](https://github.com/kaiwooodger/ASCEND/blob/main/paper.md) is present with its [bibliography](https://github.com/kaiwooodger/ASCEND/blob/main/paper.bib)
and [figure](../figures/ascend-developer-architecture-joss.png). The
[AI assistance record](AI_ASSISTANCE_RECORD.md) is an input to an author-reviewed
disclosure; it does not assert that human review has already occurred. AI must not
be used to author substantive communication with JOSS editors or reviewers except
where current JOSS policy expressly permits it.
