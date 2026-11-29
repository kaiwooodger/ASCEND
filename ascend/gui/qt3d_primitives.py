"""Qt-owned surface buffers and materials shared by physical and biology viewers.

No dose or biological quantities are calculated here. Buffer packing and face
normal ordering are retained from the physical viewer. All entities and buffers
belong to the supplied Qt parent and must be created on its owning thread.
"""
from __future__ import annotations

from typing import Any, Protocol

import numpy as np
from PySide6.Qt3DCore import Qt3DCore
from PySide6.Qt3DExtras import Qt3DExtras
from PySide6.Qt3DRender import Qt3DRender
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QColor


class SurfaceGeometry(Protocol):
    """Read-only structural mesh contract: LPS mm vertices and triangle indices."""
    vertices_lps_mm: np.ndarray
    faces: np.ndarray


def vertex_normals(vertices: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Accumulate unit face normals in source order; degenerate faces contribute zero."""
    normals = np.zeros_like(vertices, dtype=np.float32)
    triangles = vertices[faces]
    face_normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    lengths = np.linalg.norm(face_normals, axis=1)
    valid_faces = lengths > 0
    face_normals[valid_faces] /= lengths[valid_faces, None]
    for corner in range(3):
        np.add.at(normals, faces[:, corner], face_normals)
    lengths = np.linalg.norm(normals, axis=1)
    valid = lengths > 0
    normals[valid] /= lengths[valid, None]
    return np.ascontiguousarray(normals, dtype=np.float32)



def mesh_renderer(mesh: SurfaceGeometry, parent: Any) -> Any:
    """Pack float32 positions/normals and uint32 triangles into parent-owned buffers."""
    vertices = np.ascontiguousarray(mesh.vertices_lps_mm, dtype=np.float32)
    packed = np.ascontiguousarray(np.column_stack((vertices, vertex_normals(vertices, mesh.faces))), dtype=np.float32)
    indices = np.ascontiguousarray(mesh.faces.reshape(-1), dtype=np.uint32)
    geometry = Qt3DCore.QGeometry(parent)
    vertex_buffer = Qt3DCore.QBuffer(geometry); vertex_buffer.setData(QByteArray(packed.tobytes()))
    position = Qt3DCore.QAttribute(geometry)
    position.setName(Qt3DCore.QAttribute.defaultPositionAttributeName())
    position.setVertexBaseType(Qt3DCore.QAttribute.Float); position.setVertexSize(3)
    position.setAttributeType(Qt3DCore.QAttribute.VertexAttribute); position.setBuffer(vertex_buffer)
    position.setByteOffset(0); position.setByteStride(24); position.setCount(len(vertices))
    normal = Qt3DCore.QAttribute(geometry)
    normal.setName(Qt3DCore.QAttribute.defaultNormalAttributeName())
    normal.setVertexBaseType(Qt3DCore.QAttribute.Float); normal.setVertexSize(3)
    normal.setAttributeType(Qt3DCore.QAttribute.VertexAttribute); normal.setBuffer(vertex_buffer)
    normal.setByteOffset(12); normal.setByteStride(24); normal.setCount(len(vertices))
    index_buffer = Qt3DCore.QBuffer(geometry); index_buffer.setData(QByteArray(indices.tobytes()))
    index = Qt3DCore.QAttribute(geometry)
    index.setVertexBaseType(Qt3DCore.QAttribute.UnsignedInt); index.setAttributeType(Qt3DCore.QAttribute.IndexAttribute)
    index.setBuffer(index_buffer); index.setCount(len(indices))
    geometry.addAttribute(position); geometry.addAttribute(normal); geometry.addAttribute(index)
    renderer = Qt3DRender.QGeometryRenderer(parent)
    renderer.setGeometry(geometry); renderer.setPrimitiveType(Qt3DRender.QGeometryRenderer.Triangles)
    renderer.setVertexCount(len(indices))
    return renderer



def material(parent: Any, color: QColor, alpha: float = 1.0) -> Any:
    """Return the existing Phong material, preserving alpha and lighting properties."""
    material = Qt3DExtras.QPhongAlphaMaterial(parent) if alpha < 1.0 else Qt3DExtras.QPhongMaterial(parent)
    if alpha < 1.0:
        material.setAlpha(alpha)
    material.setDiffuse(color); material.setAmbient(color.darker(145))
    material.setSpecular(QColor("#dbeafe")); material.setShininess(25.0)
    return material

