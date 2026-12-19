"""Compatibility imports for ascend.core.schemas."""

from ascend.core.schemas import (
    REFERENCE_SCHEMA_VERSION, COMPARISON_SCHEMA_VERSION, SUMMARY_SCHEMA_VERSION, ACCEPTANCE_CRITERION_VERSION,
    PLANNED_ENDPOINTS, MATCHING_STATUSES, COMPARISON_STATUSES, ReferenceImportError, AcceptanceCriteria,
    ReferenceRecord, MatchResult,
)

__all__ = [
    "REFERENCE_SCHEMA_VERSION", "COMPARISON_SCHEMA_VERSION", "SUMMARY_SCHEMA_VERSION",
    "ACCEPTANCE_CRITERION_VERSION", "PLANNED_ENDPOINTS", "MATCHING_STATUSES", "COMPARISON_STATUSES",
    "ReferenceImportError", "AcceptanceCriteria", "ReferenceRecord", "MatchResult",
]
