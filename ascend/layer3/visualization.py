"""Compatibility imports for ascend.visualization.biology.mesh."""

from ascend.visualization.biology.mesh import (
    MESH_PIPELINE_VERSION, DEFAULT_SMOOTHING, BiologicalMeshResult, lps_to_indices, sample_scalar_field_lps,
    taubin_smooth, vertex_normals, build_biological_mesh,
)

__all__ = [
    "MESH_PIPELINE_VERSION", "DEFAULT_SMOOTHING", "BiologicalMeshResult", "lps_to_indices",
    "sample_scalar_field_lps", "taubin_smooth", "vertex_normals", "build_biological_mesh",
]
