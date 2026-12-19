"""Explicit, bounded physical RTDOSE interpolation onto a validated dose lattice.

This is grid resampling in a shared or explicitly attested identity coordinate
system, not image registration or clinical dose accumulation. All coordinates
are DICOM patient millimetres.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from scipy.ndimage import map_coordinates


DOSE_RESAMPLING_VERSION = "ASCEND-physical-dose-trilinear-v1"
MAX_EDGE_EXTRAPOLATION_VOXELS = 0.5
MAX_EXTRAPOLATED_TARGET_FRACTION = 0.02


class DoseResamplingError(ValueError):
    """Reject a geometry or coverage that cannot be interpolated safely."""


def _vector(geometry: dict[str, Any], key: str, size: int) -> np.ndarray:
    try:
        value = np.asarray(geometry.get(key), dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise DoseResamplingError(f"AUXILIARY_COMPONENT_RESAMPLING_GEOMETRY_INVALID: {key}") from exc
    if value.shape != (size,) or not np.isfinite(value).all():
        raise DoseResamplingError(f"AUXILIARY_COMPONENT_RESAMPLING_GEOMETRY_INVALID: {key}")
    return value


def resample_physical_dose_to_primary(
    source_dose_gy: np.ndarray,
    source_geometry: dict[str, Any],
    target_geometry: dict[str, Any],
    output_path: str | Path,
    *,
    allow_attested_identity_frame: bool = False,
    required_roi_mask: np.ndarray | None = None,
    availability_path: str | Path | None = None,
) -> tuple[np.memmap, dict[str, Any]]:
    """Trilinearly interpolate in patient coordinates, with bounded nearest-edge support.

    At most half a source voxel may lie outside each source-grid axis, and at
    most 2% of target voxels may need that edge rule. Larger coverage gaps
    fail. Explicit ROI-scoped mode instead requires every selected analysis
    voxel inside the source grid and marks the uncovered exterior unavailable.
    """
    source, source_shape, target_shape, roi_scoped, required_roi_mask = _validate_dose_grids(source_dose_gy, source_geometry, target_geometry, required_roi_mask, availability_path)
    source_frame = str(source_geometry.get("frame_of_reference_uid") or "")
    target_frame = str(target_geometry.get("frame_of_reference_uid") or "")
    if not source_frame or not target_frame or (
        source_frame != target_frame and not allow_attested_identity_frame
    ):
        raise DoseResamplingError(
            "AUXILIARY_COMPONENT_RESAMPLING_FRAME_MISMATCH: resampling requires an identical "
            "FrameOfReferenceUID or an explicit same-CT identity attestation; ASCEND performs no registration."
        )

    source_origin = _vector(source_geometry, "origin", 3)
    target_origin = _vector(target_geometry, "origin", 3)
    source_column_axis = _vector(source_geometry, "row_dir", 3)
    source_row_axis = _vector(source_geometry, "col_dir", 3)
    source_normal = _vector(source_geometry, "normal", 3)
    target_column_axis = _vector(target_geometry, "row_dir", 3)
    target_row_axis = _vector(target_geometry, "col_dir", 3)
    target_normal = _vector(target_geometry, "normal", 3)
    source_spacing = _vector(source_geometry, "spacing", 2)
    target_spacing = _vector(target_geometry, "spacing", 2)
    source_offsets = _vector(source_geometry, "offsets", source_shape[0])
    target_offsets = _vector(target_geometry, "offsets", target_shape[0])
    if np.any(source_spacing <= 0) or np.any(target_spacing <= 0) or not (
        np.all(np.diff(source_offsets) > 0) or np.all(np.diff(source_offsets) < 0)
    ):
        raise DoseResamplingError("AUXILIARY_COMPONENT_RESAMPLING_GEOMETRY_INVALID")

    origin_delta = target_origin - source_origin
    rows = np.arange(target_shape[1], dtype=np.float64)[:, None]
    columns = np.arange(target_shape[2], dtype=np.float64)[None, :]
    target_row_step = target_row_axis * target_spacing[0]
    target_column_step = target_column_axis * target_spacing[1]

    def coordinate_terms(axis: np.ndarray, divisor: float) -> tuple[float, float, float, float]:
        return (
            float(np.dot(origin_delta, axis) / divisor),
            float(np.dot(target_normal, axis) / divisor),
            float(np.dot(target_row_step, axis) / divisor),
            float(np.dot(target_column_step, axis) / divisor),
        )

    x_terms = coordinate_terms(source_column_axis, float(source_spacing[1]))
    y_terms = coordinate_terms(source_row_axis, float(source_spacing[0]))
    z_terms = coordinate_terms(source_normal, 1.0)
    ascending = source_offsets[0] < source_offsets[-1]
    interpolation_offsets = source_offsets if ascending else source_offsets[::-1]
    interpolation_indices = np.arange(source_shape[0], dtype=np.float64)
    if not ascending:
        interpolation_indices = interpolation_indices[::-1]
    offset_min, offset_max = float(interpolation_offsets[0]), float(interpolation_offsets[-1])
    limits_mm = np.asarray([
        MAX_EDGE_EXTRAPOLATION_VOXELS * abs(float(source_offsets[1] - source_offsets[0])),
        MAX_EDGE_EXTRAPOLATION_VOXELS * float(source_spacing[0]),
        MAX_EDGE_EXTRAPOLATION_VOXELS * float(source_spacing[1]),
    ])
    max_outside_mm = np.zeros(3, dtype=np.float64)
    outside_count = 0
    touched_faces: set[str] = set()
    boundary_dose = {
        "z_first": float(source[0].max()), "z_last": float(source[-1].max()),
        "y_first": float(source[:, 0].max()), "y_last": float(source[:, -1].max()),
        "x_first": float(source[:, :, 0].max()), "x_last": float(source[:, :, -1].max()),
    }
    target = np.lib.format.open_memmap(Path(output_path), mode="w+", dtype=np.float32, shape=target_shape)
    availability = (
        np.lib.format.open_memmap(Path(availability_path), mode="w+", dtype=np.uint8, shape=target_shape)
        if roi_scoped else None
    )
    minimum, maximum = float("inf"), 0.0
    try:
        for frame_index, offset in enumerate(target_offsets):
            x = x_terms[0] + offset * x_terms[1] + rows * x_terms[2] + columns * x_terms[3]
            y = y_terms[0] + offset * y_terms[1] + rows * y_terms[2] + columns * y_terms[3]
            z_mm = z_terms[0] + offset * z_terms[1] + rows * z_terms[2] + columns * z_terms[3]
            z_mm = np.broadcast_to(z_mm, (target_shape[1], target_shape[2]))
            x = np.broadcast_to(x, z_mm.shape)
            y = np.broadcast_to(y, z_mm.shape)
            outside_z_low = np.maximum(offset_min - z_mm, 0.0)
            outside_z_high = np.maximum(z_mm - offset_max, 0.0)
            outside_y_low = np.maximum(-y, 0.0) * source_spacing[0]
            outside_y_high = np.maximum(y - (source_shape[1] - 1), 0.0) * source_spacing[0]
            outside_x_low = np.maximum(-x, 0.0) * source_spacing[1]
            outside_x_high = np.maximum(x - (source_shape[2] - 1), 0.0) * source_spacing[1]
            overshoot = np.asarray([
                float(max(outside_z_low.max(), outside_z_high.max())),
                float(max(outside_y_low.max(), outside_y_high.max())),
                float(max(outside_x_low.max(), outside_x_high.max())),
            ])
            max_outside_mm = np.maximum(max_outside_mm, overshoot)
            if not roi_scoped and np.any(max_outside_mm > limits_mm + 1.0e-4):
                raise DoseResamplingError(
                    "AUXILIARY_COMPONENT_RESAMPLING_COVERAGE_INSUFFICIENT: the primary grid extends "
                    "more than half a source voxel beyond the cERT grid."
                )
            outside = (
                (outside_z_low > 1.0e-6) | (outside_z_high > 1.0e-6)
                | (outside_y_low > 1.0e-6) | (outside_y_high > 1.0e-6)
                | (outside_x_low > 1.0e-6) | (outside_x_high > 1.0e-6)
            )
            if roi_scoped and np.any(outside & required_roi_mask[frame_index]):
                raise DoseResamplingError(
                    "AUXILIARY_COMPONENT_ROI_COVERAGE_INSUFFICIENT: a selected Module 3 ROI "
                    "extends outside the cERT RTDOSE grid."
                )
            outside_count += int(np.count_nonzero(outside))
            if not roi_scoped and outside_count > MAX_EXTRAPOLATED_TARGET_FRACTION * int(np.prod(target_shape)):
                raise DoseResamplingError(
                    "AUXILIARY_COMPONENT_RESAMPLING_COVERAGE_INSUFFICIENT: more than 2% of primary "
                    "voxels require edge extrapolation."
                )
            for present, face in (
                (outside_z_low.any(), "z_first" if ascending else "z_last"),
                (outside_z_high.any(), "z_last" if ascending else "z_first"),
                (outside_y_low.any(), "y_first"), (outside_y_high.any(), "y_last"),
                (outside_x_low.any(), "x_first"), (outside_x_high.any(), "x_last"),
            ):
                if present:
                    touched_faces.add(face)
            z = np.interp(z_mm.ravel(), interpolation_offsets, interpolation_indices).reshape(z_mm.shape)
            coordinates = np.asarray([z, y, x], dtype=np.float64)
            sampled = map_coordinates(source, coordinates, order=1, mode="nearest", prefilter=False)
            if roi_scoped:
                # Numeric placeholder required by finite-array storage; not a dose.
                sampled[outside] = 0.0
                availability[frame_index] = np.logical_not(outside)
            if not np.isfinite(sampled).all() or np.any(sampled < 0):
                raise DoseResamplingError("AUXILIARY_COMPONENT_RESAMPLING_OUTPUT_DOSE_INVALID")
            target[frame_index] = sampled
            minimum = min(minimum, float(sampled.min()))
            maximum = max(maximum, float(sampled.max()))
    except BaseException:
        target._mmap.close()
        if availability is not None:
            availability._mmap.close()
        raise
    target.flush()
    if availability is not None:
        availability.flush()
        availability._mmap.close()
    qa = {
        "algorithm_version": DOSE_RESAMPLING_VERSION,
        "method": "trilinear_patient_coordinate_interpolation",
        "edge_rule": "unavailable_outside_source_grid" if roi_scoped else "nearest_boundary_within_half_source_voxel",
        "coverage_mode": "selected_module3_rois_only" if roi_scoped else "full_primary_grid",
        "outside_source_numeric_placeholder_gy": 0.0 if roi_scoped else None,
        "outside_source_values_interpretable": False if roi_scoped else None,
        "selected_roi_unavailable_voxels": 0 if roi_scoped else None,
        "registration": (
            "user_attested_identity_coordinates_no_registration"
            if source_frame != target_frame else "none_same_frame_of_reference_uid_required"
        ),
        "source_frame_of_reference_uid": source_frame,
        "target_frame_of_reference_uid": target_frame,
        "source_shape_zyx": list(source_shape),
        "target_shape_zyx": list(target_shape),
        "source_spacing_zyx_mm": list(source_geometry["spacing_zyx_mm"]),
        "target_spacing_zyx_mm": list(target_geometry["spacing_zyx_mm"]),
        "source_geometry_hash": None,
        "target_geometry_hash": None,
        "extrapolated_target_voxels": 0 if roi_scoped else outside_count,
        "extrapolated_target_fraction": 0.0 if roi_scoped else outside_count / float(np.prod(target_shape)),
        "unavailable_target_voxels": outside_count if roi_scoped else 0,
        "unavailable_target_fraction": outside_count / float(np.prod(target_shape)) if roi_scoped else 0.0,
        "maximum_extrapolation_zyx_mm": max_outside_mm.tolist(),
        "maximum_allowed_extrapolation_zyx_mm": None if roi_scoped else limits_mm.tolist(),
        "touched_source_faces": sorted(touched_faces),
        "maximum_dose_on_touched_source_faces_gy": max((boundary_dose[face] for face in touched_faces), default=0.0),
        "output_minimum_dose_gy": minimum,
        "output_maximum_dose_gy": maximum,
        "clinical_validation": "not_established_research_only",
    }
    return target, qa


def _validate_dose_grids(source_dose_gy, source_geometry, target_geometry, required_roi_mask, availability_path):
    """Validate shape and ROI coverage before checking the dose values or frame identity."""
    source = np.asarray(source_dose_gy, dtype=np.float32)
    source_shape = tuple(map(int, source_geometry.get("shape") or ()))
    target_shape = tuple(map(int, target_geometry.get("shape") or ()))
    if source.ndim != 3 or source.shape != source_shape or len(target_shape) != 3 or min(target_shape) < 2:
        raise DoseResamplingError("AUXILIARY_COMPONENT_RESAMPLING_SHAPE_INVALID")
    roi_scoped = required_roi_mask is not None
    if roi_scoped:
        required_roi_mask = np.asarray(required_roi_mask, dtype=bool)
        if required_roi_mask.shape != target_shape or not required_roi_mask.any() or availability_path is None:
            raise DoseResamplingError("AUXILIARY_COMPONENT_ROI_COVERAGE_MASK_INVALID")
    if not np.isfinite(source).all() or np.any(source < 0):
        raise DoseResamplingError("AUXILIARY_COMPONENT_RESAMPLING_SOURCE_DOSE_INVALID")
    return source, source_shape, target_shape, roi_scoped, required_roi_mask
