"""Case intake, discovery, and auxiliary-component actions for the Qt workstation."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pydicom
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QFileDialog, QMessageBox

from ascend.app.controller import ApplicationController
from ascend.layer1.component_dose import find_referenced_rtplan_in_dose_directory
from ascend.layer1.component_dose import ComponentDoseValidationError, auxiliary_grid_differences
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
        matching_plan = find_referenced_rtplan_in_dose_directory(dose_path)
        if matching_plan is not None:
            plan_path = str(matching_plan)
        else:
            plan_path, _ = QFileDialog.getOpenFileName(
                self,
                "Select RTPLAN referenced by the auxiliary cERT RTDOSE",
                str(Path(dose_path).parent),
                "DICOM RT Plan (*.dcm *.DCM);;All files (*)",
            )
        if not plan_path:
            return
        resample_to_primary = False
        allow_roi_scoped_coverage = False
        try:
            differing_grid_fields = auxiliary_grid_differences(case, dose_path)
        except ComponentDoseValidationError:
            # The authoritative intake reports malformed source or primary geometry.
            differing_grid_fields = []
        if differing_grid_fields:
            decision = QMessageBox.question(
                self,
                "Explicit cERT dose resampling",
                "The cERT and validated LRT grids differ in " + ", ".join(differing_grid_fields) + ".\n\n"
                "Resample cERT physical dose by trilinear interpolation onto the primary LRT grid? "
                "Differing Frame of Reference UIDs require a separate same-CT identity attestation. "
                "This permits only bounded edge extrapolation, "
                "records numerical QA, and remains provisional research output. "
                "No registration is performed. Independent TPS dose/DVH QA is required.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if decision != QMessageBox.Yes:
                return
            resample_to_primary = True
            scoped_decision = QMessageBox.question(
                self,
                "ROI-scoped cERT coverage fallback",
                "If the cERT RTDOSE does not cover the entire LRT grid, allow an ROI-scoped fallback? "
                "ASCEND will require every currently selected Module 3 ROI inside the cERT grid, "
                "mark exterior dose unavailable, and disable full-volume biological maps and Module 3.2. "
                "Changing selected ROIs later will require re-adding cERT. This remains research-only.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            allow_roi_scoped_coverage = scoped_decision == QMessageBox.Yes
        allow_patient_id_mismatch = False
        patient_identity_attestation = None
        allow_frame_of_reference_mismatch = False
        frame_identity_attestation = None
        try:
            dose_header = pydicom.dcmread(
                dose_path, stop_before_pixels=True, specific_tags=["PatientID", "FrameOfReferenceUID"]
            )
            plan_header = pydicom.dcmread(plan_path, stop_before_pixels=True, specific_tags=["PatientID"])
            dose_patient = str(getattr(dose_header, "PatientID", "") or "").strip()
            plan_patient = str(getattr(plan_header, "PatientID", "") or "").strip()
            primary_patient = str(case.patient_metadata.get("patient_id") or case.case_id or "").strip()
            if dose_patient and dose_patient == plan_patient and dose_patient != primary_patient:
                decision = QMessageBox.question(
                    self,
                    "Confirm auxiliary patient identity",
                    "The cERT RTDOSE and RTPLAN have the same PatientID, but it differs from the primary LRT "
                    "case. Continue only after independently confirming that both DICOM chains belong to the "
                    "same patient. The override will be stored permanently as a warning.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if decision != QMessageBox.Yes:
                    return
                allow_patient_id_mismatch = True
                patient_identity_attestation = (
                    "User confirmed in the ASCEND auxiliary-component intake that the primary LRT and auxiliary "
                    "cERT DICOM chains belong to the same patient despite different PatientID values."
                )
            primary_manifest = (case.layer1.result or {}).get("manifest") or {}
            primary_frame = str(primary_manifest.get("frame_of_reference_uid") or "").strip()
            auxiliary_frame = str(getattr(dose_header, "FrameOfReferenceUID", "") or "").strip()
            if resample_to_primary and primary_frame and auxiliary_frame and primary_frame != auxiliary_frame:
                decision = QMessageBox.question(
                    self,
                    "Confirm same-CT coordinate identity",
                    "The LRT and cERT RTDOSE Frame of Reference UIDs differ. ASCEND cannot verify their "
                    "coordinate identity from dose grids alone. Continue only if you independently verified "
                    "that both plans use the same CT patient-coordinate system and checked their contours "
                    "and dose overlays. ASCEND will assume an identity transform, perform bounded resampling, "
                    "and permanently mark the result provisional. No image registration is performed.",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                if decision != QMessageBox.Yes:
                    return
                allow_frame_of_reference_mismatch = True
                frame_identity_attestation = (
                    "User confirmed in the ASCEND auxiliary-component intake that the primary LRT and cERT "
                    "doses use the same CT patient-coordinate system despite different FrameOfReferenceUID "
                    "values, after independent CT, contour and dose-overlay review."
                )
        except (OSError, ValueError, AttributeError):
            # The authoritative validator will report malformed or missing DICOM identity evidence.
            pass
        self._work(
            lambda: self.controller.add_auxiliary_component_dose(
                dose_path,
                plan_path,
                component_id="cERT",
                allow_primary_patient_id_mismatch=allow_patient_id_mismatch,
                patient_identity_attestation=patient_identity_attestation,
                resample_to_primary=resample_to_primary,
                allow_roi_scoped_coverage=allow_roi_scoped_coverage,
                allow_frame_of_reference_mismatch=allow_frame_of_reference_mismatch,
                frame_identity_attestation=frame_identity_attestation,
            ),
            self._after_auxiliary_component_added,
        )

    def _after_auxiliary_component_added(self, _payload: object) -> None:
        self._load_configuration()
        self.refresh()

    def _remove_auxiliary_component(self) -> None:
        case = self.controller.case
        row = self.auxiliary_component_table.currentRow()
        if case is None or row < 0 or row >= len(case.auxiliary_component_doses):
            QMessageBox.information(self, "ASCEND", "Select an auxiliary component row to remove.")
            return
        component_id = str(case.auxiliary_component_doses[row].get("component_id") or "")
        self.controller.remove_auxiliary_component_dose(component_id)
        self._load_configuration()
        self.refresh()
