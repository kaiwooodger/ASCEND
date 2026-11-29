"""Verify explicit physical-dose interpolation, support limits and target geometry.

Synthetic grids test bounded interpolation and rejection paths; they provide no
evidence for registration or clinical dose equivalence."""

from __future__ import annotations

import numpy as np

from ascend.dicom.dose_resampling import resample_physical_dose_to_primary


def _geometry(origin_z: float, offsets: list[float]) -> dict:
    return {
        "frame_of_reference_uid": "1.2.3.4",
        "origin": [0.0, 0.0, origin_z],
        "row_dir": [1.0, 0.0, 0.0],
        "col_dir": [0.0, 1.0, 0.0],
        "normal": [0.0, 0.0, 1.0],
        "spacing": [1.0, 1.0],
        "spacing_zyx_mm": [1.0, 1.0, 1.0],
        "offsets": offsets,
        "shape": [3, 3, 3],
    }


def test_descending_source_frames_preserve_physical_slice_order(tmp_path) -> None:
    source = np.empty((3, 3, 3), dtype=np.float32)
    source[:] = np.asarray([3.0, 2.0, 1.0])[:, None, None]
    target, qa = resample_physical_dose_to_primary(
        source,
        _geometry(2.0, [0.0, -1.0, -2.0]),
        _geometry(0.0, [0.0, 1.0, 2.0]),
        tmp_path / "resampled.npy",
    )
    assert np.allclose(target[:, 0, 0], [1.0, 2.0, 3.0])
    assert qa["extrapolated_target_voxels"] == 0
    target._mmap.close()
