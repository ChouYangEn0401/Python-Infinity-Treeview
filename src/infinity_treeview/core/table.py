"""InfinityTable — the facade that wires model + view + hooks + plugins.

This is the public widget. It is a ``tk.Frame`` so it drops straight into any
geometry manager (``.pack`` / ``.grid``).

Layering (from application end to core end):

    application  ->  your orchestrator (outside this package)
    facade       ->  InfinityTable        (this file)
    services     ->  HookRegistry, SelectionManager, plugins
    rendering    ->  VirtualTableView
    data         ->  TableDataModel

Application-specific behaviour is injected from the outside via hooks /
callbacks / plugins — the widget itself stays generic.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Sequence, Union

import pandas as pd

from .hooks import CANCEL, Events, HookRegistry
from .model import TableDataModel
from .selection import SelectionManager, SelectionMode
from .view import VirtualTableView


class InfinityTable(tk.Frame):
    def __init__(
        self,
        parent: tk.Widget,
        data: Union[pd.DataFrame, List[Any], None] = None,
        *,
        headers: Optional[List[str]] = None,
        visible_rows: int = 10,
        head_tail_connect: bool = False,
        infinity_scroll: bool = False,
        selection_mode: Union[SelectionMode, str] = SelectionMode.SINGLE,
        data_name: str = "(unnamed table)",
        entire_table_width: int = 600,
        show_index: bool = False,
        index_mode: str = "label",
        index_width: int = 64,
        plugins: Sequence = (),
        hooks: Optional[Dict[str, Callable]] = None,
        strict_hooks: bool = False,
        **frame_kwargs,
    ):
        super().__init__(parent, **frame_kwargs)

        # -- services / state -------------------------------------------
        self.hooks = HookRegistry(strict=strict_hooks)
        # show_index preserves the caller's df.index as a label index; off keeps
        # the historical reset_index(drop=True) normalisation.
        self.show_index = bool(show_index)
        self._index_mode = self._coerce_index_mode(index_mode)
        self.index_width = int(index_width)
        self.model = TableDataModel(data, headers, preserve_index=self.show_index)
        self.selection = SelectionManager(selection_mode)
        self.visible_rows = int(visible_rows)
        self.start_index = 0
        self.head_tail_connect = bool(head_tail_connect)
        self.infinity_scroll = bool(infinity_scroll)
        self.data_name = data_name
        self.entire_table_width = entire_table_width
        self._header_decorator = None
        self._plugins: List = []

        if self.model.ncols:
            self.model.spread_widths(entire_table_width)

        # -- build UI ---------------------------------------------------
        self._build_toolbar()
        self.view = VirtualTableView(self)

        # plugins must attach *before* the view builds so a header decorator
        # (e.g. checkboxes) can reserve its grid band up front.
        for plugin in plugins:
            self.add_plugin(plugin, _defer_rebuild=True)

        self.view.build()

        # register caller-supplied hooks last so they can override plugins
        for event, cb in (hooks or {}).items():
            self.on(event, cb)

        self.refresh()

    # ===================================================================
    # public hook API
    # ===================================================================
    def on(self, event: str, callback: Callable) -> Callable:
        return self.hooks.on(event, callback)

    def once(self, event: str, callback: Callable) -> Callable:
        return self.hooks.once(event, callback)

    def off(self, event: str, callback: Callable) -> None:
        self.hooks.off(event, callback)

    # ===================================================================
    # plugin / decorator API (used by composition plugins)
    # ===================================================================
    def add_plugin(self, plugin, *, _defer_rebuild: bool = False):
        plugin.attach(self)
        self._plugins.append(plugin)
        if not _defer_rebuild and self.is_built:
            self.view.rebuild_columns()
        return plugin

    @property
    def is_built(self) -> bool:
        return getattr(self, "view", None) is not None and self.view.data_frame is not None

    def set_header_decorator(self, decorator) -> None:
        self._header_decorator = decorator

    @property
    def header_decorator(self):
        return self._header_decorator

    @property
    def top_band_rows(self) -> int:
        return self._header_decorator.row_count() if self._header_decorator else 0

    def add_toolbar_widget(self, widget: tk.Widget, side: str = "right",
                           padx: int = 4) -> None:
        """Pack *widget* into the toolbar. The widget must have been created
        with ``table.toolbar`` as its parent."""
        widget.pack(side=side, padx=padx)

    @property
    def toolbar(self) -> tk.Frame:
        return self._toolbar_right

    # ===================================================================
    # public data API  (kept compatible with the old widget)
    # ===================================================================
    @property
    def df(self) -> pd.DataFrame:
        return self.model.df

    def set_data(
        self,
        data: Union[pd.DataFrame, List[Any]],
        headers: Optional[List[str]] = None,
        reset_view: bool = True,
        *,
        keep_widths: bool = True,
    ) -> bool:
        """Replace the whole dataset. Returns False if a ``before_set_data``
        hook cancelled the update."""
        new_df = TableDataModel.to_dataframe(
            data, headers, preserve_index=self.model.preserve_index)
        piped = self.hooks.pipe(Events.BEFORE_SET_DATA, new_df, self.model.df)
        if piped is CANCEL:
            return False
        new_df = piped

        schema_changed = list(new_df.columns) != self.model.headers
        self.model.set_dataframe(new_df, keep_widths=keep_widths and not schema_changed)
        self.selection.prune(self.model.nrows)

        if reset_view:
            self.start_index = 0
        else:
            self.start_index = self.model.clamp_start(self.start_index, self.visible_rows)

        if schema_changed:
            if self.model.ncols and not keep_widths:
                self.model.spread_widths(self.entire_table_width)
            self.view.rebuild_columns()
        self.refresh()
        self.hooks.emit(Events.AFTER_SET_DATA, self.model.df)
        return True

    def set_visible_rows(self, n: int) -> None:
        n = int(n)
        if n == self.visible_rows or n <= 0:
            return
        self.visible_rows = n
        self.start_index = self.model.clamp_start(self.start_index, n)
        self.view.rebuild_rows()
        self.refresh()

    # selection ----------------------------------------------------------
    def get_selection(self) -> List[int]:
        return sorted(self.selection.selected)

    def get_selected_rows(self) -> pd.DataFrame:
        return self.model.df.iloc[self.get_selection()]

    def clear_selection(self) -> None:
        self.selection.clear()
        self.refresh()

    # ===================================================================
    # index / row lookup API
    # ===================================================================
    @staticmethod
    def _coerce_index_mode(mode: str) -> str:
        mode = str(mode).lower()
        if mode not in ("label", "position"):
            raise ValueError("index_mode 必須是 'label' 或 'position'")
        return mode

    @property
    def index_mode(self) -> str:
        return self._index_mode

    @property
    def index_labels(self) -> List[Any]:
        """The current label index (``df.index``) as a plain list."""
        return self.model.index_labels

    def index_text(self, data_idx: int) -> str:
        """Rendered gutter text for the row at positional offset *data_idx*."""
        if self._index_mode == "position":
            return str(data_idx)
        return self.format_cell(self.model.label_at(data_idx))

    def set_index_mode(self, mode: str) -> None:
        """Switch the gutter between ``'label'`` (df.index) and ``'position'``
        (0..n-1). Only repaints — no rebuild needed."""
        new_mode = self._coerce_index_mode(mode)
        if new_mode != self._index_mode:
            self._index_mode = new_mode
            self.refresh()

    def set_show_index(self, show: bool) -> None:
        """Show / hide the left index gutter at runtime. Note: this does not
        retro-actively un-reset an index that was dropped while ``show_index``
        was off — pass ``show_index=True`` at construction (or re-``set_data``)
        to keep label values."""
        show = bool(show)
        if show == self.show_index:
            return
        self.show_index = show
        self.model.preserve_index = show
        self.view.rebuild_columns()
        self.refresh()

    def get_row(self, label: Any) -> pd.Series:
        """Return the row whose **index label** equals *label* (``df.loc``).

        With ``show_index`` off the index is a plain ``0..n-1`` range, so this
        coincides with positional lookup. May return a DataFrame if labels are
        non-unique (pandas semantics)."""
        return self.model.df.loc[label]

    def get_row_at(self, position: int) -> pd.Series:
        """Return the row at positional offset *position* (``df.iloc``)."""
        return self.model.df.iloc[position]

    # ===================================================================
    # rendering helpers used by the view
    # ===================================================================
    def refresh(self) -> None:
        piped = self.hooks.pipe(Events.BEFORE_REFRESH, None,
                                self.start_index, self.visible_rows)
        if piped is CANCEL:
            return
        self.view.refresh()
        self.hooks.emit(Events.AFTER_REFRESH, self.start_index, self.visible_rows)

    def format_cell(self, value: Any) -> str:
        if value is None:
            return ""
        try:
            if pd.isna(value):
                return ""
        except (TypeError, ValueError):
            pass
        return str(value)

    # ===================================================================
    # view callbacks (single source of stateful behaviour)
    # ===================================================================
    def on_scroll(self, direction: int) -> None:
        nxt = self.model.step_index(self.start_index, direction, self.visible_rows,
                                    infinity_scroll=self.infinity_scroll)
        self._goto(nxt, direction)

    def on_yscroll(self, *args) -> None:
        if not args:
            return
        if args[0] == "moveto":
            fraction = float(args[1])
            target = int(fraction * self.model.nrows)
            self._goto(self.model.clamp_start(target, self.visible_rows), 0)
        elif args[0] == "scroll":
            amount = int(args[1])
            unit = args[2] if len(args) > 2 else "units"
            step = amount * (self.visible_rows if unit == "pages" else 1)
            self.on_scroll(step)

    def _goto(self, next_index: int, direction: int) -> None:
        piped = self.hooks.pipe(Events.BEFORE_SCROLL, next_index, direction,
                                self.start_index)
        if piped is CANCEL:
            return
        self.start_index = int(piped)
        self.view.refresh()
        self.hooks.emit(Events.AFTER_SCROLL, self.start_index)

    def on_row_click(self, visual_idx: int) -> None:
        n = self.model.nrows
        if n == 0:
            return
        raw = self.start_index + visual_idx
        if self.head_tail_connect:
            data_idx = raw % n
        elif raw >= n:
            return  # clicked an empty padding row
        else:
            data_idx = raw

        row = self.model.df.iloc[data_idx]
        piped = self.hooks.pipe(Events.ON_ROW_SELECT, data_idx, visual_idx, row)
        if piped is CANCEL:
            return
        self.selection.select(int(piped))
        self.view.refresh()

    def on_column_resize(self, col_idx: int, new_width: int) -> None:
        name = self.model.headers[col_idx]
        old = self.model.get_width(name)
        piped = self.hooks.pipe(Events.ON_COLUMN_RESIZE, new_width, name, old)
        if piped is CANCEL:
            return
        self.model.set_width(name, int(piped))
        self.view.apply_column_widths()

    # ===================================================================
    # toolbar
    # ===================================================================
    def _build_toolbar(self) -> None:
        self._toolbar = tk.Frame(self)
        self._toolbar.pack(side="top", fill="x", pady=(4, 6))

        tk.Label(self._toolbar, text=self.data_name, borderwidth=1,
                 relief="solid").pack(side="left", padx=4)

        self._toolbar_right = tk.Frame(self._toolbar)
        self._toolbar_right.pack(side="right")

        # rows-per-view selector
        self._render_amount_var = tk.IntVar(value=self.visible_rows)
        combo = ttk.Combobox(self._toolbar_right, values=[5, 10, 20, 30],
                             textvariable=self._render_amount_var, width=5,
                             state="readonly")
        combo.pack(side="right", padx=(0, 8))
        combo.bind("<<ComboboxSelected>>",
                   lambda e: self.set_visible_rows(self._render_amount_var.get()))
        tk.Label(self._toolbar_right, text="Display:").pack(side="right")

        # head/tail connect (only meaningful while infinity scroll is on)
        self._connect_var = tk.BooleanVar(value=self.head_tail_connect)
        self._connect_chk = ttk.Checkbutton(
            self._toolbar_right, text="↺ Connect", variable=self._connect_var,
            state=("normal" if self.infinity_scroll else "disabled"),
            command=self._on_option_changed)
        self._connect_chk.pack(side="right", padx=4)

        self._infinity_var = tk.BooleanVar(value=self.infinity_scroll)
        ttk.Checkbutton(self._toolbar_right, text="∞ Scroll",
                        variable=self._infinity_var,
                        command=self._on_option_changed).pack(side="right", padx=4)

    def _on_option_changed(self) -> None:
        self.infinity_scroll = self._infinity_var.get()
        if self.infinity_scroll:
            self._connect_chk.config(state="normal")
        else:
            self._connect_chk.config(state="disabled")
            self._connect_var.set(False)
        self.head_tail_connect = self._connect_var.get()
        self.refresh()

    # ===================================================================
    def destroy(self) -> None:
        for plugin in self._plugins:
            try:
                plugin.detach()
            except Exception:  # noqa: BLE001
                pass
        super().destroy()
