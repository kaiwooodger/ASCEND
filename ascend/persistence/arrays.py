"""Stable, dtype-preserving NPZ encoding for stored scientific arrays.

Layer 1's dose/mask writer intentionally remains separate: it applies different
dtype coercion and atomic-replacement semantics. This writer preserves its
existing member order, ZIP metadata and streamed staging behaviour.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
from numpy.typing import NDArray


def write_deterministic_npz(path: Path, arrays: dict[str, NDArray]) -> None:
    """Write arrays to path with stable sorted NPY members and unchanged dtypes.

    The parent directory must exist. Keys are internal member names, not user
    paths. Each array is staged beside the archive and streamed in 1 MiB chunks;
    encoded volumes are never read back into RAM. Temporary members are removed
    on failure. The caller owns atomic directory publication and concurrency:
    this function writes directly to path and must not share a staging directory
    concurrently for identical keys. NumPy/I/O errors propagate unchanged.
    """
    with ZipFile(path, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for key in sorted(arrays):
            temporary = path.parent / f".{key}.npy"
            try:
                np.save(temporary, np.asarray(arrays[key]), allow_pickle=False)
                info = ZipInfo(f"{key}.npy", date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                info.external_attr = 0o600 << 16
                with temporary.open("rb") as reader, archive.open(info, "w") as writer:
                    shutil.copyfileobj(reader, writer, length=1024 * 1024)
            finally:
                temporary.unlink(missing_ok=True)

