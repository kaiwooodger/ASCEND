# JOSS readiness assessment

ASCEND is not certified ready for submission by this refactor. The assessment
records available repository evidence and unresolved requirements; editorial
eligibility and acceptance remain decisions for JOSS.

The current [JOSS submission guidance](https://joss.readthedocs.io/en/latest/submitting.html)
requires an open-source research package, a repository-hosted paper and evidence
of sustained public development and research use. It specifies more than six
months of public history and disclosure of AI tools, scope and human review.
These requirements were checked on 29 November 2026. They are not established
by a passing test suite.

| Area | Observed evidence | Remaining requirement |
|---|---|---|
| Research purpose | DICOM/LRT physical and research-radiobiology workflows, methods guides | Author-supported research-use and comparative-need evidence |
| Licence consistency | `LICENSE` contains MIT text | README and `pyproject.toml` still declare proprietary terms; author resolution required |
| Installation | Source/wheel builds and isolated macOS GUI/science smoke passed | Latest branch's Linux/Windows and minimum-Python CI execution |
| Verification | Frozen hashes, synthetic exact comparisons, 404 passing tests and formal CLI results | Unexecuted CI and remaining external-validation evidence |
| Architecture | Shared interfaces, reduced private imports, removed static cycle | Scientific-service complexity and type debt remain |
| Documentation | Installation/workflow/methods guides, current audit and reproducibility commands | 707 undocumented public interfaces, private-contract and prose-adequacy review |
| Contribution pathways | Contribution guide, issue forms and PR workflows exist | Evidence of sustained public use, feedback and maintenance not assessed here |
| Paper and references | Existing scientific methods references and citation metadata | No `paper.md` identified; publication-specific paper/bibliography and author metadata require preparation |
| Archive and release | Existing version identity retained | No new release, archival DOI or submission was created by this task |
| AI disclosure | Detailed assistance record supplied | Human authors have not yet confirmed review or responsibility for all assisted outputs |

The [JOSS review criteria](https://joss.readthedocs.io/en/latest/review_criteria.html)
cover installation, usable documentation, verification, licensing and research
significance. The repository has relevant engineering evidence, but documented
limitations prevent treating those criteria as satisfied. In particular, the
licence declarations are inconsistent and current platform checks did not run.
No licence text or intellectual-property statement was changed to resolve the
conflict automatically.

Computational verification, independent external benchmarking and clinical
validation remain distinct. No biological clinical-outcome claim follows from
refactoring or from exact agreement with ASCEND's own synthetic baseline.

The [AI assistance record](AI_ASSISTANCE_RECORD.md) describes the implemented
work. It is an input to an author-reviewed disclosure, not a statement that
human review has already happened. The current submission policy also restricts
AI-authored author/editor/reviewer conversation; this task has not contacted JOSS
or generated communications for an active review.
