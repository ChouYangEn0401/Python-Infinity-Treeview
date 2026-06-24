"""Reusable, dependency-free themed widgets (tkinter only).

The core widget deliberately ships **no third-party UI dependency**. When the
stock ``ttk`` widgets are not pretty / consistent enough, we draw our own on a
``tk.Canvas`` instead. The canvas is a C-backed *retained-mode* surface: items
are created once and only their colours are reconfigured on a state change, so
there is no per-frame Python rendering cost. (This is the same approach the
popular CustomTkinter library uses for all of its widgets.)
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional


class Checkbox(tk.Frame):
    """A flat, modern checkbox drawn on a :class:`tkinter.Canvas`.

    Drop-in replacement for the way we used ``ttk.Checkbutton(text=...,
    variable=..., command=...)``:

    * ``variable`` — an external ``tk.BooleanVar`` to bind to (one is created if
      omitted). Setting it programmatically redraws the box but does **not**
      fire ``command`` (matching ``ttk`` semantics).
    * ``command`` — called only on a real *user* click, after the variable has
      flipped (so ``variable.get()`` already reflects the new state).

    The look (rounded accent-filled box + white check, gray idle border, accent
    hover ring) is fully configurable via the colour kwargs.
    """

    def __init__(
        self,
        master: tk.Widget,
        *,
        text: str = "",
        variable: Optional[tk.BooleanVar] = None,
        command: Optional[Callable[[], None]] = None,
        box_size: int = 16,
        radius: int = 4,
        accent: str = "#3b82f6",
        border: str = "#9aa0a6",
        check_color: str = "#ffffff",
        box_bg: str = "#ffffff",
        hover: str = "#3b82f6",
        text_pad: int = 6,
        bg: Optional[str] = None,
        font=None,
        **frame_kwargs,
    ):
        bg = bg if bg is not None else master.cget("bg")
        super().__init__(master, bg=bg, **frame_kwargs)

        self._var = variable if variable is not None else tk.BooleanVar(value=False)
        self._command = command
        self._accent = accent
        self._border = border
        self._check_color = check_color
        self._box_bg = box_bg
        self._hover = hover
        self._box = box_size
        self._radius = radius
        self._hovering = False

        self._canvas = tk.Canvas(self, width=box_size, height=box_size,
                                 highlightthickness=0, bd=0, bg=bg,
                                 cursor="hand2")
        self._canvas.pack(side="left")

        self._label: Optional[tk.Label] = None
        if text:
            self._label = tk.Label(self, text=text, bg=bg, cursor="hand2",
                                   font=font)
            self._label.pack(side="left", padx=(text_pad, 0))

        self._rect = self._create_round_rect(1, 1, box_size - 1, box_size - 1,
                                             radius)
        b = box_size
        self._check = self._canvas.create_line(
            b * 0.26, b * 0.52, b * 0.43, b * 0.70, b * 0.76, b * 0.28,
            fill=check_color, width=2, capstyle="round", joinstyle="round",
            state="hidden")

        self._render()
        self._var.trace_add("write", lambda *_: self._render())

        for w in (self._canvas, self._label):
            if w is None:
                continue
            w.bind("<Button-1>", self._on_click)
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

    # -- public helpers --------------------------------------------------
    @property
    def variable(self) -> tk.BooleanVar:
        return self._var

    def get(self) -> bool:
        return self._var.get()

    def set(self, value: bool) -> None:
        self._var.set(bool(value))

    def bind_scroll(self, bind_scroll: Callable[[tk.Widget], None]) -> None:
        """Forward mouse-wheel scrolling to the host (so a checkbox never traps
        the table's scroll)."""
        bind_scroll(self._canvas)
        if self._label is not None:
            bind_scroll(self._label)

    # -- drawing ---------------------------------------------------------
    def _create_round_rect(self, x0, y0, x1, y1, r):
        # Smoothed polygon recipe: the duplicated corner points act as Bézier
        # control points, giving rounded corners without any image asset.
        points = [
            x0 + r, y0, x1 - r, y0, x1, y0,
            x1, y0 + r, x1, y1 - r, x1, y1,
            x1 - r, y1, x0 + r, y1, x0, y1,
            x0, y1 - r, x0, y0 + r, x0, y0,
        ]
        return self._canvas.create_polygon(points, smooth=True, width=1.5,
                                            outline=self._border,
                                            fill=self._box_bg)

    def _render(self) -> None:
        on = self._var.get()
        if on:
            self._canvas.itemconfigure(self._rect, fill=self._accent,
                                       outline=self._accent)
            self._canvas.itemconfigure(self._check, state="normal")
        else:
            outline = self._hover if self._hovering else self._border
            self._canvas.itemconfigure(self._rect, fill=self._box_bg,
                                       outline=outline)
            self._canvas.itemconfigure(self._check, state="hidden")

    # -- events ----------------------------------------------------------
    def _on_click(self, _event):
        self._var.set(not self._var.get())  # fires trace -> _render
        if self._command is not None:
            self._command()
        return "break"

    def _on_enter(self, _event):
        self._hovering = True
        self._render()

    def _on_leave(self, _event):
        self._hovering = False
        self._render()
