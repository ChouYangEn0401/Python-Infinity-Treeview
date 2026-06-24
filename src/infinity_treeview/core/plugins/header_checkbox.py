"""HeaderCheckboxPlugin — a checkbox above every column + a 全選 toggle.

A *plugin* (composition), not a mixin, so it never overrides the table's grid
math. It only:

* becomes the table's :class:`HeaderDecorator` (renders the top checkbox band)
* adds a "全選" checkbox to the toolbar
* fires ``ON_HEADER_CHECKBOX_CHANGE(col, is_checked)`` — **only on real state
  changes** (so ``set_all`` emits one event per column that actually flipped).

Veto support: a ``BEFORE_HEADER_CHECKBOX`` hook may return False/CANCEL to
reject a toggle (the checkbox reverts).
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable, Dict, Optional

from ..hooks import CANCEL, Events
from ..widgets import Checkbox
from .base import HeaderDecorator, TablePlugin


class HeaderCheckboxPlugin(TablePlugin, HeaderDecorator):
    HEADER_BG = "#dddddd"

    def __init__(self, on_change: Optional[Callable[[str, bool], None]] = None,
                 select_all_text: str = "全選"):
        self.table = None
        self.select_all_text = select_all_text
        self._on_change_ctor = on_change

        self._vars: Dict[str, tk.BooleanVar] = {}
        self._cells: list[tk.Widget] = []
        self._select_all_var = tk.BooleanVar(value=False)
        self._select_all_chk: Optional[Checkbox] = None
        self._suspend = False  # guard against select-all re-entrancy

    # -- TablePlugin -----------------------------------------------------
    def attach(self, table) -> None:
        self.table = table
        table.set_header_decorator(self)
        if self._on_change_ctor is not None:
            table.on(Events.ON_HEADER_CHECKBOX_CHANGE, self._on_change_ctor)

        self._select_all_chk = Checkbox(
            table.toolbar, text=self.select_all_text,
            variable=self._select_all_var, command=self._on_select_all_click)
        table.add_toolbar_widget(self._select_all_chk, side="left")

    def detach(self) -> None:
        self.clear()

    # -- HeaderDecorator -------------------------------------------------
    def row_count(self) -> int:
        return 1

    def build_band(self, data_frame, columns, content_grid_column, bind_scroll) -> None:
        # reconcile vars: keep state for surviving columns, drop the rest
        self._vars = {
            col: self._vars.get(col, tk.BooleanVar(value=False)) for col in columns
        }
        for col_idx, col in enumerate(columns):
            cell = tk.Frame(data_frame, bg=self.HEADER_BG)
            cell.grid(row=0, column=content_grid_column(col_idx), sticky="nsew")
            chk = Checkbox(
                cell, text=str(col), variable=self._vars[col],
                bg=self.HEADER_BG,
                command=lambda c=col: self._on_user_click(c))
            chk.pack(side="left", anchor="w", padx=2)
            bind_scroll(cell)
            chk.bind_scroll(bind_scroll)
            self._cells.append(cell)
        self._sync_select_all()

    def clear(self) -> None:
        for cell in self._cells:
            cell.destroy()
        self._cells = []

    # -- public state API ------------------------------------------------
    def get_state(self, col: str) -> bool:
        self._require(col)
        return self._vars[col].get()

    def set_state(self, col: str, state: bool) -> None:
        self._require(col)
        if self._vars[col].get() != state:
            self._vars[col].set(state)
            self._fire_change(col, state)
            self._sync_select_all()

    def set_all(self, state: bool) -> None:
        for col, var in self._vars.items():
            if var.get() != state:
                var.set(state)
                self._fire_change(col, state)
        self._set_select_all_silently(state)

    @property
    def columns(self) -> list[str]:
        return list(self._vars)

    # -- internals -------------------------------------------------------
    def _require(self, col: str) -> None:
        if col not in self._vars:
            raise ValueError(f"Header '{col}' does not exist in the table.")

    def _on_user_click(self, col: str) -> None:
        new_state = self._vars[col].get()
        piped = self.table.hooks.pipe(Events.BEFORE_HEADER_CHECKBOX, new_state, col)
        if piped is CANCEL:
            self._vars[col].set(not new_state)  # veto -> revert
            return
        final = bool(piped)
        if final != new_state:
            self._vars[col].set(final)
        self._fire_change(col, final)
        self._sync_select_all()

    def _fire_change(self, col: str, state: bool) -> None:
        self.table.hooks.emit(Events.ON_HEADER_CHECKBOX_CHANGE, col, state)

    def _on_select_all_click(self) -> None:
        if self._suspend:
            return
        state = self._select_all_var.get()
        self.set_all(state)
        self.table.hooks.emit(Events.ON_SELECT_ALL, state)

    def _sync_select_all(self) -> None:
        all_checked = bool(self._vars) and all(v.get() for v in self._vars.values())
        if self._select_all_var.get() != all_checked:
            self._set_select_all_silently(all_checked)

    def _set_select_all_silently(self, state: bool) -> None:
        self._suspend = True
        try:
            self._select_all_var.set(state)
        finally:
            self._suspend = False
