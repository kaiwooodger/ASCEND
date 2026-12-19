"""Load verified graph evidence and build display or export meshes in LPS millimetres."""

from __future__ import annotations

import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from skimage.measure import marching_cubes

from ascend.core.provenance import file_hash
from ascend.dicom.stored_geometry import decode_native_geometry
from ascend.models.case import ASCENDCase
from ascend.scientific.legacy import layer22_validated as validated


@dataclass
class SurfaceMesh:
    """Triangle surface expressed in DICOM patient LPS millimetres."""
    vertices_lps_mm: np.ndarray
    faces: np.ndarray


@dataclass
class Layer22ViewerData:
    """Verified stored evidence required by the read-only Spatial PVDR analysis viewer."""
    dose_gy: np.ndarray
    dose_ceiling_gy: float
    gtv_mask: np.ndarray
    vertex_union: np.ndarray
    geometry: dict[str, Any]
    gtv_mesh: SurfaceMesh
    vertex_meshes: dict[str, SurfaceMesh]
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    vertex_source: str
    dose_gradient: dict[str, Any]
    saddle_graph: dict[str, Any]


def _artifact_path(case: ASCENDCase, configured: str | Path, fallback_name: str) -> Path:
    """Locate a stored artifact after a case directory has moved."""
    path = Path(str(configured))
    if path.is_file():
        return path
    result_path = Path(case.layer1.result_path or "")
    local = result_path.parent / fallback_name
    if local.is_file():
        return local
    if result_path.parent.name:
        relocated = case.root / "validated" / result_path.parent.name / fallback_name
        if relocated.is_file():
            return relocated
    return path


def _verified_mask_archive(case: ASCENDCase) -> tuple[Any, dict[str, Any]]:
    """Resolve the validated mask archive and its export metadata."""
    layer1 = case.layer1.result or {}
    export = layer1.get("manifest", {}).get("mask_export") or {}
    path = _artifact_path(case, export.get("path", ""), "layer1_native_dose_masks.npz")
    if not path.is_file():
        raise ValueError("Validation and data preparation validated mask archive is missing.")
    if export.get("sha256") and file_hash(path) != export["sha256"]:
        raise ValueError("Validation and data preparation mask archive hash differs; 3D rendering was blocked.")
    return np.load(path, allow_pickle=False), export


def _load_verified_mask(archive: Any, export: dict[str, Any], name: str) -> np.ndarray:
    """Verify the selected mask against the digest in its manifest."""
    if name not in archive.files:
        raise ValueError(f"Validated mask is missing: {name}")
    mask = np.asarray(archive[name], dtype=bool)
    expected = export.get("structures", {}).get(name, {})
    if expected and int(mask.sum()) != int(expected.get("voxel_count", -1)):
        raise ValueError(f"Validated mask voxel count differs: {name}")
    if expected.get("mask_sha256") and validated.sha256_array(mask) != expected["mask_sha256"]:
        raise ValueError(f"Validated mask hash differs: {name}")
    return mask


def _indices_to_lps(points_zyx: np.ndarray, geometry: dict[str, Any]) -> np.ndarray:
    """Map array coordinates to patient LPS millimetres."""
    points = np.asarray(points_zyx, dtype=float)
    offsets = np.interp(points[:, 0], np.arange(len(geometry["offsets"])), geometry["offsets"])
    return (
        geometry["origin"]
        + offsets[:, None] * geometry["normal"]
        + points[:, 2, None] * geometry["spacing"][1] * geometry["row_direction"]
        + points[:, 1, None] * geometry["spacing"][0] * geometry["column_direction"]
    )


def mask_surface(mask: np.ndarray, geometry: dict[str, Any], step_size: int = 1) -> SurfaceMesh:
    """Extract a mask surface and transform voxel indices to patient LPS mm."""
    occupied = np.argwhere(mask)
    if not len(occupied):
        raise ValueError("Cannot render an empty validated mask.")
    lower = np.maximum(occupied.min(axis=0) - 1, 0)
    upper = np.minimum(occupied.max(axis=0) + 2, np.asarray(mask.shape))
    slices = tuple(slice(int(a), int(b)) for a, b in zip(lower, upper))
    cropped = np.asarray(mask[slices], dtype=np.uint8)
    vertices, faces, _normals, _values = marching_cubes(
        np.pad(cropped, 1), level=0.5, step_size=max(int(step_size), 1), allow_degenerate=False,
    )
    vertices += lower - 1
    return SurfaceMesh(
        np.ascontiguousarray(_indices_to_lps(vertices, geometry), dtype=np.float32),
        np.ascontiguousarray(faces, dtype=np.uint32),
    )


