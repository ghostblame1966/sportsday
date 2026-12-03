"""
Backward-compatible wrapper for the refactored scheduling views.
"""
from src.views.scheduling.main_window import EventSchedulingWindow
from src.views.scheduling.print_preview import open_print_preview_dialog

__all__ = ["EventSchedulingWindow", "open_print_preview_dialog"]
