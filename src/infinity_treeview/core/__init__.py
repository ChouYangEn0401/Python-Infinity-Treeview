"""Framework-agnostic core for the Infinity virtual-scroll table.

Everything in ``core/`` is portable: it depends only on tkinter + pandas and has
no knowledge of any host application. Application-specific behaviour is injected
via hooks, callbacks and plugins.
"""
from .hooks import CANCEL, Events, HookRegistry
from .model import TableDataModel
from .selection import SelectionManager, SelectionMode
from .table import InfinityTable
from .widgets import Checkbox
from .plugins import (
    ExcelIOPlugin,
    HeaderCheckboxPlugin,
    HeaderDecorator,
    TablePlugin,
)

__all__ = [
    "InfinityTable",
    "TableDataModel",
    "SelectionManager",
    "SelectionMode",
    "HookRegistry",
    "Events",
    "CANCEL",
    "Checkbox",
    "TablePlugin",
    "HeaderDecorator",
    "HeaderCheckboxPlugin",
    "ExcelIOPlugin",
]
