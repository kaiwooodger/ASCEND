"""Characterise persistence and Qt ownership before subsystem extraction.

The synthetic array encodes both C and Fortran ordering. Archive metadata and
uncompressed members are checked separately because zlib versions can differ
between platforms. GUI assertions exercise the existing window-owned widgets.
"""
from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pytest

from ascend.layer2.graph.service import _geometry
from ascend.layer3.lq.basis import _deterministic_npz


def test_geometry_adapter_preserves_alias_precedence_and_frame_order() -> None:
    """Keep native offsets and direction aliases; this adapter must not resample."""
    source = {"origin": [1, 2, 3], "row_dir": [1, 0, 0], "col_dir": [0, 1, 0],
              "row_direction": [-1, 0, 0], "normal": [0, 0, 1],
              "offsets": [4, 2, 0], "spacing": [2, 3], "shape": [3, 4, 5]}
    result = _geometry(source)
    assert result["shape"] == (3, 4, 5)
    np.testing.assert_array_equal(result["offsets"], [4, 2, 0])
    np.testing.assert_array_equal(result["row_direction"], [-1, 0, 0])
    np.testing.assert_array_equal(result["column_direction"], [0, 1, 0])
    assert all(value.dtype == np.float64 for key, value in result.items() if key != "shape")
    assert source["offsets"] == [4, 2, 0]
    with pytest.raises(KeyError, match="origin"):
        _geometry({})


def test_archive_preserves_dtype_order_members_and_cleanup(tmp_path: Path) -> None:
    """Protect deterministic bytes and streaming staging without coercing dose units."""
    arrays = {"z": np.asfortranarray(np.arange(24, dtype=np.float64).reshape(2, 3, 4)),
              "a": np.array([True, False]), "p": np.array([-0.0, 1.25], dtype=np.float32)}
    first, second = tmp_path / "first.npz", tmp_path / "second.npz"
    _deterministic_npz(first, arrays)
    _deterministic_npz(second, dict(reversed(list(arrays.items()))))
    assert first.read_bytes() == second.read_bytes()
    assert not list(tmp_path.glob(".*.npy"))
    with ZipFile(first) as archive:
        assert archive.namelist() == ["a.npy", "p.npy", "z.npy"]
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())
        assert all(info.external_attr == 0o600 << 16 for info in archive.infolist())
    with np.load(first, allow_pickle=False) as loaded:
        for name, value in arrays.items():
            assert loaded[name].dtype == value.dtype
            assert loaded[name].tobytes() == value.tobytes()
        assert loaded["z"].flags.f_contiguous


def test_archive_removes_staging_after_invalid_object_array(tmp_path: Path) -> None:
    """A rejected pickle-requiring member must not leave a temporary NPY file."""
    with pytest.raises(ValueError, match="Object arrays"):
        _deterministic_npz(tmp_path / "invalid.npz", {"invalid": np.array([object()])})
    assert not list(tmp_path.glob(".*.npy"))


def test_biology_page_ownership_tabs_and_signal_gates() -> None:
    """Retain tab order, window ownership and optional-model signal behaviour."""
    from PySide6.QtWidgets import QApplication
    from ascend.gui.main_window import MainWindow

    application = QApplication.instance() or QApplication([])
    window = MainWindow()
    try:
        assert [window.layer31_tabs.tabText(i) for i in range(window.layer31_tabs.count())] == [
            "1–9 Configure / run", "10–13 Map", "14 Whole-tumour SF / EUD",
            "15 Regional explanation", "16 Scenarios / therapeutic ratio",
            "Tumour control probability", "17 Provenance / export",
        ]
        assert window.layer32_context_tabs.count() == 5
        for control in window.layer32_parameter_controls:
            assert window.isAncestorOf(control)
            assert not control.isEnabled()
        window.layer32_enabled.setChecked(True)
        assert window.layer32_steps.isEnabled()
        window.layer32_enabled.setChecked(False)
        assert not window.layer32_steps.isEnabled()
        window.layer31_tcp_repopulation.setChecked(True)
        assert window.layer31_tcp_overall_time.isEnabled()
        window.layer31_tcp_repopulation.setChecked(False)
        assert not window.layer31_tcp_overall_time.isEnabled()
        assert application.thread() == window.thread()
    finally:
        window.close()
        window.deleteLater()
