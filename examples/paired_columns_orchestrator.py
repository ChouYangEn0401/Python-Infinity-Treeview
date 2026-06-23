"""Decoupled-domain-logic pattern.

The core widget knows nothing about "[EDIT] paired columns". An *orchestrator*
(your application) injects that behaviour from the outside: when edited data
comes back, it merges with :func:`merge_edit_paired_columns` and feeds the
result to ``table.set_data``. This is how project-specific logic stays out of
the reusable widget.

Run (after `pip install -e .`):
    .venv\\Scripts\\python.exe examples\\paired_columns_orchestrator.py
"""
import tkinter as tk

import pandas as pd

from infinity_treeview import HeaderCheckboxPlugin, InfinityTable, merge_edit_paired_columns


def main():
    root = tk.Tk()
    root.geometry("760x340")
    root.title("Paired-column orchestrator demo")

    base = pd.DataFrame({"name": ["NTU", "MIT", "NCKU"], "city": ["Taipei", "Boston", "Tainan"]})
    table = InfinityTable(root, base, visible_rows=6,
                          plugins=[HeaderCheckboxPlugin()], data_name="Authority Table")
    table.pack(fill="both", expand=True, padx=10, pady=(10, 4))

    # Simulate an external editor returning original + [EDIT] columns.
    def receive_edited_data():
        concat = pd.DataFrame({
            "name": ["NTU", "MIT", "NCKU"],
            "[EDIT] name": ["National Taiwan University", "MIT", "National Cheng Kung University"],
            "city": ["Taipei", "Boston", "Tainan"],
            "[EDIT] city": ["Taipei City", "Cambridge", "Tainan City"],
        })
        # orchestrator does the merge; widget just displays the result
        merged = merge_edit_paired_columns(table.df, concat, prefix="[EDIT] ")
        table.set_data(merged)
        print("merged columns:", list(table.df.columns))

    tk.Button(root, text="Receive edited data → merge → set_data",
              command=receive_edited_data).pack(pady=(0, 10))

    root.mainloop()


if __name__ == "__main__":
    main()
