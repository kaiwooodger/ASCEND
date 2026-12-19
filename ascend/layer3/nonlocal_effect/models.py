"""Compatibility imports for ascend.core.nonlocal_parameters."""

from ascend.core.nonlocal_parameters import (
    LAYER32_SCHEMA_VERSION, LAYER32_ALGORITHM_VERSION, LAYER32_ARTIFACT_SCHEMA_VERSION,
    LAYER32_PARAMETER_SET_VERSION, SOURCE_MODEL, DEFAULT_PARAMETERS, resolved_parameters, parameter_rows,
)

__all__ = [
    "LAYER32_SCHEMA_VERSION", "LAYER32_ALGORITHM_VERSION", "LAYER32_ARTIFACT_SCHEMA_VERSION",
    "LAYER32_PARAMETER_SET_VERSION", "SOURCE_MODEL", "DEFAULT_PARAMETERS", "resolved_parameters",
    "parameter_rows",
]
