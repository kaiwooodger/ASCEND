"""Decode stored native-dose geometry at the DICOM/service boundary.

This is a representation adapter, not geometry validation or resampling. Callers
must retain the upstream validation and artifact-hash checks before using it.
"""
from __future__ import annotations

from typing import Any, TypedDict

import numpy as np
from numpy.typing import NDArray


class NativeGeometry(TypedDict):
    """Native grid in patient LPS mm; array indices retain (frame, row, column).

    Direction vectors are dimensionless. Spacing contains row/column mm and
    offsets retain native frame order; shape is the original dose-array shape.
    Arrays may share storage with input arrays and must be treated as read-only.
    """
    origin: NDArray[np.float64]
    row_direction: NDArray[np.float64]
    column_direction: NDArray[np.float64]
    normal: NDArray[np.float64]
    offsets: NDArray[np.float64]
    spacing: NDArray[np.float64]
    shape: tuple[int, ...]


def decode_native_geometry(value: dict[str, Any]) -> NativeGeometry:
    """Convert a stored geometry mapping without sorting, normalising or copying fields.

    Parameters
    ----------
    value : dict
        Validated geometry with long direction keys or legacy row_dir/col_dir.
        Long keys take precedence, including when explicitly set to None.

    Returns
    -------
    NativeGeometry
        Float64 arrays and the unchanged shape tuple; no new validation gates.

    Raises
    ------
    KeyError, TypeError, ValueError
        Propagated from missing fields or the original NumPy conversion.
    """
    return {
        "origin": np.asarray(value["origin"], dtype=float),
        "row_direction": np.asarray(value.get("row_direction", value.get("row_dir")), dtype=float),
        "column_direction": np.asarray(value.get("column_direction", value.get("col_dir")), dtype=float),
        "normal": np.asarray(value["normal"], dtype=float),
        "offsets": np.asarray(value["offsets"], dtype=float),
        "spacing": np.asarray(value["spacing"], dtype=float),
        "shape": tuple(value["shape"]),
    }

