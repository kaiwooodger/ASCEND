"""Check navigation, linked documentation and current release pointers."""

import re
import tomllib
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import markdown
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def destinations(items: list) -> Iterator[str]:
    """Flatten the labelled sections and links in the site navigation."""
    for item in items:
        for target in item.values():
            if isinstance(target, list):
                yield from destinations(target)
            else:
                yield target


def check_links(entries: list[str]) -> int:
    """Require every guide and historical record to be reachable from the menu."""
    pending = [DOCS / entry for entry in entries if not urlsplit(entry).scheme]
    visited = set()
    while pending:
        page = pending.pop()
        if page in visited:
            continue
        if not page.is_file() or not page.is_relative_to(DOCS):
            raise SystemExit(f"Invalid documentation target: {page}")
        visited.add(page)
        html = markdown.markdown(page.read_text(encoding="utf-8"), extensions=["fenced_code", "tables"])
        for anchor in BeautifulSoup(html, "html.parser").select("a[href]"):
            link = urlsplit(anchor["href"])
            if not link.scheme and not link.netloc and link.path.endswith(".md"):
                pending.append((page.parent / link.path).resolve())
    missing = set(DOCS.rglob("*.md")) - visited
    if missing:
        raise SystemExit(f"Unreachable documentation: {sorted(missing)}")
    return len(visited)


def main() -> None:
    """Check discoverability without listing every document in the sidebar."""
    config = yaml.safe_load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    entries = list(destinations(config["nav"]))
    if len(set(entries)) != len(entries):
        raise SystemExit("Duplicate navigation destinations")
    count = check_links(entries)
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if f"releases/RELEASE_{version}.md" not in entries:
        raise SystemExit(f"Update the current release in mkdocs.yml for ASCEND {version}")
    for path, marker in {
        ROOT / "README.md": f"# ASCEND {version}\n",
        DOCS / "getting-started/REVIEWER_GUIDE.md": f"# ASCEND {version} reviewer guide",
        DOCS / "releases/HISTORICAL_RECORDS.md": f"RELEASE_{version}.md",
    }.items():
        if marker not in path.read_text(encoding="utf-8"):
            raise SystemExit(f"Update {path.name} for ASCEND {version}")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    if not re.search(rf"^## {re.escape(version)}$", changelog, re.MULTILINE):
        raise SystemExit(f"Missing changelog heading for ASCEND {version}")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if f"(CHANGELOG.md#{version.replace('.', '')})" not in readme:
        raise SystemExit(f"Update the README changelog link for ASCEND {version}")
    print(f"Verified {len(entries)} navigation entries and {count} pages for ASCEND {version}")


if __name__ == "__main__":
    main()
