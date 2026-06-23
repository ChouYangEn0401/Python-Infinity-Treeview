"""Row selection model — tracks **data-row indices**, not visual-row indices.

Tracking data indices (rather than screen positions) means a selection stays on
the underlying row after scrolling. Supports SINGLE / MULTI / RANGE modes.
"""
from __future__ import annotations

from enum import Enum
from typing import Iterable, Set


class SelectionMode(Enum):
    SINGLE = "single"
    MULTI = "multi"
    RANGE = "range"

    @classmethod
    def coerce(cls, value) -> "SelectionMode":
        if isinstance(value, cls):
            return value
        return cls(str(value).lower())


class SelectionManager:
    def __init__(self, mode: SelectionMode | str = SelectionMode.SINGLE):
        self.mode = SelectionMode.coerce(mode)
        self._selected: Set[int] = set()
        self._range_anchor: int | None = None

    @property
    def selected(self) -> Set[int]:
        return set(self._selected)

    def is_selected(self, data_idx: int) -> bool:
        return data_idx in self._selected

    def select(self, data_idx: int) -> Set[int]:
        if self.mode is SelectionMode.SINGLE:
            self._selected = {data_idx}

        elif self.mode is SelectionMode.MULTI:
            if data_idx in self._selected:
                self._selected.remove(data_idx)
            else:
                self._selected.add(data_idx)

        elif self.mode is SelectionMode.RANGE:
            if self._range_anchor is None:
                self._range_anchor = data_idx
                self._selected = {data_idx}
            else:
                lo, hi = sorted((self._range_anchor, data_idx))
                self._selected = set(range(lo, hi + 1))
                self._range_anchor = None

        return self.selected

    def set(self, indices: Iterable[int]) -> None:
        self._selected = set(indices)
        self._range_anchor = None

    def clear(self) -> None:
        self._selected.clear()
        self._range_anchor = None

    def prune(self, nrows: int) -> None:
        """Drop indices that fall outside a (possibly shrunk) dataset."""
        self._selected = {i for i in self._selected if 0 <= i < nrows}
        if self._range_anchor is not None and not (0 <= self._range_anchor < nrows):
            self._range_anchor = None
