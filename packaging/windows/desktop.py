"""Start the Windows workstation with its bundled source identity."""

from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path

from ascend import __version__
from ascend.gui.main_window import MainWindow, launch
from ascend.phantom_demo import download_phantom


def verify_installation(output: Path) -> int:
    """Exercise the installed GUI, analysis pipeline and public phantom."""
    output.mkdir(parents=True, exist_ok=True)
    try:
        from PySide6.QtWidgets import QApplication, QPushButton
        from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor

        from ascend.cli import main
        from ascend.dicom.discovery import discover_case

        application = QApplication([sys.argv[0]])
        window = MainWindow()
        window.show()
        application.processEvents()
        assert any(button.text() == "Download phantom demo" for button in window.findChildren(QPushButton))
        viewer = QVTKRenderWindowInteractor()
        viewer.close()
        window.close()
        application.processEvents()
        assert main(["validate-anisotropic", "--output", str(output / "synthetic")]) == 0
        phantom = download_phantom(output / "phantom")
        inventory = discover_case(phantom / "DICOM")
        assert inventory["counts"] == {"CT": 164, "RTPLAN": 1, "RTSTRUCT": 1, "RTDOSE": 1}
        assert len(inventory["dicom_chains"]) == 1
        assert (phantom / "eclipse_dvh.txt").is_file()
        (output / "verification.json").write_text(
            json.dumps({"version": __version__, "commit": os.environ["ASCEND_GIT_COMMIT"],
                        "counts": inventory["counts"], "gui": True, "synthetic": "PASS"}, indent=2),
            encoding="utf-8",
        )
    except Exception:
        (output / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    os.environ["ASCEND_GIT_COMMIT"] = Path(__file__).with_name("ascend-source-commit.txt").read_text(
        encoding="utf-8"
    ).strip()
    if len(sys.argv) == 3 and sys.argv[1] == "--verify-installation":
        raise SystemExit(verify_installation(Path(sys.argv[2])))
    launch()
