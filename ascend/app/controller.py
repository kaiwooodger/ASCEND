"""Application orchestration for case import, configuration, dependency invalidation, analysis, and export."""

from __future__ import annotations

import json
import re
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import pydicom

from ascend.dicom.biological_rtstruct import BiologicalRTStructExport, export_biological_rtstruct
from ascend.dicom.discovery import discover_case, write_inventory
from ascend.dicom.relationships import select_chain
from ascend.dicom.roi import resolve_name
from ascend.dicom.rtplan_config import apply_unambiguous_rtplan_prefill, extract_rtplan_configuration
from ascend.layer1.service import Layer1Service
from ascend.layer1.component_dose import validate_auxiliary_component_dose
from ascend.layer1.cache import Layer1Cache
from ascend.layer2.graph.service import Layer22Service, OutsideValidatedScope
from ascend.layer2.metrics.service import Layer21Service
from ascend.layer3.lq.service import Layer31Service
from ascend.layer3.nonlocal_effect.service import Layer32Service
from ascend.models.case import ASCENDCase, LayerRun
from ascend.models.config import CaseConfiguration
from ascend.models.status import CalculationStatus, InterpretationStatus, Layer1Status
from ascend.reporting.export import export_case
from ascend.validation.provenance import canonical_hash, run_id, software_identity
from ascend.validation.dvh_eligibility import (
    DVH_ELIGIBILITY_SCHEMA_VERSION,
    imported_reference_records,
    load_and_bind_dvh_rois,
    verified_identity_keys,
)
from ascend.workflow.preferences import (
    eclipse_endpoint_suggestions,
    endpoint_suggestions_from_import,
    merge_endpoint_suggestions,
)

from ascend.app.case_management import (
    suggest_structure_roles as _auto_roles, bindings_from_roles as _bindings_from_roles,
    select_image_series as _select_image_series,
)
from ascend.app.configuration import apply_configuration
from ascend.app.auxiliary_dose import register_auxiliary_dose, remove_auxiliary_dose
from ascend.app.workflow import run_downstream

from .state import ApplicationState
















