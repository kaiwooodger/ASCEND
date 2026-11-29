# AI assistance record

This record covers the architectural audit, bounded implementation and reports
prepared on 29 November 2026. It supports later author disclosure; it does not
assert that the author has reviewed or approved every assisted change.

## Tool identity and scope

The work used OpenAI Codex, identified by the execution environment as a
GPT-6-based coding agent. An immutable model build identifier was not exposed and
is not invented here. The agent used the shared local checkout, Python/Git and
analysis tools, the connected GitHub API and official JOSS documentation. No
subagents were used. Audit-tool and dependency versions are recorded alongside
the baseline evidence.

AI assistance included source inspection; AST/dependency/complexity analysis;
test execution and diagnosis; regression-test and audit-tool creation; GUI,
application, shared-interface and bounded scientific-service extraction; narrow
typing; CI/package changes; and drafting docstrings and technical reports.
The scientific method, equations and model assumptions were inherited from the
existing repository, not developed as new science in this task.

The mandatory writing-style skill was used before documentation work.
Connected-source searches did not provide suitable scientific prose references;
the supplied task and existing ASCEND documentation served as the fallback.
No unrelated personal writing, retrieved messages or private clinical data were
copied into the repository.

## Implementation record

The published commit sequence separates baseline/characterisation, GUI,
shared-dependency, application, scientific-stage, refresh and verification work.
`evidence/publication-map.json` maps local implementation commits to the GitHub
commits created through the connected API. The normal local Git credential was
invalid; publication used the authorised connection rather than exposing or
replacing a credential.

Git data API publication creates different commit identities. The final remote
tree `63b4c2813301f111d999a40733d7c4555a8fb69f` was checked against the local tree,
and exact scientific comparison was repeated from the fetched published commit
`61e63a7`. Commit metadata was not rewritten inside scientific outputs to make
comparisons pass. Local pre-publication history remains preserved separately.

All four frozen kernels, their integrity tests and acceptance criteria remain
unchanged. No clinical fixture, new model, changed tolerance, licence decision,
release or tag was introduced. PR #24 remains draft against the release branch;
no merge was performed.

## Verification and human review status

The agent ran the complete local suite, exact synthetic comparisons, formal CLI
checks, static gates and clean installed-package smoke checks. Those results are
recorded in the regression report. GitHub Actions did not execute because of an
account billing lock. Automated success is bounded evidence and is not an
independent scientific or human review.

Human review remains pending for the implementation, scientific rationale,
documentation accuracy, provenance handling, publication claims and licence
consistency. The author must establish their own review and core design decisions
before asserting those facts in a JOSS disclosure. This record cannot supply that
assertion on their behalf. The documentation inventory and final report retain
unfinished work rather than presenting AI-generated completeness claims.
