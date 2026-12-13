# -*- mode: python ; coding: utf-8 -*-
"""Freeze ASCEND for the Windows x64 installer."""

import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

root = Path(SPECPATH).resolve().parents[1]
commit_file = Path(os.environ["ASCEND_BUILD_COMMIT_FILE"])
datas = collect_data_files("ascend", includes=["**/*.png", "**/*.json", "**/*.html", "**/*.css", "**/*.js"])
datas += [(str(root / name), ".") for name in ("LICENSE", "THIRD_PARTY_NOTICES.md")]
datas += [(str(commit_file), "."), (os.environ["ASCEND_PYTHON_LICENSE"], ".")]
for distribution in ("numpy", "pydicom", "PySide6", "pyvista", "reportlab", "scikit-image", "scipy"):
    datas += copy_metadata(distribution, recursive=True)

a = Analysis(
    [str(Path(SPECPATH) / "desktop.py")],
    pathex=[str(root)],
    datas=list(dict.fromkeys(datas)),
    hiddenimports=[
        "vtkmodules.all",
        "vtkmodules.qt.QVTKRenderWindowInteractor",
        "vtkmodules.util.numpy_support",
        "vtkmodules.numpy_interface.dataset_adapter",
        *collect_submodules("pydicom.pixels.decoders"),
    ],
    # Legacy provenance hashes the actual file contents at runtime.
    module_collection_mode={"ascend.scientific.legacy": "py"},
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide2"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ASCEND", console=False, upx=False,
          icon=str(root / "ascend/gui/assets/ascend_icon.png"))
coll = COLLECT(exe, a.binaries, a.datas, name="ASCEND", upx=False)
