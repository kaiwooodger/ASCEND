"""Check navigation and current release pointers independently of site rendering."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    """Require navigation coverage and a consistent version on review entry pages."""
    config = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    nav = config.split("\nnav:\n", 1)[1].split("\nplugins:", 1)[0]
    entries = re.findall(r":\s+([^\s]+\.md)$", nav, re.MULTILINE)
    docs = ROOT / "docs"
    pages = {p.relative_to(docs).as_posix() for p in docs.rglob("*.md")}
    if pages != set(entries) or len(entries) != len(pages):
        raise SystemExit(f"Missing, duplicate or stale navigation entries: {sorted(pages ^ set(entries))}")
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    for path, marker in {
        ROOT / "README.md": f"# ASCEND {version}\n",
        docs / "index.md": f"current package version is {version}.",
        docs / "getting-started/REVIEWER_GUIDE.md": f"# ASCEND {version} reviewer guide",
        docs / "releases/HISTORICAL_RECORDS.md": f"RELEASE_{version}.md",
        ROOT / "mkdocs.yml": f'"Current release": releases/RELEASE_{version}.md',
    }.items():
        if marker not in path.read_text(encoding="utf-8"):
            raise SystemExit(f"Update {path.name} for ASCEND {version}")
    print(f"Verified {len(pages)} pages for ASCEND {version}")


if __name__ == "__main__":
    main()
