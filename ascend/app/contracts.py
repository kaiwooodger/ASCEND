"""Narrow application callbacks used by workflow services.

The controller owns state, logging and invalidation. Services receive these
operations explicitly; they never import or construct the GUI or controller.
"""
from collections.abc import Callable

Invalidate = Callable[[list[str], str], None]
LogEvent = Callable[[str, str, str, str], None]
