"""TPS endpoint requirements shared by parsing and ROI identity binding.

D2 and D95 completeness is an ingestion gate, not agreement with a planning
system. This module reads already parsed records and has no parser dependency.
"""
from __future__ import annotations

import re
from typing import Any

REQUIRED_DVH_ENDPOINTS = frozenset({"D2", "D95"})


def normalise_reference_name(value: str) -> str:
    """Retain the existing case-insensitive alphanumeric matching key."""
    return re.sub(r"[^A-Z0-9]+", "", value.upper())



def _record_dict(value: Any) -> dict[str, Any]:
    """Accept imported record objects and their serialised mapping representation."""
    return value.to_dict() if hasattr(value, "to_dict") else dict(value)



def imported_reference_records(imported: dict[str, Any]) -> list[dict[str, Any]]:
    """Return imported reference records in one serialisable representation."""
    return [_record_dict(item) for item in imported.get("records", [])]



def reference_structure_key(record: dict[str, Any]) -> tuple[Any, ...]:
    """Group by explicit ROI identity where supplied; otherwise use the name key."""
    case_id = normalise_reference_name(str(record.get("case_id") or ""))
    uid = str(record.get("rtstruct_uid") or "")
    number = record.get("roi_number")
    if uid and number is not None:
        return case_id, "identity", uid, int(number)
    return case_id, "name", normalise_reference_name(str(record.get("roi_name") or ""))



def require_core_dvh_endpoints(imported: dict[str, Any]) -> None:
    """Reject every imported structure DVH that lacks valid D2 or D95 data."""
    records = imported_reference_records(imported)
    if not records:
        raise ValueError("TPS_DVH_EMPTY: the imported source contains no usable structure DVH records.")
    grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
    for record in records:
        grouped.setdefault(reference_structure_key(record), []).append(record)

    failures: list[str] = []
    for group in grouped.values():
        valid_endpoints = {
            str(item.get("endpoint") or "")
            for item in group
            if item.get("import_status") == "valid"
        }
        missing = sorted(REQUIRED_DVH_ENDPOINTS - valid_endpoints)
        if missing:
            name = str(group[0].get("roi_name") or f"ROI {group[0].get('roi_number')}")
            failures.append(f"{name}: missing valid {', '.join(missing)}")
    if failures:
        raise ValueError(
            "TPS_DVH_REQUIRED_ENDPOINTS: every imported structure DVH must contain valid D2% and D95% dose "
            f"endpoints; {'; '.join(failures)}."
        )



def require_core_normalised_metrics(metrics: list[dict[str, Any]]) -> None:
    """Apply the D2/D95 contract to normalised Eclipse text metrics."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for metric in metrics:
        grouped.setdefault(normalise_reference_name(str(metric.get("original_structure") or "")), []).append(metric)
    if not grouped:
        raise ValueError("TPS_DVH_EMPTY: the imported source contains no usable structure DVH metrics.")
    failures: list[str] = []
    for group in grouped.values():
        supplied = {str(item.get("metric") or "") for item in group}
        missing = sorted(REQUIRED_DVH_ENDPOINTS - supplied)
        if missing:
            failures.append(f"{group[0].get('original_structure')}: missing valid {', '.join(missing)}")
    if failures:
        raise ValueError(
            "TPS_DVH_REQUIRED_ENDPOINTS: every imported structure DVH must contain valid D2% and D95% dose "
            f"endpoints; {'; '.join(failures)}."
        )

