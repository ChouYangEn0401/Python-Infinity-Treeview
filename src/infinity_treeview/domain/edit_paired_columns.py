"""Paired ``[EDIT]`` column merge — **GUI-free domain helper**.

A **pure function**: no widget, no Tk, no global state. The widget core knows
nothing about it; an orchestrator injects it (e.g. merge edited data, then call
``table.set_data``). Useful for "original column + edited column" workflows, but
entirely optional — the table does not depend on it.
"""
from __future__ import annotations

import pandas as pd


def merge_edit_paired_columns(
    base_df: pd.DataFrame,
    concat_df: pd.DataFrame,
    prefix: str = "[EDIT] ",
    *,
    validate_originals: bool = True,
) -> pd.DataFrame:
    """Insert each ``{prefix}{col}`` from *concat_df* immediately after its
    original ``col`` in a copy of *base_df*.

    *concat_df* is expected to contain original columns plus a matching
    ``{prefix}{col}`` for each. Returns a **new** DataFrame; inputs are not
    mutated. Raises ``ValueError`` if the pairing structure is malformed or (when
    ``validate_originals``) the originals don't match *base_df*.
    """
    original_cols = [c for c in concat_df.columns if not c.startswith(prefix)]
    edit_cols = [c for c in concat_df.columns if c.startswith(prefix)]

    if len(original_cols) != len(edit_cols) or any(
            f"{prefix}{c}" not in concat_df.columns for c in original_cols):
        raise ValueError(
            f"傳入的 DataFrame 欄位結構不符合 '欄位名稱' 和 '{prefix}欄位名稱' 的成對模式。")

    if validate_originals:
        for col in original_cols:
            if col not in base_df.columns:
                raise ValueError(f"原始欄位 '{col}' 在現有資料中不存在。")
            if not base_df[col].reset_index(drop=True).equals(
                    concat_df[col].reset_index(drop=True)):
                raise ValueError(
                    f"欄位 '{col}' 的資料在現有資料和傳入資料中不一致，可能已遭破壞。")

    new_df = base_df.copy()
    for col in original_cols:
        new_df[f"{prefix}{col}"] = concat_df[f"{prefix}{col}"].values

    final_cols: list[str] = []
    for col in base_df.columns:
        final_cols.append(col)
        edit = f"{prefix}{col}"
        if edit in new_df.columns:
            final_cols.append(edit)
    # keep any other columns that were already present in base_df
    for col in new_df.columns:
        if col not in final_cols:
            final_cols.append(col)

    return new_df[final_cols]
