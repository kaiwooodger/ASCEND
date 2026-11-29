"""Verify scientific and CLI imports without constructing a graphical runtime."""
from __future__ import annotations

import subprocess
import sys


def test_controller_and_cli_do_not_import_graphical_dependencies() -> None:
    """Block GUI libraries at import time and exercise the normal CLI help path."""
    program = '''
import importlib.abc
import sys
class RejectGraphicalImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'PySide6', 'pyvista', 'vtk', 'vtkmodules', 'tkinter'}:
            raise AssertionError('Graphical import from headless path: ' + fullname)
sys.meta_path.insert(0, RejectGraphicalImports())
from ascend.app.controller import ApplicationController
from ascend.cli import build_parser
assert ApplicationController().case is None
assert 'ASCEND' in build_parser().format_help()
'''
    completed = subprocess.run([sys.executable, '-c', program], capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
