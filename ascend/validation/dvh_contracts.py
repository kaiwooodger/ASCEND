"""Compatibility imports for the shared DVH evidence contract."""

from ascend.core.dvh_contracts import (
    REQUIRED_DVH_ENDPOINTS,
    imported_reference_records,
    normalise_reference_name,
    reference_structure_key,
    require_core_dvh_endpoints,
    require_core_normalised_metrics,
)

__all__ = [
    "REQUIRED_DVH_ENDPOINTS", "imported_reference_records", "normalise_reference_name",
    "reference_structure_key", "require_core_dvh_endpoints", "require_core_normalised_metrics",
]
