"""Stable byte and JSON encodings for ASCEND evidence records."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np


def byte_hash(data: bytes | np.ndarray) -> str:
    """Hash bytes exactly as supplied, without coercing dtype or byte order."""
    return sha256(data.data if isinstance(data, np.ndarray) else data).hexdigest()


def canonical_hash(value: Any) -> str:
    """Hash sorted, compact JSON using the original string fallback."""
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    return byte_hash(encoded)


def file_hash(path: str | Path) -> str:
    """Stream the file so large dose archives need no second in-memory copy."""
    digest = sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def float32_hash(*arrays: np.ndarray, prefix: bytes = b"") -> str:
    """Hash C-order dose arrays in sequence, optionally preceded by basis metadata."""
    digest = sha256(prefix)
    for array in arrays:
        view = memoryview(np.ascontiguousarray(array, dtype=np.float32).reshape(-1)).cast("B")
        for start in range(0, len(view), 8 * 1024 * 1024):
            digest.update(view[start:start + 8 * 1024 * 1024])
    return digest.hexdigest()
