"""Choose the CI workload from the entire change, including both sides of renames."""

import json
import os
from pathlib import Path
import subprocess


def category(path):
    if path.startswith("docs/refactoring/evidence/"):
        return "science"
    if (path.startswith("docs/") and path.endswith((".md", ".png", ".svg", ".mmd", ".pdf", ".js", ".css", ".tex", ".bib"))
            or path.endswith(".md") and ("/" not in path or path.startswith("validation/"))
            or path in {"mkdocs.yml", "requirements-docs.txt", "tools/check_documentation.py",
                        "tools/build_documentation_pdfs.py", ".github/workflows/documentation.yml"}):
        return "docs"
    if path.startswith(("ascend/gui/", "ascend/web/", "ascend/reporting/", "packaging/windows/")):
        return "interface"
    if path.startswith(("ascend/", "tests/", "configs/", "validation/", "benchmarks/")):
        return "science"
    return "unknown"


def plan(paths, development=False):
    kinds = {category(path) for path in paths}
    docs = "docs" in kinds or "pyproject.toml" in paths or any(p.startswith("docs/") for p in paths)
    if kinds == {"docs"}:
        return "docs", True
    if docs or kinds not in ({"interface"}, {"science"}):
        # Unknown, mixed or unavailable input must never reduce test coverage.
        return "full", docs or not paths
    if development:
        return "quick", False
    return ("platform" if kinds == {"interface"} else "full"), False


def changed_paths(event, sha):
    if "pull_request" in event:
        pr = event["pull_request"]
        revisions = [pr["base"]["sha"] + "..." + pr["head"]["sha"]]
    elif event["before"] == "0" * 40:
        revisions = ["origin/" + event["repository"]["default_branch"] + "..." + sha]
    else:
        revisions = [event["before"], sha]
    data = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", *revisions, "--"])
    return [os.fsdecode(path) for path in data.split(b"\0") if path]


def open_pr(repository, branch, sha):
    # Only suppress a push for the exact same head in this repository.
    owner = repository.split("/")[0]
    output = subprocess.check_output([
        "gh", "api", "--method", "GET", f"repos/{repository}/pulls",
        "-f", "state=open", "-f", f"head={owner}:{branch}", "--jq", ".[].head.sha",
    ], text=True)
    return sha in output.splitlines()


def select():
    ref, sha = os.environ["GITHUB_REF"], os.environ["GITHUB_SHA"]
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    if ref.startswith("refs/tags/") or os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch":
        # Tag publication builds and verifies its own PDF bundle.
        return "full", False
    development = os.environ["GITHUB_EVENT_NAME"] == "push" and ref != "refs/heads/main"
    try:
        if development and open_pr(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REF_NAME"], sha):
            return "duplicate", False
        return plan(changed_paths(event, sha), development)
    except (KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f"Cannot establish change scope ({error}). Running all checks.")
        return "full", True


if __name__ == "__main__":
    mode, docs = select()
    print(f"Selected {mode}, documentation={docs}")
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"mode={mode}", file=output)
        print(f"docs={str(docs).lower()}", file=output)
