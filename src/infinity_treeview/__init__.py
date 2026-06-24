"""infinity-treeview — Public API

A lightweight, virtual-scrolling Tkinter table widget with a clean
Model / View / Hooks / Selection separation and composition-based plugins.

    from infinity_treeview import InfinityTable, HeaderCheckboxPlugin, Events

    table = InfinityTable(parent, df,
                          plugins=[HeaderCheckboxPlugin(on_change=cb)],
                          hooks={Events.BEFORE_SET_DATA: validate})
    table.pack(fill="both", expand=True)
"""
from ._version import __version__

# ── core widget + services ────────────────────────────────────────────────
from .core import (
    InfinityTable,
    TableDataModel,
    SelectionManager,
    SelectionMode,
    HookRegistry,
    Events,
    CANCEL,
    Checkbox,
    TablePlugin,
    HeaderDecorator,
    HeaderCheckboxPlugin,
    ExcelIOPlugin,
)

# ── optional GUI-free domain helpers ──────────────────────────────────────
from .domain import merge_edit_paired_columns

__all__ = [
    "__version__",
    # core
    "InfinityTable",
    "TableDataModel",
    "SelectionManager",
    "SelectionMode",
    "HookRegistry",
    "Events",
    "CANCEL",
    # reusable themed widgets
    "Checkbox",
    # plugins
    "TablePlugin",
    "HeaderDecorator",
    "HeaderCheckboxPlugin",
    "ExcelIOPlugin",
    # domain helpers
    "merge_edit_paired_columns",
]
