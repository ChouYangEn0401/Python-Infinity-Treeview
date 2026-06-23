"""Basic InfinityTable demo: virtual scroll + header checkboxes + Excel I/O + hooks.

Run (from the project root, after `pip install -e .[excel]`):
    .venv\\Scripts\\python.exe examples\\basic_demo.py
"""
import tkinter as tk

import pandas as pd

from infinity_treeview import (
    Events,
    ExcelIOPlugin,
    HeaderCheckboxPlugin,
    InfinityTable,
)


def main():
    root = tk.Tk()
    root.geometry("720x360")
    root.title("InfinityTable demo")

    df = pd.DataFrame({
        "ID": [f"{i:02d}" for i in range(1, 41)],
        "姓名": [f"姓名{i}" for i in range(1, 41)],
        "電話": [f"09{i:08d}" for i in range(1, 41)],
        "備註": ["重要客戶", "VIP", "", "潛在客戶"] * 10,
    })

    def on_checkbox(col, checked):
        print(f"[checkbox] {col} -> {checked}")

    def before_set_data(new_df, old_df):
        # a before-hook may return None (no-op), a new df (transform),
        # or False / CANCEL to veto the update.
        print(f"[before_set_data] {old_df.shape} -> {new_df.shape}")
        return None

    table = InfinityTable(
        root, df, visible_rows=10, selection_mode="multi",
        data_name="Demo Table",
        plugins=[HeaderCheckboxPlugin(on_change=on_checkbox), ExcelIOPlugin()],
        hooks={
            Events.BEFORE_SET_DATA: before_set_data,
            Events.ON_ROW_SELECT: lambda idx, vi, row: print(f"[select] data row {idx}"),
        },
    )
    table.pack(fill="both", expand=True, padx=10, pady=10)

    root.mainloop()


if __name__ == "__main__":
    main()
