"""Camera controls shared by the two active PyVista field viewers."""
from __future__ import annotations

from typing import Any, Protocol

import numpy as np
import pyvista as pv
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QWidget


class SceneCamera(Protocol):
    """Controls common to the patient-oriented Qt3D and PyVista scenes."""

    def set_view(self, name: str, /) -> None:
        """Select an anatomical or perspective view."""

    def zoom_by(self, factor: float) -> None:
        """Scale camera distance."""

    def rotate_by(self, degrees: float) -> None:
        """Rotate about the focal point."""


class PyVistaScene(QWidget):
    """Update a PyVista camera and let the owning widget capture the frame."""

    empty_message = "No validated biological volume"
    linkedPanRequested = Signal(float, float)
    linkedRotationRequested = Signal(float)

    def __init__(self) -> None:
        """Initialise shared image and drag state before either scene loads."""
        super().__init__()
        self.setMouseTracking(True)
        self._plotter: pv.Plotter | None = None
        self._image: QImage | None = None
        self._drag_position: QPoint | None = None
        self._drag_button: Qt.MouseButton | None = None

    def _schedule_interactive_capture(self) -> None:
        """Capture immediately unless the scene uses a rendering timer."""
        self._capture()

    def _capture(self) -> None:
        """Render the current scene using the widget's capture policy."""
        raise NotImplementedError

    def set_view(self, name: str) -> None:
        """Choose the same orthogonal axes for both biological displays."""
        if self._plotter is None:
            return
        if name == "axial":
            self._plotter.view_xy()
        elif name == "sagittal":
            self._plotter.view_yz()
        elif name == "coronal":
            self._plotter.view_xz()
        else:
            self._plotter.view_isometric()
        self._capture()

    def zoom_by(self, factor: float) -> None:
        """Invert the UI distance factor for VTK camera magnification."""
        if self._plotter is None or factor <= 0:
            return
        self._plotter.camera.Zoom(1.0 / float(factor))
        self._capture()

    def rotate_by(self, degrees: float) -> None:
        """Rotate in degrees around the camera focal point."""
        if self._plotter is None:
            return
        self._plotter.camera.Azimuth(float(degrees))
        self._capture()

    def pan_by(self, x_pixels: float, y_pixels: float) -> None:
        """Pan a linked scene and redraw immediately."""
        self._pan(x_pixels, y_pixels)
        if self._plotter is not None:
            self._capture()

    def _pan(self, x_pixels: float, y_pixels: float) -> None:
        """Translate eye and target together in the current camera plane."""
        if self._plotter is None:
            return
        position = np.asarray(self._plotter.camera.position, dtype=float)
        focal = np.asarray(self._plotter.camera.focal_point, dtype=float)
        up = np.asarray(self._plotter.camera.up, dtype=float)
        up /= max(float(np.linalg.norm(up)), 1.0e-12)
        view = focal - position
        distance = max(float(np.linalg.norm(view)), 1.0e-6)
        view /= distance
        right = np.cross(view, up)
        right /= max(float(np.linalg.norm(right)), 1.0e-12)
        shift = (-float(x_pixels) * right + float(y_pixels) * up) * distance * 0.0015
        self._plotter.camera.position = tuple(position + shift)
        self._plotter.camera.focal_point = tuple(focal + shift)

    def paintEvent(self, _event: Any) -> None:
        """Paint the last captured frame or the empty state."""
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#071a38"))
        if self._image is None:
            painter.setPen(QColor("#d6e2ef"))
            painter.drawText(self.rect(), Qt.AlignCenter, self.empty_message)
        else:
            painter.drawImage(self.rect(), self._image)

    def mousePressEvent(self, event: Any) -> None:
        """Begin a rotation or pan with the initiating button."""
        if event.button() in {Qt.LeftButton, Qt.MiddleButton}:
            self._drag_position = event.position().toPoint()
            self._drag_button = event.button()
            event.accept()

    def mouseMoveEvent(self, event: Any) -> None:
        """Apply the drag in screen pixels before requesting a frame."""
        if self._drag_position is None or self._plotter is None:
            return
        current = event.position().toPoint()
        delta = current - self._drag_position
        self._drag_position = current
        if self._drag_button == Qt.LeftButton:
            self._plotter.camera.Azimuth(float(-delta.x()) * 0.5)
            self._plotter.camera.Elevation(float(delta.y()) * 0.5)
            self._plotter.camera.OrthogonalizeViewUp()
            self.linkedRotationRequested.emit(float(-delta.x()) * 0.5)
        else:
            self._pan(delta.x(), delta.y())
            self.linkedPanRequested.emit(float(delta.x()), float(delta.y()))
        self._schedule_interactive_capture()
        event.accept()

    def mouseReleaseEvent(self, event: Any) -> None:
        """Clear the drag state when the button is released."""
        if event.button() in {Qt.LeftButton, Qt.MiddleButton}:
            self._drag_position = None
            self._drag_button = None
            event.accept()

    def closeEvent(self, event: Any) -> None:
        """Release the off-screen VTK window before closing Qt."""
        if self._plotter is not None:
            self._plotter.close()
            self._plotter = None
        super().closeEvent(event)