def prepare_layer22_viewer_data(case: ASCENDCase) -> Layer22ViewerData:
    """Verify Validation and data preparation artifacts and build meshes for stored Spatial PVDR analysis evidence.

    Rendering is presentation-only: masks, dose, node order, and provenance are
    hash-checked against completed runs before any surface is constructed.
    """
    result = case.layer2_2.result or {}
    if not result.get("nodes") or not result.get("edges"):
        raise ValueError("A completed Spatial PVDR analysis result is required before building the viewer.")
    manifest = (case.layer1.result or {}).get("manifest", {})
    geometry_value = manifest.get("validated_geometry")
    native_dose = manifest.get("validated_native_dose") or {}
    dose_path = _artifact_path(case, native_dose.get("path", ""), "validated_native_rtdose_float64.npy")
    if not geometry_value or not dose_path.is_file():
        raise ValueError("Validated Module 1 geometry or native dose is unavailable.")
    if native_dose.get("sha256") and file_hash(dose_path) != native_dose["sha256"]:
        raise ValueError("Validated native-dose hash differs; heatmap rendering was blocked.")
    dose = np.load(dose_path, allow_pickle=False)
    geometry = decode_native_geometry(geometry_value)
    archive, export = _verified_mask_archive(case)
    try:
        roles = case.effective_structure_roles
        gtv_name = roles.get("GTV")
        if not isinstance(gtv_name, str):
            raise ValueError("A validated GTV role is required for the 3D envelope.")
        gtv = _load_verified_mask(archive, export, gtv_name)
        selected: dict[str, np.ndarray] = {"GTV": gtv}
        aggregate_name = roles.get("VTV_H")
        if isinstance(aggregate_name, str):
            selected["VTVH"] = _load_verified_mask(archive, export, aggregate_name)
        individual_names = roles.get("VTV_H_individual", [])
        if isinstance(individual_names, list):
            for index, name in enumerate(individual_names, 1):
                selected[f"VTVH_{index:02d}"] = _load_verified_mask(archive, export, name)
    finally:
        archive.close()
    # Reuse the locked vertex preparation solely to reproduce the stored node
    # ordering.  A mismatch blocks display instead of drawing misleading edges.
    names, masks, node_source = validated.prepare_vertices(selected)
    if names != [str(item.get("node")) for item in result["nodes"]]:
        raise ValueError("Viewer vertex ordering differs from the stored Spatial PVDR analysis result.")
    vertex_source = "explicit_rtstruct_vertices" if node_source == "INDIVIDUAL_VTVH_STRUCTURES" else "connected_components_derived"
    if result.get("vertex_source") and result["vertex_source"] != vertex_source:
        raise ValueError("Viewer vertex provenance differs from the stored Spatial PVDR analysis result.")
    vertex_masks = dict(zip(names, masks))
    vertex_union = np.logical_or.reduce(masks)
    vertex_meshes = {name: mask_surface(mask, geometry) for name, mask in vertex_masks.items()}
    gtv_extent = np.ptp(np.argwhere(gtv), axis=0) + 3
    gtv_step = 2 if int(np.prod(gtv_extent)) > 4_000_000 else 1
    extensions = result.get("layer2_2_extensions") or {}
    return Layer22ViewerData(
        dose, float(np.nanmax(dose)), gtv, vertex_union, geometry, mask_surface(gtv, geometry, gtv_step),
        vertex_meshes,
        result["nodes"], result["edges"], vertex_source,
        dict(extensions.get("dose_gradient") or {}), dict(extensions.get("saddle_graph") or {}),
    )


