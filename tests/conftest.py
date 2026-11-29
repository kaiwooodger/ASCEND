"""Release test-owned Qt widgets between cases and the application at session exit."""

from __future__ import annotations

import sys

import pytest


@pytest.fixture(autouse=True)
def release_test_widgets():
    """Prevent closed windows accumulating across tests and repeated stylesheet updates.

    Qt close() hides a window without destroying it. Deferred deletion is drained
    after each test, while the shared QApplication remains available for the next
    case. Scientific arrays and persisted case artifacts are not touched.
    """
    yield
    if "PySide6.QtWidgets" not in sys.modules:
        return
    from PySide6.QtCore import QCoreApplication, QEvent, QThreadPool
    from PySide6.QtWidgets import QApplication

    application = QApplication.instance()
    if application is None:
        return
    assert QThreadPool.globalInstance().waitForDone(30_000), "Qt workers did not finish during test cleanup"
    for widget in application.topLevelWidgets():
        widget.close()
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    application.processEvents()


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
