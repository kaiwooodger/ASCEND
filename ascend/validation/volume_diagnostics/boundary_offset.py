"""Effective boundary-offset calculations for structure-volume diagnostics.

These functions do not infer an undisclosed treatment-planning-system mask.
They express a volume difference as the exact radial difference between equal-
volume spherical components under a declared model.  Positive offsets mean the
source representation is effectively expanded relative to the reference.
"""

from __future__ import annotations

import math
from typing import Any, Iterable


def _positive_volume(volume_cc: float, label: str) -> float:
    value = float(volume_cc)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{label} must be finite and greater than zero.")
    return value


def _positive_component_count(component_count: int) -> int:
    value = int(component_count)
    if value != component_count or value <= 0:
        raise ValueError("component_count must be a positive integer.")
    return value


def equal_component_sphere_radius_mm(volume_cc: float, component_count: int) -> float:
    """Return the radius of each of N equal spheres having the stated total volume."""
    volume = _positive_volume(volume_cc, "volume_cc")
    count = _positive_component_count(component_count)
    per_component_mm3 = volume * 1000.0 / count
    return (3.0 * per_component_mm3 / (4.0 * math.pi)) ** (1.0 / 3.0)


def effective_source_expansion_mm(
    source_volume_cc: float,
    reference_volume_cc: float,
    component_count: int,
) -> float:
    """Return the signed equal-sphere boundary expansion of source versus reference.

    This is an exact transformation under the equal-component-sphere model:
    ``radius(source/N) - radius(reference/N)``.  It is not a measured surface
    displacement and must not be presented as the proprietary Eclipse rule.
    """
    source_radius = equal_component_sphere_radius_mm(source_volume_cc, component_count)
    reference_radius = equal_component_sphere_radius_mm(reference_volume_cc, component_count)
    return source_radius - reference_radius


def volume_after_inward_offset_cc(
    source_volume_cc: float,
    component_count: int,
    inward_offset_mm: float,
) -> float:
    """Apply a uniform inward radial offset under the equal-sphere model."""
    radius = equal_component_sphere_radius_mm(source_volume_cc, component_count)
    offset = float(inward_offset_mm)
    if not math.isfinite(offset):
        raise ValueError("inward_offset_mm must be finite.")
    corrected_radius = radius - offset
    if corrected_radius <= 0.0:
        return 0.0
    count = _positive_component_count(component_count)
    return count * 4.0 * math.pi * corrected_radius**3 / 3.0 / 1000.0


def _normalise_items(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    output = []
    labels: set[str] = set()
    for item in items:
        label = str(item["label"])
        if label in labels:
            raise ValueError(f"Duplicate rank label: {label}")
        labels.add(label)
        volume = _positive_volume(item["volume_cc"], f"volume_cc for {label}")
        count = _positive_component_count(item["component_count"])
        output.append({
            "label": label,
            "volume_cc": volume,
            "component_count": count,
            "radius_mm": equal_component_sphere_radius_mm(volume, count),
        })
    if len(output) < 2:
        raise ValueError("At least two items are required for a ranking analysis.")
    return output


def _rank_order(items: list[dict[str, Any]], offset_mm: float) -> list[str]:
    values = [
        (
            volume_after_inward_offset_cc(item["volume_cc"], item["component_count"], offset_mm),
            item["label"],
        )
        for item in items
    ]
    return [label for _, label in sorted(values, key=lambda value: (-value[0], value[1]))]


def rank_stability_under_uniform_offset(
    items: Iterable[dict[str, Any]],
    minimum_offset_mm: float,
    maximum_offset_mm: float,
) -> dict[str, Any]:
    """Prove whether descending volume ranks change anywhere in an offset interval.

    Pairwise crossings are solved analytically after taking the cube root of
    ``N * (r - offset)^3``.  The interval must remain below every component
    radius so that no structure collapses to zero volume.
    """
    records = _normalise_items(items)
    minimum = float(minimum_offset_mm)
    maximum = float(maximum_offset_mm)
    if not (math.isfinite(minimum) and math.isfinite(maximum) and 0.0 <= minimum <= maximum):
        raise ValueError("Offset interval must be finite, non-negative, and ordered.")
    smallest_radius = min(item["radius_mm"] for item in records)
    if maximum >= smallest_radius:
        raise ValueError("Offset interval reaches component collapse; rank proof is undefined.")

    crossings = []
    for first_index, first in enumerate(records):
        for second in records[first_index + 1:]:
            first_scale = first["component_count"] ** (1.0 / 3.0)
            second_scale = second["component_count"] ** (1.0 / 3.0)
            denominator = first_scale - second_scale
            if abs(denominator) <= 1.0e-12:
                continue
            crossing = (
                first_scale * first["radius_mm"]
                - second_scale * second["radius_mm"]
            ) / denominator
            if minimum <= crossing <= maximum:
                crossings.append({
                    "first": first["label"],
                    "second": second["label"],
                    "offset_mm": crossing,
                })

    lower_order = _rank_order(records, minimum)
    upper_order = _rank_order(records, maximum)
    return {
        "minimum_offset_mm": minimum,
        "maximum_offset_mm": maximum,
        "minimum_component_radius_mm": smallest_radius,
        "rank_order_at_minimum": lower_order,
        "rank_order_at_maximum": upper_order,
        "pairwise_crossings_in_interval": crossings,
        "rank_order_stable_for_every_offset_in_interval": not crossings and lower_order == upper_order,
        "proof_method": "analytic pairwise crossing of equal-component-sphere offset-volume functions",
    }
