"""Link repository-root files from documentation pages to their GitHub source."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote


ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SOURCE = "https://github.com/kaiwooodger/ASCEND/blob/main/"
LINK = re.compile(r"\]\(([^)#]+)(#[^)]+)?\)")


def on_page_markdown(markdown: str, page, config, files) -> str:
    """Rewrite links that MkDocs cannot serve from its docs directory."""
    source = DOCS / page.file.src_path

    def rewrite(match: re.Match[str]) -> str:
        """Map links outside the site tree to their tracked GitHub file."""
        target, fragment = match.group(1), match.group(2) or ""
        if ":" in target or target.startswith(("/", "#")):
            return match.group(0)
        resolved = (source.parent / target).resolve()
        if not resolved.is_file() or ROOT not in resolved.parents:
            return match.group(0)
        if DOCS not in resolved.parents or resolved == DOCS / "README.md":
            return f"]({SOURCE}{quote(resolved.relative_to(ROOT).as_posix())}{fragment})"
        return match.group(0)

    return LINK.sub(rewrite, markdown)
