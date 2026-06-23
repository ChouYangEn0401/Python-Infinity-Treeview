"""Plugin contract — composition instead of mixin/MRO.

A plugin is just an object that is ``attach``-ed to a built table. It may:

* register hooks via ``table.on(...)``
* add toolbar widgets via ``table.add_toolbar_widget(...)``
* become the table's header decorator via ``table.set_header_decorator(...)``

There is **no cooperative super() chain** and **no method overriding** — each
plugin is independent, so adding/removing one cannot silently break another's
grid math.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # avoid import cycle at runtime
    from ..table import InfinityTable


class TablePlugin:
    def attach(self, table: "InfinityTable") -> None:  # noqa: D401
        """Called once after the table view is built."""
        raise NotImplementedError

    def detach(self) -> None:
        """Optional cleanup when the table is destroyed."""


class HeaderDecorator:
    """A plugin that renders one extra band of cells above the header row.

    The view reserves ``row_count()`` grid rows at the top and asks the
    decorator to (re)build its cells whenever columns are (re)built. Geometry is
    still owned solely by the view — the decorator only receives the resolved
    grid column for each data column.
    """

    def row_count(self) -> int:
        return 1

    def build_band(self, data_frame, columns, content_grid_column, bind_scroll) -> None:
        """Build the decorator cells.

        Args:
            data_frame: the tk.Frame that hosts the grid.
            columns: list[str] current column names, in order.
            content_grid_column: callable(col_idx:int) -> grid column int.
            bind_scroll: callable(widget) -> None, attaches mouse-wheel scrolling.
        """
        raise NotImplementedError

    def clear(self) -> None:
        """Destroy any widgets created by the previous build_band."""
