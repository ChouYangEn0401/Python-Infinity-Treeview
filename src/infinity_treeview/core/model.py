"""Data model: the single source of truth for the table's DataFrame.

Holds *only* generic table data + per-column pixel widths + the scroll-window
math. **No GUI, no application-specific logic.** Column order is simply
``df.columns`` (pandas already keeps it ordered), so no extra ordering
structure is needed.
"""
from __future__ import annotations

from typing import Any, List, Optional, Union

import pandas as pd


class TableDataModel:
    def __init__(
        self,
        data: Union[pd.DataFrame, List[Any], None] = None,
        headers: Optional[List[str]] = None,
        *,
        default_column_px: int = 150,
    ):
        self._df: pd.DataFrame = pd.DataFrame()
        self.column_widths: dict[str, int] = {}
        self.default_column_px = default_column_px
        self.set_dataframe(data, headers, keep_widths=False)

    # -- data ------------------------------------------------------------
    @staticmethod
    def to_dataframe(
        data: Union[pd.DataFrame, List[Any], None],
        headers: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """Normalise any accepted input into a fresh DataFrame (no mutation)."""
        if data is None:
            return pd.DataFrame(columns=headers or [])
        if isinstance(data, pd.DataFrame):
            return data.reset_index(drop=True)
        if not headers:
            raise ValueError("若 data 不是 DataFrame，請提供 headers")
        return pd.DataFrame(data, columns=headers)

    @property
    def df(self) -> pd.DataFrame:
        """The live DataFrame. Returns the internal object (matches old
        ``.df`` behaviour) — callers that mutate it own the consequences."""
        return self._df

    @property
    def headers(self) -> List[str]:
        return list(self._df.columns)

    @property
    def nrows(self) -> int:
        return len(self._df)

    @property
    def ncols(self) -> int:
        return len(self._df.columns)

    def set_dataframe(
        self,
        data: Union[pd.DataFrame, List[Any], None],
        headers: Optional[List[str]] = None,
        *,
        keep_widths: bool = True,
    ) -> None:
        new_df = self.to_dataframe(data, headers)

        old_widths = dict(self.column_widths) if keep_widths else {}
        self._df = new_df
        # keep widths for columns that survived; default the rest (B9 fix:
        # user-dragged widths are no longer wiped on every set_data)
        self.column_widths = {
            col: old_widths.get(col, self.default_column_px)
            for col in self._df.columns
        }

    # -- column widths ---------------------------------------------------
    def get_width(self, col_name: str) -> int:
        return self.column_widths.get(col_name, self.default_column_px)

    def set_width(self, col_name: str, px: int) -> None:
        self.column_widths[col_name] = max(18, int(px))

    def spread_widths(self, total_px: int) -> None:
        """Distribute *total_px* evenly across current columns."""
        if self.ncols:
            avg = max(40, total_px // self.ncols)
            self.column_widths = {col: avg for col in self._df.columns}

    # -- scroll window math (B5 fix: never divides by zero) --------------
    def clamp_start(self, start: int, visible_rows: int) -> int:
        max_start = max(0, self.nrows - visible_rows)
        return max(0, min(start, max_start))

    def step_index(self, start: int, direction: int, visible_rows: int,
                   *, infinity_scroll: bool) -> int:
        if self.nrows == 0:
            return 0
        if infinity_scroll:
            return (start + direction) % self.nrows
        return self.clamp_start(start + direction, visible_rows)

    def window_rows(self, start: int, visible_rows: int,
                    *, head_tail_connect: bool):
        """Yield ``(visual_idx, data_idx_or_None, row_series_or_None)`` for the
        visible window. ``data_idx`` is ``None`` for padding rows past the end
        (non-connected mode)."""
        n = self.nrows
        for visual_idx in range(visible_rows):
            if n == 0:
                yield visual_idx, None, None
                continue
            raw = start + visual_idx
            if head_tail_connect:
                data_idx = raw % n
            elif raw >= n:
                yield visual_idx, None, None
                continue
            else:
                data_idx = raw
            yield visual_idx, data_idx, self._df.iloc[data_idx]
