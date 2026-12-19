"""File evidence held in memory without changing the stored manifest schema."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ascend.core.hashing import file_hash


@dataclass(frozen=True)
class ArtifactReference:
    """Pair a local path with the digest recorded by its producing run."""

    path: Path
    sha256: str | None

    def verified(self) -> bool:
        """Missing files fail verification before any attempt to read their bytes."""
        return self.path.is_file() and file_hash(self.path) == self.sha256


def write_json(path: Path, payload: Any) -> None:
    """Keep UTF-8, insertion order and whitespace stable for downstream hashes."""
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
