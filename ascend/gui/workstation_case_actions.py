"""Case intake, discovery, and auxiliary-component actions for the Qt workstation."""

from __future__ import annotations

import json
import re
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QFileDialog, QMessageBox

from ascend.app.controller import ApplicationController
from ascend.models.case import ASCENDCase


class WorkstationCaseActionsMixin:
    """Orchestrate persistent case selection without performing calculations."""

    def _import_case(self) -> None:
        source = self.source_path.text().strip()
        if not source:
            QMessageBox.critical(self, "ASCEND", "Select a DICOM case directory.")
            return
        selected_reference = self.tps_csv.text().strip()
        if selected_reference:
            self._pending_eclipse_reference = selected_reference
        requested_name = self.case_name.text().strip() or Path(source).name or "case"
        stable_name = re.sub(r"[^A-Za-z0-9._-]+", "_", requested_name).strip("._-") or "case"
        case_root = self._saved_cases_root() / stable_name
        if case_root.exists():
            QMessageBox.critical(
                self,
                "ASCEND",
                f"Case storage name already exists: {case_root}. Open the saved case or choose a different stable name.",
            )
            return
        self._work(lambda: self.controller.import_case(source, case_root), self._after_case_loaded)

    @staticmethod
    def _saved_cases_root() -> Path:
        return Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)) / "cases"

    def _refresh_recent_cases(self) -> None:
        retained = self.recent_case_select.currentData() if hasattr(self, "recent_case_select") else None
        if not hasattr(self, "recent_case_select"):
            return
        self.recent_case_select.clear()
        records = sorted(
            self._saved_cases_root().glob("*/ascend_case.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for path in records:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                case_id = str(payload.get("case_id") or "unidentified")
            except Exception:
                case_id = "unreadable case"
            self.recent_case_select.addItem(f"{path.parent.name}  ·  {case_id}", str(path))
        if not records:
            self.recent_case_select.addItem("No saved ASCEND cases found", None)
        index = self.recent_case_select.findData(retained)
        if index >= 0:
            self.recent_case_select.setCurrentIndex(index)

    def _open_recent_case(self) -> None:
        path = self.recent_case_select.currentData()
        if path:
            self._load_saved_case(str(path))

    def _open_case(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open ASCEND case",
            str(self._saved_cases_root()),
            "ASCEND case (ascend_case.json);;JSON (*.json)",
        )
        if path:
            self._load_saved_case(path)

    def _load_saved_case(self, path: str) -> None:
        try:
            self._pending_eclipse_reference = None
            self.tps_csv.clear()
            self.controller = ApplicationController(ASCENDCase.load(path))
            self._after_case_loaded(None)
        except Exception as exc:
            QMessageBox.critical(self, "ASCEND", str(exc))

    def _add_auxiliary_component(self) -> None:
        case = self.controller.case
        if not case or not case.layer1.result_path:
            QMessageBox.critical(self, "ASCEND", "Run primary LRT Validation before adding an auxiliary component.")
            return
        source_directory = case.selected_objects.get("source_directory")
        start = str(Path(source_directory) if isinstance(source_directory, str) else case.root)
        dose_path, _ = QFileDialog.getOpenFileName(
            self, "Select auxiliary cERT RTDOSE", start, "DICOM RT Dose (*.dcm *.DCM);;All files (*)"
        )
        if not dose_path:
            return
        plan_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select RTPLAN referenced by the auxiliary cERT RTDOSE",
            start,
            "DICOM RT Plan (*.dcm *.DCM);;All files (*)",
        )
        if not plan_path:
            return
        self._work(
            lambda: self.controller.add_auxiliary_component_dose(dose_path, plan_path, component_id="cERT"),
            self._after_auxiliary_component_added,
        )

    def _after_auxiliary_component_added(self, _payload: object) -> None:
        self._load_configuration()
        self.refresh()
