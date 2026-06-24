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
    }, index=[f"uid-{i:02d}" for i in range(1, 41)])  # a meaningful label index
    df.index.name = "uid"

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
        show_index=True, index_mode="label",   # left index gutter (keeps df.index)
        plugins=[HeaderCheckboxPlugin(on_change=on_checkbox), ExcelIOPlugin()],
        hooks={
            Events.BEFORE_SET_DATA: before_set_data,
            Events.ON_ROW_SELECT: lambda idx, vi, row: print(f"[select] data row {idx}"),
        },
    )
    table.pack(fill="both", expand=True, padx=10, pady=10)

    # demonstrate the index switch + get_row lookup
    bar = tk.Frame(root)
    bar.pack(pady=(0, 8))
    tk.Button(bar, text="索引: label ⇄ position", command=lambda: table.set_index_mode(
        "position" if table.index_mode == "label" else "label")).pack(side="left", padx=4)
    tk.Button(bar, text="get_row('uid-03')",
              command=lambda: print(table.get_row("uid-03").to_dict())).pack(side="left", padx=4)

    root.mainloop()


if __name__ == "__main__":
    main()
