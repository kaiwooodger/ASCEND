"""Case-level JSON and CSV export adapters over already stored results."""

from __future__ import annotations

import csv
import shutil
from datetime import datetime, timezone
from pathlib import Path

from ascend.core.artifacts import write_json
from ascend.models.case import ASCENDCase, LayerRun
from ascend.reporting.eligibility import COMPLETED_STATES, require_current_result
from ascend.core.provenance import software_identity
from ascend.workflow.preferences import normalise_vertex_records, selected_supporting_outputs


def _csv_export(created: list[Path], path: Path, rows: list[dict]) -> None:
    """Report existing exports even when an empty selection leaves the file untouched."""
    _write_csv(path, rows)
    if path.exists():
        created.append(path)


def _write_csv(path: Path, rows: list[dict]) -> None:
    """Case tables can have sparse columns, so include the sorted union of keys."""
    if not rows:
        return
    fields = sorted({key for row in rows for key in row})
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _parameter_set_ids(case: ASCENDCase) -> list[str]:
    """Collect configured biological parameter identities without interpreting them."""
    candidates = [
        case.configuration.layer31_mlq_tumour_parameters.get("parameter_set_id"),
        case.configuration.layer31_mlq_normal_parameters.get("parameter_set_id"),
        case.configuration.layer31_tcp_parameters.get("parameter_set_id"),
    ]
    candidates.extend(
        item.get("parameter_set_version") or item.get("parameter_set_id")
        for item in case.configuration.layer31_roi_parameters
    )
    return sorted({str(item).strip() for item in candidates if str(item or "").strip()})


def _has_derivatives(record: LayerRun) -> bool:
    """Diagnostic payloads remain in case JSON but cannot supply derivative tables."""
    return bool(record.result) and record.calculation_status in COMPLETED_STATES


def export_case(case: ASCENDCase, destination: str | Path) -> list[Path]:
    """Render files from existing structured results. No metric is recalculated."""
    for name in ("layer1", "layer2_1", "layer2_2", "layer3_1", "layer3_2"):
        record = getattr(case, name)
        if name == "layer3_2" and not case.configuration.layer32_enabled:
            continue
        if record.result:
            require_current_result(case, record)
    output = Path(destination)
    output.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "ASCEND-case-result-v1",
        "exported_utc": datetime.now(timezone.utc).isoformat(),
        "export_policy": {
            "derivatives": "current_completed_layers_only",
            "diagnostics": "blocked_or_outside_scope_layer_payloads_retained_in_case_json",
            "stale_results": "rejected_before_writing",
        },
        "provenance": {
            **software_identity(),
            "configuration_hash": case.configuration_hash,
            "parameter_set_ids": _parameter_set_ids(case),
        },
        "case": case.to_dict(include_results=True),
    }
    json_path = output / "ascend_result.json"
    write_json(json_path, payload)
    created = [json_path]
    configuration_path = output / "ascend_case_config.json"
    write_json(configuration_path, case.configuration.to_dict())
    created.append(configuration_path)
    summary = [{
        "case_id": case.case_id, "configuration_hash": case.configuration_hash,
        "layer1_status": case.layer1_status,
        "layer2_1_calculation_status": case.layer2_1.calculation_status,
        "layer2_1_interpretation_status": case.layer2_1.interpretation_status,
        "layer2_2_calculation_status": case.layer2_2.calculation_status,
        "layer2_2_interpretation_status": case.layer2_2.interpretation_status,
        "layer3_1_status": case.layer3_1.calculation_status,
        "layer3_2_status": case.layer3_2.calculation_status if case.configuration.layer32_enabled else "not_assessed_disabled",
    }]
    summary_path = output / "ascend_summary.csv"
    _write_csv(summary_path, summary)
    created.append(summary_path)
    _export_metrics(case, output, created)
    _export_reference(case, output, created)
    if _has_derivatives(case.layer2_2):
        _csv_export(created, output / "layer2_2_edges.csv", case.layer2_2.result.get("edges", []))
        _csv_export(created, output / "layer2_2_nodes.csv", case.layer2_2.result.get("nodes", []))
        from ascend.layer2.graph.exports import export_layer22_extensions
        created.extend(export_layer22_extensions(case.layer2_2.result, output))
    if _has_derivatives(case.layer3_1):
        from ascend.layer3.lq.service import Layer31Service
        created.extend(Layer31Service().export(case, output / "layer3_1"))
    if case.configuration.layer32_enabled and _has_derivatives(case.layer3_2):
        layer32_json = output / "layer3_2_nonlocal_effect_results.json"
        write_json(layer32_json, case.layer3_2.result)
        created.append(layer32_json)
        _csv_export(created, output / "layer3_2_graph_edge_metrics.csv", case.layer3_2.result.get("edge_metrics", []))
        _csv_export(created, output / "layer3_2_peri_gtv_spill_shells.csv", case.layer3_2.result.get("peri_gtv_spill_shells", []))
        _csv_export(created, output / "layer3_2_oar_biological_spill.csv", case.layer3_2.result.get("oar_biological_spill", []))
        field_source = Path(str(case.layer3_2.result.get("artifacts", {}).get("fields_path") or ""))
        if field_source.is_file():
            field_output = output / "layer3_2_fields.npz"
            shutil.copy2(field_source, field_output)
            created.append(field_output)
    return created


def _export_metrics(case, output, created) -> None:
    """Only publish requested supporting evidence from a completed run."""
    if _has_derivatives(case.layer2_1):
        _csv_export(created, output / "layer2_1_metrics.csv", case.layer2_1.result.get("harmonised_metrics", []))
        supporting = selected_supporting_outputs(
            case.layer2_1.result.get("supporting_outputs", {}),
            case.configuration.supporting_outputs_enabled,
            case.configuration.supporting_output_categories,
        )
        if supporting:
            supporting_path = output / "layer2_1_supporting_outputs.json"
            write_json(supporting_path, supporting)
            created.append(supporting_path)
        if "per_vertex_qa" in supporting:
            _csv_export(created, output / "layer2_1_per_vertex_qa.csv", normalise_vertex_records(supporting.get("per_vertex_qa", [])))
        if "oar_vertex_geometry" in supporting:
            _csv_export(created, output / "layer2_1_oar_vertex_geometry.csv", supporting.get("oar_vertex_geometry", {}).get("records", []))
        if "protocol_native_metrics" in supporting:
            path = output / "layer2_1_protocol_native_endpoints.csv"
            configured = {item["id"]: item for item in case.configuration.protocol_native_endpoints}
            rows = [{**configured.get(str(item.get("id")), {}), **item} for item in supporting["protocol_native_metrics"]]
            _csv_export(created, path, rows)


def _export_reference(case, output, created) -> None:
    """Keep supplied DVH records separate from computed metrics."""
    eclipse_import = (case.layer1.result or {}).get("eclipse_dvh_import", {})
    eclipse_audit = (case.layer1.result or {}).get("eclipse_dvh_audit", [])
    if eclipse_import or eclipse_audit:
        _csv_export(created, output / "eclipse_dvh_supplied_reference_metrics.csv", eclipse_import.get("metrics", []))
        _csv_export(created, output / "eclipse_dvh_supplied_reference_audit.csv", eclipse_audit)
        path = output / "eclipse_dvh_supplied_reference_manifest.json"
        write_json(path, eclipse_import)
        created.append(path)
    supplied_records = case.configuration.eclipse_endpoint_prefill.get("supplied_records", [])
    if supplied_records:
        _csv_export(created, output / "eclipse_dvh_configured_reference_records.csv", supplied_records)
