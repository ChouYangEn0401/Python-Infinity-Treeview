# CLAUDE.md

Guidance for Claude Code when working in this repository.

## 專案概述

`infinity-treeview`（import 名 `infinity_treeview`）是一個獨立發佈的 Tkinter
虛擬捲動表格元件，自 NTU Authority Control Analyzer 的 GUI 元件萃取、重構而成。
設計目標：框架無關、API 化、以 hooks 與 composition 外掛取代原本的 mixin 繼承。

## 架構

`src/` 佈局，setuptools 打包，版本來自 `src/infinity_treeview/_version.py`。

- `core/`：框架無關核心（只依賴 tkinter + pandas）。
  - `model.py` 資料、`view.py` 渲染、`hooks.py` 生命週期事件、
    `selection.py` 選取、`table.py` facade、`plugins/` composition 外掛。
  - grid 幾何只在 `view.py` 算一次（header/data/decorator 對齊的單一來源）。
- `domain/`：GUI 無關的選用 helper（`merge_edit_paired_columns`）。
- 應用專屬邏輯一律由外部經 hooks / callbacks / plugins 注入，核心保持通用。

## 開發

```powershell
# 安裝（可編輯 + 全部 extras）
.venv\Scripts\python.exe -m pip install -e .[all]

# 測試
.venv\Scripts\python.exe -m pytest tests/

# 跑範例（需要桌面環境）
.venv\Scripts\python.exe examples\basic_demo.py

# 打包 wheel
.\builder__whl.ps1
```

## 注意

- 核心依賴 `pandas`；`tkinter` 為標準庫。`ExcelIOPlugin` 需要 `[excel]` extra（openpyxl）。
- 僅支援 Python >= 3.11。
- 對外公開 API 由 `src/infinity_treeview/__init__.py` 的 `__all__` 定義；新增公開符號請同步更新。
