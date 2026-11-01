"""Process-wide test cleanup for native Qt resources."""

from __future__ import annotations

import sys


def pytest_sessionfinish() -> None:
    """Destroy the shared QApplication before Python tears modules down."""
    if "PySide6.QtWidgets" not in sys.modules:
        return
    from PySide6.QtCore import QCoreApplication, QEvent, QThreadPool
    from PySide6.QtWidgets import QApplication

    application = QApplication.instance()
    if application is None:
        return
    QThreadPool.globalInstance().waitForDone(30_000)
    for widget in application.topLevelWidgets():
        widget.close()
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    application.processEvents()
    application.quit()
    application.shutdown()
