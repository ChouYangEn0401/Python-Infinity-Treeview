"""VirtualTableView — pure rendering layer.

Owns the canvas + scrollbars + the fixed pool of ``visible_rows`` × ``ncols``
labels. Knows nothing about hooks or selection rules. It reads from the model
and calls back into its *controller* (:class:`InfinityTable`) for anything
stateful.

Grid geometry is computed in **exactly one place** here, which is what keeps
header / data / decorator rows aligned:

    index gutter       ->  grid cols 0 (label) + 1 (spacer) when ``show_index``;
                           otherwise no gutter and the offset is 0
    data column ``c``  ->  content at grid col ``g + 2*c``, resize bar at
                           ``g + 2*c + 1`` where ``g`` is the gutter offset
    header row index   ->  ``controller.top_band_rows`` (0, or 1 if a header
                           decorator such as the checkbox band is attached)
    visible row ``i``  ->  grid row ``header_row + 1 + i``
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from typing import List, Optional


class VirtualTableView:
    ROW_HEIGHT = 25
    ADJUSTER_WIDTH = 4
    HEADER_BG = "#dddddd"
    SELECTED_BG = "#cce5ff"
    GUTTER_BG = "#f0f0f0"
    PAD_X = 5
    PAD_Y = 5

    def __init__(self, controller):
        self.c = controller            # the InfinityTable facade
        self.master: tk.Widget = controller

        self.canvas: Optional[tk.Canvas] = None
        self.data_frame: Optional[tk.Frame] = None
        self.h_scrollbar: Optional[tk.Scrollbar] = None
        self.v_scrollbar: Optional[tk.Scrollbar] = None

        self.header_labels: List[tk.Label] = []
        self.resize_bars: List[tk.Frame] = []
        self.rows: List[List[tk.Label]] = []

        # optional left index gutter
        self.gutter_header: Optional[tk.Label] = None
        self.gutter_corner: Optional[tk.Frame] = None
        self.gutter_labels: List[tk.Label] = []

        self._default_bg = "SystemButtonFace"
        self._char_px = 7
        self._resize_state = None  # (start_x, col_idx, start_width)

    # -- geometry helpers ------------------------------------------------
    @property
    def gutter_grid_cols(self) -> int:
        """Grid columns consumed by the index gutter (0 or 2)."""
        return 2 if self.c.show_index else 0

    def content_grid_column(self, col_idx: int) -> int:
        return self.gutter_grid_cols + col_idx * 2

    def resize_grid_column(self, col_idx: int) -> int:
        return self.gutter_grid_cols + col_idx * 2 + 1

    @property
    def header_row(self) -> int:
        return self.c.top_band_rows

    def _px_to_chars(self, px: int) -> int:
        return max(1, int(px / max(1, self._char_px)))

    # -- build -----------------------------------------------------------
    def build(self) -> None:
        container = tk.Frame(self.master)
        container.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(container, width=1, height=1,
                                highlightthickness=0)
        self.canvas.grid(row=0, column=1, sticky="nsew")

        self.data_frame = tk.Frame(self.canvas)
        self.canvas.create_window((0, 0), window=self.data_frame, anchor="nw")

        self.v_scrollbar = tk.Scrollbar(container, orient="vertical",
                                        command=self.c.on_yscroll)
        self.v_scrollbar.grid(row=0, column=0, sticky="ns")

        self.h_scrollbar = tk.Scrollbar(container, orient="horizontal",
                                        command=self.canvas.xview)
        self.h_scrollbar.grid(row=1, column=1, sticky="ew")
        self.canvas.configure(xscrollcommand=self.h_scrollbar.set)

        container.rowconfigure(0, weight=1)
        container.columnconfigure(1, weight=1)

        # capture platform default label bg + font metrics
        probe = tk.Label(self.data_frame)
        self._default_bg = probe.cget("bg")
        probe.destroy()
        try:
            self._char_px = max(5, tkfont.nametofont("TkDefaultFont").measure("0"))
        except Exception:  # noqa: BLE001
            self._char_px = 7

        self.data_frame.bind("<Configure>", self._on_dataframe_configure)
        self._bind_scroll(self.canvas)
        self._bind_scroll(self.data_frame)
        self._bind_scroll(self.master)

        self.build_columns()

    def build_columns(self) -> None:
        self.header_labels = []
        self.resize_bars = []
        self.rows = []

        headers = self.c.model.headers
        header_row = self.header_row

        self._build_gutter_header()

        for col_idx, name in enumerate(headers):
            content_col = self.content_grid_column(col_idx)
            resize_col = self.resize_grid_column(col_idx)

            label = tk.Label(self.data_frame, text=str(name), bg=self.HEADER_BG,
                             borderwidth=1, relief="raised")
            label.grid(row=header_row, column=content_col, sticky="nsew")
            self._bind_scroll(label)
            self.header_labels.append(label)

            bar = tk.Frame(self.data_frame, width=self.ADJUSTER_WIDTH,
                           cursor="sb_h_double_arrow", bg="#bbbbbb")
            bar.grid(row=header_row, column=resize_col, sticky="ns")
            bar.bind("<ButtonPress-1>", lambda e, c=col_idx: self._start_resize(e, c))
            bar.bind("<B1-Motion>", self._on_resize_drag)
            self._bind_scroll(bar)
            self.resize_bars.append(bar)

        self._build_gutter_rows()

        for i in range(self.c.visible_rows):
            row_labels = []
            for col_idx in range(len(headers)):
                label = tk.Label(self.data_frame, text="", borderwidth=1,
                                 relief="solid")
                label.grid(row=header_row + 1 + i,
                           column=self.content_grid_column(col_idx),
                           sticky="nsew")
                label.bind("<Button-1>", lambda e, vi=i: self.c.on_row_click(vi))
                self._bind_scroll(label)
                row_labels.append(label)
            self.rows.append(row_labels)

        # let an attached header decorator (e.g. checkboxes) fill the top band
        if self.c.header_decorator is not None:
            self.c.header_decorator.clear()
            self.c.header_decorator.build_band(
                self.data_frame, headers,
                self.content_grid_column, self._bind_scroll,
            )

        self.apply_column_widths()
        self.data_frame.update_idletasks()
        self._on_dataframe_configure()

    # -- index gutter ----------------------------------------------------
    def _build_gutter_header(self) -> None:
        if not self.c.show_index:
            return
        header_row = self.header_row
        if header_row > 0:  # a top band exists -> fill the corner cell
            self.gutter_corner = tk.Frame(self.data_frame, bg=self.HEADER_BG)
            self.gutter_corner.grid(row=0, column=0, rowspan=header_row,
                                    sticky="nsew")
            self._bind_scroll(self.gutter_corner)
        self.gutter_header = tk.Label(
            self.data_frame, text=self.c.model.index_name, bg=self.HEADER_BG,
            borderwidth=1, relief="raised")
        self.gutter_header.grid(row=header_row, column=0, sticky="nsew")
        self._bind_scroll(self.gutter_header)

    def _build_gutter_rows(self) -> None:
        self.gutter_labels = []
        if not self.c.show_index:
            return
        header_row = self.header_row
        for i in range(self.c.visible_rows):
            label = tk.Label(self.data_frame, text="", borderwidth=1,
                             relief="solid", bg=self.GUTTER_BG)
            label.grid(row=header_row + 1 + i, column=0, sticky="nsew")
            label.bind("<Button-1>", lambda e, vi=i: self.c.on_row_click(vi))
            self._bind_scroll(label)
            self.gutter_labels.append(label)

    def _destroy_gutter_header(self) -> None:
        if self.gutter_corner is not None:
            self.gutter_corner.destroy()
            self.gutter_corner = None
        if self.gutter_header is not None:
            self.gutter_header.destroy()
            self.gutter_header = None

    def _destroy_gutter_rows(self) -> None:
        for label in self.gutter_labels:
            label.destroy()
        self.gutter_labels = []

    def rebuild_columns(self) -> None:
        for label in self.header_labels:
            label.destroy()
        for bar in self.resize_bars:
            bar.destroy()
        for row_labels in self.rows:
            for label in row_labels:
                label.destroy()
        self._destroy_gutter_header()
        self._destroy_gutter_rows()
        if self.c.header_decorator is not None:
            self.c.header_decorator.clear()
        self.build_columns()

    def rebuild_rows(self) -> None:
        for row_labels in self.rows:
            for label in row_labels:
                label.destroy()
        self.rows = []
        self._destroy_gutter_rows()
        self._build_gutter_rows()
        header_row = self.header_row
        for i in range(self.c.visible_rows):
            row_labels = []
            for col_idx in range(self.c.model.ncols):
                label = tk.Label(self.data_frame, text="", borderwidth=1,
                                 relief="solid")
                label.grid(row=header_row + 1 + i,
                           column=self.content_grid_column(col_idx),
                           sticky="nsew")
                label.bind("<Button-1>", lambda e, vi=i: self.c.on_row_click(vi))
                self._bind_scroll(label)
                row_labels.append(label)
            self.rows.append(row_labels)
        self.apply_column_widths()
        self.data_frame.update_idletasks()
        self._on_dataframe_configure()

    # -- widths ----------------------------------------------------------
    def apply_column_widths(self) -> None:
        if self.c.show_index:
            self.data_frame.grid_columnconfigure(0, minsize=self.c.index_width)
            self.data_frame.grid_columnconfigure(1, minsize=2)
            chars = self._px_to_chars(self.c.index_width)
            if self.gutter_header is not None:
                self.gutter_header.config(width=chars)
            for label in self.gutter_labels:
                label.config(width=chars)
        for col_idx, name in enumerate(self.c.model.headers):
            px = self.c.model.get_width(name)
            chars = self._px_to_chars(px)
            content_col = self.content_grid_column(col_idx)
            self.data_frame.grid_columnconfigure(content_col, minsize=px)
            self.data_frame.grid_columnconfigure(
                self.resize_grid_column(col_idx), minsize=self.ADJUSTER_WIDTH)
            if col_idx < len(self.header_labels):
                self.header_labels[col_idx].config(width=chars)
            for row_labels in self.rows:
                if col_idx < len(row_labels):
                    row_labels[col_idx].config(width=chars)
        self.data_frame.update_idletasks()
        self._update_scrollregion()

    # -- refresh ---------------------------------------------------------
    def refresh(self) -> None:
        model = self.c.model
        selection = self.c.selection
        for visual_idx, data_idx, row in model.window_rows(
                self.c.start_index, self.c.visible_rows,
                head_tail_connect=self.c.head_tail_connect):
            row_labels = self.rows[visual_idx]
            selected = data_idx is not None and selection.is_selected(data_idx)
            bg = self.SELECTED_BG if selected else self._default_bg
            if self.gutter_labels:
                gutter = self.gutter_labels[visual_idx]
                if data_idx is None:
                    gutter.config(text="", bg=self.GUTTER_BG)
                else:
                    gutter.config(text=self.c.index_text(data_idx),
                                  bg=self.SELECTED_BG if selected else self.GUTTER_BG)
            if row is None:
                for label in row_labels:
                    label.config(text="", bg=bg)
            else:
                for col_idx, label in enumerate(row_labels):
                    value = row.iloc[col_idx] if col_idx < len(row) else ""
                    label.config(text=self.c.format_cell(value), bg=bg)
        self._update_vscrollbar()

    # -- scrollbars / canvas size ---------------------------------------
    def _update_vscrollbar(self) -> None:
        total = self.c.model.nrows
        if total <= self.c.visible_rows or total == 0:
            self.v_scrollbar.set(0, 1)
            return
        lo = self.c.start_index / total
        hi = min((self.c.start_index + self.c.visible_rows) / total, 1.0)
        self.v_scrollbar.set(lo, hi)

    def _update_scrollregion(self) -> None:
        bbox = self.canvas.bbox("all")
        if bbox:
            self.canvas.config(scrollregion=bbox)

    def _on_dataframe_configure(self, event=None) -> None:
        bbox = self.canvas.bbox("all")
        if bbox:
            content_w = bbox[2] - bbox[0]
            content_h = bbox[3] - bbox[1]
            self.canvas.config(
                width=max(100, content_w + self.PAD_X),
                height=max(self.ROW_HEIGHT * 2, content_h + self.PAD_Y),
            )
            self.canvas.config(scrollregion=bbox)

    # -- column resize ---------------------------------------------------
    def _start_resize(self, event, col_idx: int) -> None:
        name = self.c.model.headers[col_idx]
        self._resize_state = (event.x_root, col_idx, self.c.model.get_width(name))

    def _on_resize_drag(self, event) -> None:
        if not self._resize_state:
            return
        start_x, col_idx, start_w = self._resize_state
        new_w = max(18, start_w + (event.x_root - start_x))
        self.c.on_column_resize(col_idx, new_w)

    # -- mouse wheel (B10 fix: stop propagation cleanly) -----------------
    def _bind_scroll(self, widget: tk.Widget) -> None:
        widget.bind("<MouseWheel>", self._on_mousewheel, add="+")
        widget.bind("<Button-4>", self._on_mousewheel, add="+")
        widget.bind("<Button-5>", self._on_mousewheel, add="+")

    def _on_mousewheel(self, event):
        if event.num == 4 or getattr(event, "delta", 0) > 0:
            direction = -1
        elif event.num == 5 or getattr(event, "delta", 0) < 0:
            direction = 1
        else:
            return "break"
        if event.state & 0x0001:  # Shift -> horizontal
            self.canvas.xview_scroll(direction, "units")
        else:
            self.c.on_scroll(direction)
        return "break"
