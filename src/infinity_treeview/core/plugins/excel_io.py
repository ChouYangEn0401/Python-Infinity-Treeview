"""ExcelIOPlugin — adds 「輸出 Excel」/「載入 Excel」 toolbar buttons.

A *plugin* (composition), not a mixin. Requires the ``excel`` extra
(``pip install infinity-treeview[excel]``) for the openpyxl backend.

Notes:
* The DataFrame is snapshotted (``.copy()``) on the **main thread** before the
  worker thread starts, so a concurrent ``set_data`` can't corrupt the export.
* Exports >1,048,570 rows are split across multiple files automatically.

Hooks: ``BEFORE_EXPORT(df)->df|CANCEL``, ``AFTER_EXPORT(paths)``,
``BEFORE_IMPORT(df, path)->df|CANCEL``, ``AFTER_IMPORT(df)``.
"""
from __future__ import annotations

import math
import os
import threading

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd

from ..hooks import CANCEL, Events
from .base import TablePlugin

MAX_ROWS_PER_FILE = 1_048_570


class ExcelIOPlugin(TablePlugin):
    def __init__(self, export_text: str = "輸出 Excel", import_text: str = "載入 Excel"):
        self.table = None
        self.export_text = export_text
        self.import_text = import_text

    def attach(self, table) -> None:
        self.table = table
        export_btn = tk.Button(table.toolbar, text=self.export_text,
                               command=self.export)
        import_btn = tk.Button(table.toolbar, text=self.import_text,
                               command=self.import_)
        table.add_toolbar_widget(export_btn, side="left")
        table.add_toolbar_widget(import_btn, side="left")

    # -- export ----------------------------------------------------------
    def export(self) -> None:
        df = self.table.df
        if df.empty:
            messagebox.showinfo("匯出資料", "目前沒有資料可以匯出。")
            return

        piped = self.table.hooks.pipe(Events.BEFORE_EXPORT, df)
        if piped is CANCEL:
            return
        snapshot = piped.copy()  # main-thread snapshot (B11)

        file_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
            title="儲存為 Excel 檔案")
        if not file_path:
            return
        if not file_path.lower().endswith(".xlsx"):
            file_path += ".xlsx"

        top = self.table.winfo_toplevel()
        progress = tk.Toplevel(top)
        progress.title("匯出進度")
        progress.transient(top)
        progress.geometry("300x100")
        label = tk.Label(progress, text="資料匯出中，請稍候...")
        label.pack(pady=10)
        bar = ttk.Progressbar(progress, orient="horizontal", length=200,
                              mode="determinate")
        bar.pack(pady=5)

        thread = threading.Thread(
            target=self._export_worker,
            args=(snapshot, file_path, top, progress, label, bar), daemon=True)
        thread.start()

    def _export_worker(self, df, file_path, top, progress, label, bar) -> None:
        total = len(df)
        num_files = max(1, math.ceil(total / MAX_ROWS_PER_FILE))
        written: list[str] = []
        try:
            base, ext = os.path.splitext(file_path)
            for i in range(num_files):
                chunk = df.iloc[i * MAX_ROWS_PER_FILE:(i + 1) * MAX_ROWS_PER_FILE]
                path = file_path if num_files == 1 else f"{base}_part{i + 1}{ext}"
                top.after(1, lambda i=i: label.config(
                    text=(f"正在匯出檔案 {i + 1} / {num_files}..."
                          if num_files > 1 else "資料匯出中，請稍候...")))
                chunk.to_excel(path, index=False)
                written.append(path)
                top.after(1, lambda v=(i + 1) / num_files * 100: bar.config(value=v))

            top.after(1, progress.destroy)
            top.after(1, lambda: messagebox.showinfo(
                "匯出成功", f"資料已成功匯出為 {num_files} 個 Excel 檔案。"))
            top.after(1, lambda: self.table.hooks.emit(Events.AFTER_EXPORT, written))
        except Exception as exc:  # noqa: BLE001
            top.after(1, progress.destroy)
            top.after(1, lambda e=exc: messagebox.showerror(
                "匯出失敗", f"匯出 Excel 時發生錯誤:\n{e}\n已清除所有不完整檔案。"))
            for path in written:
                try:
                    os.remove(path)
                except OSError as err:
                    print(f"無法刪除已匯出的檔案 {path}: {err}")

    # -- import ----------------------------------------------------------
    def import_(self) -> None:
        file_path = filedialog.askopenfilename(
            filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")],
            title="選擇 Excel 檔案")
        if not file_path:
            return
        try:
            new_df = pd.read_excel(file_path)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("載入失敗", f"載入 Excel 時發生錯誤:\n{exc}")
            return

        piped = self.table.hooks.pipe(Events.BEFORE_IMPORT, new_df, file_path)
        if piped is CANCEL:
            return
        self.table.set_data(piped)
        self.table.hooks.emit(Events.AFTER_IMPORT, piped)
        messagebox.showinfo("載入成功", f"資料已成功從:\n{file_path}\n載入。")
