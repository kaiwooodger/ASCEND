"""Atomic storage and recovery for the portable ASCEND case manifest."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any


class CaseRepository:
    """Persist a case manifest without exposing partially written JSON."""

    filename = "ascend_case.json"

    @classmethod
    def validate(cls, data: Any) -> dict[str, Any]:
        """Reject malformed manifests before the application reconstructs records."""
        if not isinstance(data, dict) or not isinstance(data.get("case_root"), str):
            raise ValueError("Invalid ASCEND case manifest: case_root is required")
        for name in ("layer1", "layer2_1", "layer2_2", "layer3_1", "layer3_2"):
            if not isinstance(data.get(name), dict) or data[name].get("layer") != name:
                raise ValueError(f"Invalid ASCEND case manifest: {name} record is required")
        return data

    def save(self, root: Path, data: dict[str, Any]) -> Path:
        """Replace the manifest atomically, retaining the prior valid version."""
        self.validate(data)
        root.mkdir(parents=True, exist_ok=True)
        destination = root / self.filename
        backup = root / f"{self.filename}.bak"
        payload = json.dumps(data, indent=2).encode("utf-8")
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(prefix=".ascend_case.", suffix=".tmp", dir=root, delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            if destination.exists():
                self.validate(json.loads(destination.read_text(encoding="utf-8")))
                with tempfile.NamedTemporaryFile(prefix=".ascend_case_backup.", dir=root, delete=False) as handle:
                    backup_temporary = Path(handle.name)
                    try:
                        with destination.open("rb") as source:
                            shutil.copyfileobj(source, handle)
                        handle.flush()
                        os.fsync(handle.fileno())
                    except BaseException:
                        backup_temporary.unlink(missing_ok=True)
                        raise
                os.replace(backup_temporary, backup)
            os.replace(temporary, destination)
            temporary = None
            return destination
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def load(self, path: Path) -> dict[str, Any]:
        """Read the primary manifest, falling back to a valid prior version."""
        try:
            return self.validate(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError, KeyError):
            backup = path.with_name(f"{path.name}.bak")
            if not backup.is_file():
                raise
            return self.validate(json.loads(backup.read_text(encoding="utf-8")))
