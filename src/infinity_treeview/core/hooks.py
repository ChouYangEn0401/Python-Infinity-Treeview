"""Framework-agnostic lifecycle hook system.

This module has **no GUI / no project dependency**. It is the seam that lets an
application "在更新或做任何行動之前先處理一下" (intercept before any action).

Two hook flavours:

* ``before_*`` / interceptable hooks -> use :meth:`HookRegistry.pipe`.
  Each callback receives the (pipelined) primary value plus context args and may:
    - return ``None``            -> 不介入，沿用原值
    - return ``CANCEL`` / ``False`` -> 取消整個動作
    - return a value            -> 用回傳值取代主要參數，餵給下一個 callback
* ``after_*`` / notify hooks -> use :meth:`HookRegistry.emit`. Observers only,
  return value ignored, cannot cancel.

Errors inside a callback are fail-safe by default (logged via ``on_error`` and
skipped); set ``strict=True`` to fail-fast.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, DefaultDict, List, Optional


# Sentinel returned by a before-hook to cancel the pending action.
CANCEL = object()


class Events:
    """Canonical hook names. Use these constants instead of bare strings."""

    # data lifecycle
    BEFORE_SET_DATA = "before_set_data"        # pipe(new_df, old_df) -> df | CANCEL
    AFTER_SET_DATA = "after_set_data"          # emit(df)

    # render lifecycle
    BEFORE_REFRESH = "before_refresh"          # pipe(None, start_index, visible_rows); False -> skip
    AFTER_REFRESH = "after_refresh"            # emit(start_index, rows_shown)

    # scrolling
    BEFORE_SCROLL = "before_scroll"            # pipe(next_index, direction, cur_index) -> int | CANCEL
    AFTER_SCROLL = "after_scroll"              # emit(new_index)

    # selection
    ON_ROW_SELECT = "on_row_select"            # pipe(data_idx, visual_idx, row) -> idx | CANCEL

    # columns
    ON_COLUMN_RESIZE = "on_column_resize"      # pipe(new_width, col_name, old_width) -> width

    # header checkbox plugin
    BEFORE_HEADER_CHECKBOX = "before_header_checkbox"  # pipe(new_state, col_name) -> bool | CANCEL
    ON_HEADER_CHECKBOX_CHANGE = "on_header_checkbox_change"  # emit(col_name, is_checked)
    ON_SELECT_ALL = "on_select_all"            # emit(state)

    # excel io plugin
    BEFORE_EXPORT = "before_export"            # pipe(df) -> df | CANCEL
    AFTER_EXPORT = "after_export"              # emit(paths)
    BEFORE_IMPORT = "before_import"            # pipe(df, path) -> df | CANCEL
    AFTER_IMPORT = "after_import"              # emit(df)


class HookRegistry:
    """A tiny multi-listener event registry (no external dependencies)."""

    def __init__(self, strict: bool = False,
                 on_error: Optional[Callable[[str, Exception], None]] = None):
        self._hooks: DefaultDict[str, List[Callable]] = defaultdict(list)
        self._once: set = set()
        self.strict = strict
        self._on_error = on_error or (lambda event, exc: print(
            f"[InfinityTable hook] '{event}' raised {exc!r} (skipped)"))

    # -- registration ----------------------------------------------------
    def on(self, event: str, callback: Callable) -> Callable:
        """Register *callback* for *event*. Returns the callback (chainable)."""
        if callback is None:
            return callback
        self._hooks[event].append(callback)
        return callback

    def once(self, event: str, callback: Callable) -> Callable:
        self.on(event, callback)
        self._once.add((event, callback))
        return callback

    def off(self, event: str, callback: Callable) -> None:
        if callback in self._hooks.get(event, []):
            self._hooks[event].remove(callback)
        self._once.discard((event, callback))

    def clear(self, event: Optional[str] = None) -> None:
        if event is None:
            self._hooks.clear()
            self._once.clear()
        else:
            self._hooks.pop(event, None)

    def has(self, event: str) -> bool:
        return bool(self._hooks.get(event))

    # -- dispatch --------------------------------------------------------
    def emit(self, event: str, *args) -> None:
        """Notify-only dispatch (after/observer hooks). Return values ignored."""
        for cb in list(self._hooks.get(event, ())):
            try:
                cb(*args)
            except Exception as exc:  # noqa: BLE001 - fail-safe by design
                if self.strict:
                    raise
                self._on_error(event, exc)
            finally:
                self._consume_once(event, cb)

    def pipe(self, event: str, value: Any, *context) -> Any:
        """Interceptable dispatch (before hooks).

        Returns the (possibly transformed) *value*, or :data:`CANCEL` if any
        callback cancelled the action. If no callbacks are registered, returns
        *value* untouched.
        """
        for cb in list(self._hooks.get(event, ())):
            try:
                result = cb(value, *context)
            except Exception as exc:  # noqa: BLE001 - fail-safe by design
                if self.strict:
                    raise
                self._on_error(event, exc)
                result = None
            finally:
                self._consume_once(event, cb)

            if result is CANCEL or result is False:
                return CANCEL
            if result is not None:
                value = result
        return value

    def _consume_once(self, event: str, cb: Callable) -> None:
        key = (event, cb)
        if key in self._once:
            self._once.discard(key)
            if cb in self._hooks.get(event, []):
                self._hooks[event].remove(cb)