def _write_binary_stl(mesh: SurfaceMesh, path: Path) -> None:
    """Write triangles and normals in binary STL order."""
    header = b"ASCEND Spatial PVDR analysis validated mask surface, DICOM patient LPS mm"[:80].ljust(80, b" ")
    with path.open("wb") as handle:
        handle.write(header)
        handle.write(struct.pack("<I", len(mesh.faces)))
        for start in range(0, len(mesh.faces), 100_000):
            faces = mesh.faces[start:start + 100_000]
            triangles = np.asarray(mesh.vertices_lps_mm[faces], dtype="<f4")
            normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
            lengths = np.linalg.norm(normals, axis=1)
            valid = lengths > 0
            normals[valid] /= lengths[valid, None]
            records = np.zeros(
                len(faces),
                dtype=[("normal", "<f4", (3,)), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")],
            )
            records["normal"] = normals
            records["vertices"] = triangles
            handle.write(records.tobytes())


def _capped_connection_tube(
    first_lps_mm: np.ndarray,
    second_lps_mm: np.ndarray,
    radius_mm: float = 0.85,
    sides: int = 20,
) -> SurfaceMesh:
    """Create a closed physical-scale tube between two stored graph nodes."""
    first = np.asarray(first_lps_mm, dtype=float)
    second = np.asarray(second_lps_mm, dtype=float)
    axis = second - first
    length = float(np.linalg.norm(axis))
    if not np.isfinite(length) or length <= 0:
        raise ValueError("Cannot export a zero-length Spatial PVDR analysis graph connection.")
    direction = axis / length
    helper = np.asarray([1.0, 0.0, 0.0])
    if abs(float(direction @ helper)) > 0.9:
        helper = np.asarray([0.0, 1.0, 0.0])
    radial_a = np.cross(direction, helper)
    radial_a /= np.linalg.norm(radial_a)
    radial_b = np.cross(direction, radial_a)
    angles = np.linspace(0.0, 2.0 * np.pi, max(int(sides), 3), endpoint=False)
    radial = radius_mm * (
        np.cos(angles)[:, None] * radial_a[None, :]
        + np.sin(angles)[:, None] * radial_b[None, :]
    )
    ring_size = len(radial)
    vertices = np.vstack((first + radial, second + radial, first, second))
    start_center, end_center = 2 * ring_size, 2 * ring_size + 1
    faces: list[tuple[int, int, int]] = []
    for index in range(ring_size):
        following = (index + 1) % ring_size
        faces.extend((
            (index, following, ring_size + following),
            (index, ring_size + following, ring_size + index),
            (start_center, following, index),
            (end_center, ring_size + index, ring_size + following),
        ))
    return SurfaceMesh(
        np.ascontiguousarray(vertices, dtype=np.float32),
        np.ascontiguousarray(faces, dtype=np.uint32),
    )


def _combine_surface_meshes(meshes: list[SurfaceMesh]) -> SurfaceMesh:
    """Offset face indices when joining independent surface shells."""
    if not meshes:
        raise ValueError("Cannot export an empty combined graph mesh.")
    vertices: list[np.ndarray] = []
    faces: list[np.ndarray] = []
    vertex_offset = 0
    for mesh in meshes:
        vertices.append(np.asarray(mesh.vertices_lps_mm, dtype=np.float32))
        faces.append(np.asarray(mesh.faces, dtype=np.uint32) + vertex_offset)
        vertex_offset += len(mesh.vertices_lps_mm)
    return SurfaceMesh(
        np.ascontiguousarray(np.vstack(vertices), dtype=np.float32),
        np.ascontiguousarray(np.vstack(faces), dtype=np.uint32),
    )


def full_graph_surface(data: Layer22ViewerData, connection_radius_mm: float = 0.85) -> SurfaceMesh:
    """Combine validated vertex surfaces with all stored nearest-neighbour edges."""
    node_points = {
        str(item["node"]): np.asarray(item["centroid_lps_mm"], dtype=float)
        for item in data.nodes
    }
    parts = list(data.vertex_meshes.values())
    for edge in data.edges:
        node_names = list(edge.get("nodes") or [])
        if len(node_names) != 2 or any(str(name) not in node_points for name in node_names):
            raise ValueError("Spatial PVDR analysis graph edge references an unavailable node.")
        parts.append(_capped_connection_tube(
            node_points[str(node_names[0])],
            node_points[str(node_names[1])],
            radius_mm=connection_radius_mm,
        ))
    return _combine_surface_meshes(parts)


def export_viewer_meshes(data: Layer22ViewerData, folder: str | Path) -> list[Path]:
    """Export viewer meshes from stored results without recalculation."""
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    gtv_path = target / "GTV_envelope_LPS_mm.stl"
    _write_binary_stl(data.gtv_mesh, gtv_path)
    outputs.append(gtv_path)
    vertex_files: dict[str, str] = {}
    for name, mesh in data.vertex_meshes.items():
        safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", name)
        path = target / f"{safe_name}_mask_LPS_mm.stl"
        _write_binary_stl(mesh, path)
        outputs.append(path)
        vertex_files[name] = path.name
    connection_radius_mm = 0.85
    graph_path = target / "Full_vertex_graph_connections_LPS_mm.stl"
    graph_mesh = full_graph_surface(data, connection_radius_mm)
    _write_binary_stl(graph_mesh, graph_path)
    outputs.append(graph_path)
    manifest_path = target / "layer22_mesh_manifest.json"
    manifest_path.write_text(json.dumps({
        "coordinate_system": "DICOM patient LPS",
        "units": "mm",
        "surface_definition": "marching cubes at validated native-mask 0.5 boundary",
        "gtv_envelope": gtv_path.name,
        "vertex_masks": vertex_files,
        "full_vertex_graph": graph_path.name,
        "full_vertex_graph_contents": "All validated vertex-mask surfaces plus every stored nearest-neighbour graph edge as a capped connection tube.",
        "connection_tube_radius_mm": connection_radius_mm,
        "combined_mesh_topology": "Intersecting closed shells; no Boolean union is applied. Validate/repair in the target slicer before fabrication.",
        "vertex_source": data.vertex_source,
        "nodes": data.nodes,
        "connections": data.edges,
    }, indent=2), encoding="utf-8")
    outputs.append(manifest_path)
    return outputs
