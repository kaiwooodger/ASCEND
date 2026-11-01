"""Public package interface for ``ascend.validation.volume_diagnostics``."""

from .boundary_offset import (
    effective_source_expansion_mm,
    equal_component_sphere_radius_mm,
    rank_stability_under_uniform_offset,
    volume_after_inward_offset_cc,
)
from .geometry import (
    DiagnosticConclusion,
    aggregate_component_comparison,
    contour_slice_groups,
    mask_comparison,
    overlap_metrics,
    parse_eclipse_volume_precision,
    three_volume_comparison,
)
from .service import EclipseVolumeDiagnosticService

__all__ = [
    "DiagnosticConclusion",
    "EclipseVolumeDiagnosticService",
    "aggregate_component_comparison",
    "contour_slice_groups",
    "effective_source_expansion_mm",
    "equal_component_sphere_radius_mm",
    "mask_comparison",
    "overlap_metrics",
    "parse_eclipse_volume_precision",
    "rank_stability_under_uniform_offset",
    "three_volume_comparison",
    "volume_after_inward_offset_cc",
]
