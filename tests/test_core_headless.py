"""Headless tests for the GUI-free parts (hooks / model / selection / domain).

No Tk required. Run via pytest:
    .venv\\Scripts\\python.exe -m pytest tests/test_core_headless.py
or directly as a script:
    .venv\\Scripts\\python.exe tests/test_core_headless.py
"""
import pandas as pd

from infinity_treeview.core.hooks import CANCEL, Events, HookRegistry
from infinity_treeview.core.model import TableDataModel
from infinity_treeview.core.selection import SelectionManager, SelectionMode
from infinity_treeview.domain import merge_edit_paired_columns


# -- hooks ---------------------------------------------------------------
def test_pipe_transform_and_pipeline():
    reg = HookRegistry()
    reg.on("e", lambda v: v + 1)
    reg.on("e", lambda v: v * 10)
    assert reg.pipe("e", 1) == 20  # (1+1)*10


def test_pipe_cancel():
    reg = HookRegistry()
    reg.on("e", lambda v: False)
    reg.on("e", lambda v: v + 1)  # must not run after cancel
    assert reg.pipe("e", 5) is CANCEL


def test_pipe_none_is_noop():
    reg = HookRegistry()
    reg.on("e", lambda v: None)
    assert reg.pipe("e", 7) == 7


def test_emit_and_once_and_off():
    reg = HookRegistry()
    seen = []
    cb = lambda *a: seen.append(a)
    reg.on("e", cb)
    reg.emit("e", 1)
    reg.off("e", cb)
    reg.emit("e", 2)
    assert seen == [(1,)]

    once_seen = []
    reg.once("o", lambda *a: once_seen.append(a))
    reg.emit("o", "x")
    reg.emit("o", "y")
    assert once_seen == [("x",)]


def test_failsafe_vs_strict():
    def boom(v):
        raise RuntimeError("boom")

    reg = HookRegistry(strict=False, on_error=lambda e, exc: None)
    reg.on("e", boom)
    reg.on("e", lambda v: v + 1)
    assert reg.pipe("e", 1) == 2  # boom skipped, pipeline continues

    strict = HookRegistry(strict=True)
    strict.on("e", boom)
    try:
        strict.pipe("e", 1)
        assert False, "should have raised"
    except RuntimeError:
        pass


# -- model ---------------------------------------------------------------
def test_window_rows_padding_and_connect():
    m = TableDataModel(pd.DataFrame({"a": [1, 2, 3]}))
    rows = list(m.window_rows(2, 3, head_tail_connect=False))
    assert rows[0][1] == 2 and rows[1][1] is None and rows[2][1] is None

    rows = list(m.window_rows(2, 3, head_tail_connect=True))
    assert [r[1] for r in rows] == [2, 0, 1]


def test_empty_df_no_zero_division():
    m = TableDataModel(pd.DataFrame())
    assert m.step_index(0, 1, 10, infinity_scroll=True) == 0
    assert m.step_index(0, 1, 10, infinity_scroll=False) == 0
    assert list(m.window_rows(0, 3, head_tail_connect=True)) == [
        (0, None, None), (1, None, None), (2, None, None)]


def test_widths_preserved_on_set_data():
    m = TableDataModel(pd.DataFrame({"a": [1], "b": [2]}))
    m.set_width("a", 333)
    m.set_dataframe(pd.DataFrame({"a": [9], "b": [8]}), keep_widths=True)
    assert m.get_width("a") == 333


# -- selection -----------------------------------------------------------
def test_selection_modes():
    s = SelectionManager(SelectionMode.SINGLE)
    s.select(5); s.select(3)
    assert s.selected == {3}

    s.mode = SelectionMode.MULTI
    s.set([])
    s.select(2); s.select(5); s.select(2)
    assert s.selected == {5}

    s.mode = SelectionMode.RANGE
    s.set([])
    s.select(1); s.select(4)
    assert s.selected == {1, 2, 3, 4}


def test_selection_prune():
    s = SelectionManager(SelectionMode.MULTI)
    s.set([1, 5, 9])
    s.prune(6)
    assert s.selected == {1, 5}


# -- domain --------------------------------------------------------------
def test_merge_edit_paired_columns_ordering():
    base = pd.DataFrame({"A": [1, 2], "B": [3, 4]})
    concat = pd.DataFrame({"A": [1, 2], "[EDIT] A": ["a1", "a2"],
                           "B": [3, 4], "[EDIT] B": ["b1", "b2"]})
    out = merge_edit_paired_columns(base, concat)
    assert list(out.columns) == ["A", "[EDIT] A", "B", "[EDIT] B"]
    assert out["[EDIT] A"].tolist() == ["a1", "a2"]


def test_merge_rejects_mismatched_originals():
    base = pd.DataFrame({"A": [1, 2]})
    concat = pd.DataFrame({"A": [9, 9], "[EDIT] A": ["x", "y"]})
    try:
        merge_edit_paired_columns(base, concat)
        assert False, "should reject mismatched originals"
    except ValueError:
        pass


def _run_all():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"\nAll {len(fns)} headless tests passed.")


if __name__ == "__main__":
    _run_all()
