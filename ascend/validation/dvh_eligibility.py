"""Compatibility imports for ascend.core.dvh_eligibility."""

from ascend.core.dvh_eligibility import (
    DVH_ELIGIBILITY_SCHEMA_VERSION, bind_imported_dvh_rois, load_and_bind_dvh_rois, verified_identity_keys,
    imported_reference_records, require_core_dvh_endpoints, require_core_normalised_metrics,
    REQUIRED_DVH_ENDPOINTS,
)

__all__ = [
    "DVH_ELIGIBILITY_SCHEMA_VERSION", "bind_imported_dvh_rois", "load_and_bind_dvh_rois",
    "verified_identity_keys", "imported_reference_records", "require_core_dvh_endpoints",
    "require_core_normalised_metrics", "REQUIRED_DVH_ENDPOINTS",
]