class ApplicationController:
    """Own case workflow state and invoke scientific services for every UI."""
    def __init__(self, case: ASCENDCase | None = None) -> None:
        self.case = case
        self.state = ApplicationState()
        self.layer1_service = Layer1Service()
        self.layer21_service = Layer21Service()
        self.layer22_service = Layer22Service()
        self.layer31_service = Layer31Service()
        self.layer32_service = Layer32Service()

    def reset_case(self) -> None:
        """Discard active case state and reusable caches, preserving saved evidence."""
        if self.state.busy:
            raise RuntimeError("Wait for the current operation to finish before resetting the case.")
        if self.case is not None:
            cache = self.case.root / "cache"
            if cache.is_symlink():
                cache.unlink()
            elif cache.exists():
                # Layer 1 publishes immutable cache directories. Restore owner
                # access before deletion; never follow links outside the cache.
                cache.chmod(stat.S_IRWXU)
                for path in cache.rglob("*"):
                    if not path.is_symlink():
                        path.chmod(stat.S_IRWXU)
                shutil.rmtree(cache)
        self.__init__()

    def import_case(self, source_directory: str | Path, case_root: str | Path | None = None) -> ASCENDCase:
        """Inventory DICOM headers and initialise a case without running science."""
        inventory = discover_case(source_directory)
        if not inventory.get("dicom_chains"):
            raise ValueError("No candidate DICOM-RT chain could be resolved from the selected directory.")
        root = Path(case_root).expanduser().resolve() if case_root else Path(source_directory).expanduser().resolve() / "ASCEND_CASE"
        case = ASCENDCase(case_root=str(root), case_id=inventory["patient_id"])
        case.initialise_directories()
        case.dicom_objects = inventory["objects"]
        case.dicom_chains = inventory["dicom_chains"]
        case.patient_metadata = {"patient_id": inventory["patient_id"]}
        case.study_metadata = {"study_instance_uid": inventory["study_instance_uid"]}
        case.selected_objects = {"source_directory": inventory["source_directory"]}
        selected = next((item for item in case.dicom_chains if item["selection_status"] == "selected"), None)
        if selected:
            self._apply_chain(case, selected)
            case.chain_selection = select_chain(case.dicom_chains, selected["chain_id"])
            case.selected_chain_id = selected["chain_id"]
        case.configuration_hash = canonical_hash(case.configuration.to_dict())
        case.provenance = {
            **case.provenance,
            **software_identity(),
            "source_inventory": str(case.root / "raw" / "inventory.json"),
        }
        write_inventory(inventory, case.root / "raw" / "inventory.json")
        case.save()
        self.case = case
        self._log("case_imported", "INFO", "import", f"Imported {inventory['counts']}")
        self.state.update(stage="VALIDATION", message="DICOM objects imported; configure the case and run Layer 1")
        return case

    @staticmethod
    def _apply_chain(case: ASCENDCase, chain: dict[str, Any]) -> None:
        """Apply one resolved UID chain and safe RTPLAN configuration prefills."""
        source = case.selected_objects.get("source_directory")
        case.selected_objects = {"source_directory": source, **chain["objects"]}
        # Retain user-confirmed ROI mappings when only dose/plan selection changes.
        if not case.configuration.structure_bindings:
            case.configuration.structure_roles = _auto_roles(chain["objects"].get("rtstruct"))
            case.configuration.structure_bindings = _bindings_from_roles(
                chain["objects"]["rtstruct"], case.configuration.structure_roles
            ) if chain["objects"].get("rtstruct") else {}
        evidence = extract_rtplan_configuration(
            chain["objects"].get("rtplan"), chain["objects"].get("rtdose"),
        )
        apply_unambiguous_rtplan_prefill(case.configuration, evidence)
        case.provenance["dicom_configuration_prefill"] = evidence

    def select_dicom_chain(
        self,
        chain_id: str,
        allow_incomplete: bool = False,
        override_reason: str | None = None,
    ) -> None:
        """Select a resolved chain and invalidate identity-dependent results."""
        case = self.require_case()
        evidence = select_chain(case.dicom_chains, chain_id, allow_incomplete, override_reason)
        chain = next(item for item in case.dicom_chains if item["chain_id"] == chain_id)
        changed_objects = any(
            case.selected_objects.get(key) != chain["objects"].get(key)
            for key in ("rtstruct", "rtplan", "rtdose", "image_series")
        )
        if not changed_objects and case.selected_chain_id == chain_id:
            return
        changed_struct = case.selected_objects.get("rtstruct") != chain["objects"].get("rtstruct")
        if changed_struct:
            case.configuration.structure_roles = {}
            case.configuration.structure_bindings = {}
            case.configuration.validation_structures = []
            case.configuration.layer1_rasterisation_rois = []
            case.configuration.layer21_oar_geometry_rois = []
            case.configuration.layer31c_oar_rois = []
            case.configuration.oar_structures = []
            case.configuration.layer31_roi_parameters = []
            case.configuration.dvh_verified_rois = []
        if case.selected_objects.get("rtplan") != chain["objects"].get("rtplan"):
            # DICOM-prefilled values belong to the old plan. Do not silently
            # combine a newly selected dose/plan with those old prescriptions.
            for prescription in case.configuration.prescriptions.values():
                if prescription.source == "RTPLAN":
                    prescription.gy = None
                    prescription.fractions = None
                    prescription.source = "unavailable"
            if case.configuration.fractionation.get("source") == "RTPLAN":
                case.configuration.fractionation = {}
            case.configuration.treatment_components = [
                item for item in case.configuration.treatment_components if item.get("source") != "RTPLAN"
            ]
            if not any(
                item.get("component_id") == case.configuration.selected_treatment_component_id
                for item in case.configuration.treatment_components
            ):
                case.configuration.selected_treatment_component_id = None
        if changed_objects:
            case.configuration.protocol_context = {
                key: False if key.endswith("_confirmed") else value
                for key, value in case.configuration.protocol_context.items()
            }
        self._apply_chain(case, chain)
        if changed_objects:
            self.invalidate(["layer1", "layer2_1", "layer2_2", "layer3_1", "layer3_2"], "DICOM chain changed")
        case.selected_chain_id = chain_id
        case.chain_selection = evidence
        case.configuration_hash = canonical_hash(case.configuration.to_dict())
        case.save()
        self._log("dicom_chain_selected", "WARN" if evidence["override_confirmed"] else "INFO", "import", chain_id)

    def configure(self, configuration: CaseConfiguration) -> None:
        """Reconcile and save configuration through ordered dependency invalidation."""
        apply_configuration(self.require_case(), configuration, self.invalidate, self._log)

    def prefill_eclipse_endpoints(self) -> list[dict[str, Any]]:
        """Import supported Eclipse endpoints into configuration without running science."""
        case = self.require_case()
        source = case.configuration.tps_metrics_csv
        if not source:
            raise ValueError(
                "No Eclipse DVH reference is configured. Select an Eclipse CSV/TXT file or export folder on Import."
            )
        reference_path = Path(source).expanduser()
        if not reference_path.exists():
            raise ValueError(f"The configured Eclipse DVH reference does not exist: {reference_path}")
        plan_path = case.selected_objects.get("rtplan")
        plan_label = None
        if isinstance(plan_path, str) and plan_path:
            plan = pydicom.dcmread(plan_path, stop_before_pixels=True)
            plan_label = str(getattr(plan, "RTPlanLabel", "")) or None
        previous_summary = dict(case.configuration.eclipse_endpoint_prefill)
        if previous_summary.get("verified_roi_count") and previous_summary.get("supplied_records"):
            suggestions, _summary = endpoint_suggestions_from_import({
                "schema_version": previous_summary.get("schema_version"),
                "format": previous_summary.get("format"),
                "source_description": previous_summary.get("source_description"),
                "records": previous_summary["supplied_records"],
                "issues": previous_summary.get("issues", []),
            })
            summary = previous_summary
        else:
            suggestions, summary = eclipse_endpoint_suggestions(
                reference_path,
                case.configuration.structure_roles,
                expected_patient_id=case.case_id,
                expected_plan=plan_label,
            )
        merged = merge_endpoint_suggestions(case.configuration.protocol_native_endpoints, suggestions)
        added = len(merged) - len(case.configuration.protocol_native_endpoints)
        case.configuration.protocol_native_endpoints = merged
        case.configuration.eclipse_endpoint_prefill = {
            **previous_summary,
            **(summary or {}),
            "added_endpoint_count": max(added, int(previous_summary.get("added_endpoint_count", 0))),
        }
        case.configuration.validate()
        case.configuration_hash = canonical_hash(case.configuration.to_dict())
        if added:
            self.invalidate(["layer2_1", "layer3_2"], "Eclipse protocol endpoints auto-filled")
        case.save()
        self._log("eclipse_endpoints_prefilled", "INFO", "configuration", f"Added {added} supported endpoint(s)")
        return suggestions

    def select_dicom_object(self, key: str, value: str | list[str] | None) -> None:
        """Select dicom object using explicit deterministic criteria."""
        case = self.require_case()
        if case.selected_objects.get(key) == value:
            return
        case.selected_objects[key] = value
        if key in {"rtstruct", "rtdose", "rtplan", "image_series"}:
            # Individually edited objects no longer represent an audited UID chain.
            case.selected_chain_id = None
            case.chain_selection = {}
            self.invalidate(["layer1", "layer2_1", "layer2_2", "layer3_1", "layer3_2"], f"{key} selection changed")
        case.save()

    def invalidate(self, layers: list[str], reason: str) -> None:
        """Handle invalidate for the enclosing ASCEND workflow."""
        case = self.require_case()
        for name in layers:
            record: LayerRun = getattr(case, name)
            record.mark_stale(reason)
            if record.calculation_status == CalculationStatus.STALE.value:
                record.interpretation_status = InterpretationStatus.NOT_INTERPRETABLE.value
            if name == "layer1" and record.calculation_status == CalculationStatus.STALE.value:
                case.layer1_status = Layer1Status.STALE.value

    def run_layer1(self) -> LayerRun:
        """Execute layer1 and return its explicit calculation state and evidence."""
        case = self.require_case()
        self.invalidate(["layer2_1", "layer2_2", "layer3_1", "layer3_2"], "Layer 1 rerun requested")
        self.state.update(busy=True, message="Layer 1: validating DICOM, geometry, dose, contours, masks, and volumes")
        try:
            record = self.layer1_service.run(case)
            case.layer1 = record
            layer_status = record.result.get("eligibility", {}).get("layer_1_status", "BLOCK") if record.result else "BLOCK"
            case.layer1_status = {"PASS": "PASS", "WARN": "WARN", "BLOCK": "FAIL"}.get(layer_status, "FAIL")
            self.invalidate(["layer2_1", "layer2_2", "layer3_1", "layer3_2"], "new Layer 1 run")
            self.state.update(stage="PHYSICAL_ANALYSIS", message=f"Layer 1 {case.layer1_status}")
            self._log("layer1_complete", "WARN" if case.layer1_status == "WARN" else "INFO", "layer1", f"Status {case.layer1_status}")
            if case.configuration.tps_metrics_csv:
                try:
                    self.prefill_eclipse_endpoints()
                except ValueError as exc:
                    case.warnings.append(f"Eclipse endpoint auto-fill not applied: {exc}")
                    self._log("eclipse_endpoint_prefill_skipped", "WARN", "configuration", str(exc))
        except Exception as exc:
            record = LayerRun("layer1", CalculationStatus.FAILED.value, InterpretationStatus.NOT_INTERPRETABLE.value, run_id=run_id("L1"), error=str(exc))
            case.layer1 = record
            case.layer1_status = Layer1Status.FAIL.value
            case.errors.append(str(exc))
            self.state.update(message=f"Layer 1 failed: {exc}")
            self._log("layer1_failed", "ERROR", "layer1", str(exc))
        finally:
            self.state.update(busy=False)
            case.save()
        return record

    def add_auxiliary_component_dose(
        self,
        rtdose_path: str | Path,
        rtplan_path: str | Path,
        *,
        component_id: str = "cERT",
        fraction_count: int | None = None,
        allow_primary_patient_id_mismatch: bool = False,
        patient_identity_attestation: str | None = None,
        resample_to_primary: bool = False,
        allow_roi_scoped_coverage: bool = False,
        allow_frame_of_reference_mismatch: bool = False,
        frame_identity_attestation: str | None = None,
    ) -> dict[str, Any]:
        """Validate and register an auxiliary component through the application service."""
        return register_auxiliary_dose(
            self.require_case(), rtdose_path, rtplan_path,
            component_id=component_id, fraction_count=fraction_count,
            allow_primary_patient_id_mismatch=allow_primary_patient_id_mismatch,
            patient_identity_attestation=patient_identity_attestation,
            resample_to_primary=resample_to_primary,
            allow_roi_scoped_coverage=allow_roi_scoped_coverage,
            allow_frame_of_reference_mismatch=allow_frame_of_reference_mismatch,
            frame_identity_attestation=frame_identity_attestation,
            invalidate=self.invalidate, log=self._log, state=self.state,
        )

    def remove_auxiliary_component_dose(self, component_id: str = "cERT") -> None:
        """Detach a managed component while retaining immutable dose evidence."""
        remove_auxiliary_dose(
            self.require_case(), component_id,
            invalidate=self.invalidate, log=self._log, state=self.state,
        )

    def run_layer21(self) -> LayerRun:
        """Execute layer21 and return its explicit calculation state and evidence."""
        return self._run_downstream("layer2_1", self.layer21_service.run, "Layer 2.1")

    def run_layer22(self) -> LayerRun:
        """Execute layer22 and return its explicit calculation state and evidence."""
        return self._run_downstream("layer2_2", self.layer22_service.run, "Layer 2.2")

    def build_layer31_basis(self) -> Any:
        """Build the hash-verified fraction-resolved Layer 3.1 basis."""
        case = self.require_case()
        return self.layer31_service.build_basis(case)

    def run_layer31(self) -> LayerRun:
        """Run the gated Layer 3.1 fraction-history radiobiology workflow."""
        return self._run_downstream("layer3_1", self.layer31_service.run, "Layer 3.1")

    def run_layer32(self) -> LayerRun:
        """Run Layer 3.2 against the current authoritative Layer 3.1 basis."""
        if not self.require_case().configuration.layer32_enabled:
            raise ValueError("Layer 3.2 is disabled. Enable the Layer 3.2 research model before running it.")
        return self._run_downstream("layer3_2", self.layer32_service.run, "Layer 3.2")

    def run_layer31_parameter_sweep(self, roi_identity: dict[str, Any], alpha_beta_values: Any) -> dict[str, Any]:
        """Run an identity-bound alpha/beta sensitivity sweep on the stored P/Q basis."""
        return self.layer31_service.parameter_sweep(self.require_case(), roi_identity, alpha_beta_values).to_dict()

    def export_layer31(
        self,
        destination: str | Path,
        full_maps: list[tuple[dict[str, Any], float]] | None = None,
    ) -> list[Path]:
        """Export the current Layer 3.1 result and optional authoritative field maps."""
        return self.layer31_service.export(self.require_case(), destination, full_maps)

    def export_biological_rtstruct(
        self,
        destination: str | Path,
        field_id: str,
        thresholds: list[float],
        *,
        operator: Literal["ge", "le"],
        domain: Literal["gtv", "field"],
    ) -> BiologicalRTStructExport:
        """Export CT-plane biological threshold ROIs without mutating source DICOM."""
        return export_biological_rtstruct(
            self.require_case(), destination, field_id, thresholds,
            operator=operator, domain=domain,
        )

    def run_physical_analysis(self) -> tuple[LayerRun, LayerRun]:
        """Execute physical analysis and return its explicit calculation state and evidence."""
        return self.run_layer21(), self.run_layer22()

    def _run_downstream(self, attribute: str, function: Any, label: str) -> LayerRun:
        """Dispatch one scientific service with the established application failure semantics."""
        return run_downstream(
            self.require_case(), attribute, function, label,
            invalidate=self.invalidate, log=self._log, state=self.state,
        )

    def export(self, destination: str | Path | None = None) -> list[Path]:
        """Export export from stored results without recalculation."""
        case = self.require_case()
        return export_case(case, destination or case.root / "exports")

    def export_pdf(self, destination: str | Path, options: list[str] | None = None) -> list[Path]:
        """Export one human-readable PDF from selected current stored results."""
        try:
            from ascend.reporting.pdf_report import export_pdf_report
        except ModuleNotFoundError as exc:
            if exc.name and (exc.name == "reportlab" or exc.name.startswith("reportlab.")):
                raise RuntimeError(
                    "PDF export requires ReportLab. Install the ASCEND dependencies with "
                    "`python -m pip install -e .`, then restart ASCEND."
                ) from exc
            raise
        case = self.require_case()
        selected = options if options is not None else case.configuration.pdf_report_options
        return [export_pdf_report(case, destination, selected)]

    def inspect_layer1_cache(self) -> list[dict[str, Any]]:
        """Inspect layer1 cache without mutating stored state."""
        return Layer1Cache(self.require_case().root).inspect()

    def clear_layer1_cache(self, confirmed: bool = False) -> int:
        """Clear layer1 cache only after the caller's authorization requirements are met."""
        count = Layer1Cache(self.require_case().root).clear(confirmed=confirmed)
        self._log("layer1_cache_cleared", "INFO", "cache", f"Removed {count} cache entries")
        return count

    def validate_eclipse_dvh(
        self,
        reference_source: str | Path,
        output_directory: str | Path | None = None,
        criteria: Any = None,
    ) -> dict[str, Any]:
        """Validate eclipse dvh and raise a controlled error when requirements are not met."""
        from ascend.validation.eclipse_harness import AcceptanceCriteria, EclipseDvhValidationService

        case = self.require_case()
        configured = criteria if isinstance(criteria, AcceptanceCriteria) else (
            AcceptanceCriteria.from_dict(criteria) if isinstance(criteria, dict) else AcceptanceCriteria()
        )
        result = EclipseDvhValidationService().run(case, reference_source, output_directory, configured)
        counts = result["summary"]["overall_counts"]
        self._log(
            "eclipse_dvh_validation_complete",
            "WARN" if counts["n_failing"] or counts["n_excluded_or_not_comparable"] else "INFO",
            "validation",
            f"Valid={counts['n_valid_comparisons']} pass={counts['n_passing']} fail={counts['n_failing']} excluded={counts['n_excluded_or_not_comparable']}",
        )
        return result

    def diagnose_eclipse_volume_discrepancies(
        self,
        comparison_path: str | Path | None = None,
        output_directory: str | Path | None = None,
    ) -> dict[str, Any]:
        """Handle diagnose eclipse volume discrepancies for the enclosing ASCEND workflow."""
        from ascend.validation.volume_diagnostics import EclipseVolumeDiagnosticService

        case = self.require_case()
        result = EclipseVolumeDiagnosticService().run(case, comparison_path, output_directory)
        self._log(
            "eclipse_volume_diagnostics_complete",
            "WARN",
            "validation",
            "Investigated preserved all_vertices and all_valleys formal volume failures.",
        )
        return result

    def require_case(self) -> ASCENDCase:
        """Handle require case for the enclosing ASCEND workflow."""
        if self.case is None:
            raise RuntimeError("No ASCEND case is open.")
        return self.case

    def _log(self, code: str, level: str, layer: str, message: str) -> None:
        if self.case is None:
            return
        self.case.initialise_directories()
        timestamp = datetime.now(timezone.utc).isoformat()
        record = {"timestamp_utc": timestamp, "level": level, "code": code, "layer": layer, "message": message}
        with (self.case.root / "logs" / "events.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
        with (self.case.root / "logs" / "ascend.log").open("a", encoding="utf-8") as stream:
            stream.write(f"{timestamp} {level} {layer} {code}: {message}\n")
