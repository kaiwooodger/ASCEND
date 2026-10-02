"""Biological RTSTRUCT export page for the Qt workstation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QVBoxLayout,
)

from ascend.dicom.biological_rtstruct import (
    FIELD_DEFINITIONS,
    available_biological_rtstruct_fields,
)
from ascend.gui.theme import WarningBanner
from ascend.gui.workstation_widgets import text_view as _text_view
from ascend.models.case import ASCENDCase


_DEFAULT_THRESHOLDS = {
    "layer31_mlq_survival": "0.5, 0.2, 0.1",
    "layer31_mlq_effect": "1, 2, 3",
    "layer32_final_survival": "0.5, 0.2, 0.1",
    "layer32_final_effect_equivalent": "5, 10, 20",
    "layer32_additional_reduction": "2.5, 5, 10, 20",
    "layer32_scaled_nonlocal_effect": "0.0253, 0.0513, 0.1054, 0.2231",
    "layer32_nonlocal_exposure": "8.6, 17.5, 35.9, 76",
}


class WorkstationRTStructPageMixin:
    """Build and operate the fail-closed biological-structure export page."""

    def _build_biological_rtstruct_page(self) -> None:
        _, layout = self._new_page(
            "Biological RTSTRUCT",
            "Convert current hash-verified ASCEND biological fields into a separate CT-referenced research structure set.",
        )
        layout.addWidget(WarningBanner(
            "RESEARCH MODELLED BIOLOGICAL CONTOURS · NOT CLINICALLY VALIDATED · EXPORTED RTSTRUCT IS UNAPPROVED"
        ))
        workflow = QLabel(
            "Stored Radiobiology field → patient-space sampling on each original CT plane → absolute threshold → "
            "unsmoothed closed planar contours → RTSTRUCT write/read verification → mask round-trip QA. "
            "The source clinical RTSTRUCT is never modified."
        )
        workflow.setWordWrap(True)
        workflow.setObjectName("sectionDescription")
        layout.addWidget(workflow)

        configuration = QGroupBox("Export definition")
        form = QFormLayout(configuration)
        self.rtstruct_field = QComboBox()
        self.rtstruct_field.setObjectName("biologicalRTStructField")
        self.rtstruct_field.currentIndexChanged.connect(self._biological_rtstruct_field_changed)
        form.addRow("Biological field", self.rtstruct_field)
        self.rtstruct_thresholds = QLineEdit()
        self.rtstruct_thresholds.setObjectName("biologicalRTStructThresholds")
        self.rtstruct_thresholds.setPlaceholderText("Comma-separated absolute thresholds")
        form.addRow("Absolute thresholds", self.rtstruct_thresholds)
        self.rtstruct_operator = QComboBox()
        self.rtstruct_operator.addItem("Greater than or equal to", "ge")
        self.rtstruct_operator.addItem("Less than or equal to", "le")
        form.addRow("Threshold rule", self.rtstruct_operator)
        self.rtstruct_domain = QComboBox()
        self.rtstruct_domain.addItem("Gross tumour volume only", "gtv")
        self.rtstruct_domain.addItem("Complete stored field domain", "field")
        form.addRow("Contour domain", self.rtstruct_domain)
        self.rtstruct_field_warning = QLabel("Run Radiobiological response modelling or Non-local biological modelling to make voxel fields available.")
        self.rtstruct_field_warning.setWordWrap(True)
        self.rtstruct_field_warning.setObjectName("sectionDescription")
        form.addRow("Interpretation", self.rtstruct_field_warning)
        layout.addWidget(configuration)

        controls = QHBoxLayout()
        refresh = QPushButton("Refresh available fields")
        refresh.clicked.connect(lambda: self._refresh_biological_rtstruct(self.controller.case))
        self.rtstruct_export_button = QPushButton("Export validated biological RTSTRUCT")
        self.rtstruct_export_button.setObjectName("primary")
        self.rtstruct_export_button.clicked.connect(self._export_biological_rtstruct)
        controls.addWidget(refresh)
        controls.addWidget(self.rtstruct_export_button)
        controls.addStretch()
        layout.addLayout(controls)
        self.rtstruct_export_status = QLabel("No current biological field is available.")
        self.rtstruct_export_status.setWordWrap(True)
        layout.addWidget(self.rtstruct_export_status)
        self.rtstruct_export_result = _text_view()
        self.rtstruct_export_result.setPlaceholderText(
            "Successful export paths, ROI definitions, source identities, and round-trip validation measurements appear here."
        )
        layout.addWidget(self.rtstruct_export_result, 1)
        self._refresh_biological_rtstruct(None)

    def _refresh_biological_rtstruct(self, case: ASCENDCase | None) -> None:
        current = self.rtstruct_field.currentData() if self.rtstruct_field.count() else None
        available = available_biological_rtstruct_fields(case) if case is not None else []
        identifiers = [item.field_id for item in available]
        existing = [self.rtstruct_field.itemData(index) for index in range(self.rtstruct_field.count())]
        if identifiers != existing:
            self.rtstruct_field.blockSignals(True)
            self.rtstruct_field.clear()
            for definition in available:
                self.rtstruct_field.addItem(f"{definition.source_layer} · {definition.label}", definition.field_id)
            selected = self.rtstruct_field.findData(current)
            self.rtstruct_field.setCurrentIndex(selected if selected >= 0 else (0 if available else -1))
            self.rtstruct_field.blockSignals(False)
            self._biological_rtstruct_field_changed()
        enabled = bool(available)
        self.rtstruct_export_button.setEnabled(enabled)
        self.rtstruct_thresholds.setEnabled(enabled)
        self.rtstruct_operator.setEnabled(enabled)
        self.rtstruct_domain.setEnabled(enabled)
        if not enabled:
            self.rtstruct_export_status.setText("Run Radiobiological response modelling or Non-local biological modelling before exporting biological structures.")

    def _biological_rtstruct_field_changed(self) -> None:
        field_id = self.rtstruct_field.currentData()
        if field_id not in FIELD_DEFINITIONS:
            self.rtstruct_field_warning.setText("No current biological field is available.")
            return
        definition = FIELD_DEFINITIONS[field_id]
        self.rtstruct_thresholds.setText(_DEFAULT_THRESHOLDS[field_id])
        operator_index = self.rtstruct_operator.findData(definition.default_operator)
        self.rtstruct_operator.setCurrentIndex(max(operator_index, 0))
        self.rtstruct_domain.setCurrentIndex(1 if field_id.startswith("layer32_") else 0)
        self.rtstruct_field_warning.setText(
            f"{definition.interpretation} {definition.research_warning} Units: {definition.units}."
        )

    @staticmethod
    def _parse_rtstruct_thresholds(text: str) -> list[float]:
        try:
            values = [float(token.strip()) for token in text.split(",") if token.strip()]
        except ValueError as exc:
            raise ValueError("Thresholds must be finite numbers separated by commas.") from exc
        if not values:
            raise ValueError("Enter at least one absolute biological threshold.")
        return values

    def _export_biological_rtstruct(self) -> None:
        case = self.controller.case
        if case is None:
            QMessageBox.critical(self, "ASCEND biological RTSTRUCT", "Open a current ASCEND case first.")
            return
        try:
            thresholds = self._parse_rtstruct_thresholds(self.rtstruct_thresholds.text())
        except ValueError as exc:
            QMessageBox.critical(self, "ASCEND biological RTSTRUCT", str(exc))
            return
        default = case.root / "exports" / "biological_rtstruct"
        folder = QFileDialog.getExistingDirectory(self, "Export biological RTSTRUCT", str(default.parent))
        if not folder:
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        destination = Path(folder) / f"ASCEND_BIO_RTSTRUCT_{stamp}"
        try:
            result = self.controller.export_biological_rtstruct(
                destination, str(self.rtstruct_field.currentData()), thresholds,
                operator=str(self.rtstruct_operator.currentData()),
                domain=str(self.rtstruct_domain.currentData()),
            )
        except Exception as exc:
            self.rtstruct_export_status.setText(f"Export blocked: {exc}")
            QMessageBox.critical(self, "ASCEND biological RTSTRUCT", str(exc))
            return
        summary = {
            "status": "PASS",
            "rtstruct": str(result.rtstruct_path),
            "manifest": str(result.manifest_path),
            "validation": str(result.validation_path),
            "field": result.manifest["field"],
            "rois": result.manifest["rois"],
        }
        self.rtstruct_export_status.setText(
            f"PASS · Exported {len(result.manifest['rois'])} research ROI(s) with CT-plane and round-trip verification."
        )
        self.rtstruct_export_result.setPlainText(json.dumps(summary, indent=2))
        QMessageBox.information(
            self, "ASCEND biological RTSTRUCT",
            f"Validated biological RTSTRUCT exported to:\n{result.rtstruct_path}",
        )
