# Infinity TreeView
![alt text](docs/src/demo_picture.png)
```
一個輕量、可虛擬捲動的 Tkinter 表格元件。
以 Model / View / Hooks / Selection 分層，外掛採 composition（非 mixin），
讓你能在「更新或任何動作之前」攔截處理，並輕鬆擴充功能。
```

## 套件資訊

| 項目 | 值 |
|---|---|
| pip 安裝名 | `infinity-treeview` |
| Python import 名 | `infinity_treeview` |
| 版本 | `0.2.0` |
| Python 需求 | `>= 3.11` |
| 核心依賴 | `pandas`（`tkinter` 為標準庫）|

> **零新增依賴**：欄位勾選框改用自繪的 `Checkbox`（在 C-backed 的 `tk.Canvas`
> 上畫圓角框 + 勾），外觀更現代且跨平台一致，**不引入任何第三方 UI 套件**。
> checkbox 只在 header band（每欄一個），不在虛擬捲動的資料列，捲動熱路徑零負擔。

---

## 安裝

```bash
# 核心（含 pandas）
pip install infinity-treeview

# 可編輯（開發）模式
pip install -e .

# 含 Excel 匯入匯出外掛
pip install -e .[excel]

# 全部（excel + dev 測試工具）
pip install -e .[all]
```

---

## 模組結構

```
infinity_treeview/
├── core/                 # 框架無關核心（只依賴 tkinter + pandas）
│   ├── hooks.py          # HookRegistry + Events 常數 + CANCEL sentinel
│   ├── model.py          # TableDataModel：df + 欄寬 + 捲動視窗數學 + label index
│   ├── view.py           # VirtualTableView：canvas 渲染（grid 幾何單一來源）+ index gutter
│   ├── selection.py      # SelectionManager（single / multi / range，存資料列 index）
│   ├── widgets.py        # Checkbox：零依賴、Canvas 自繪的勾選框
│   ├── table.py          # InfinityTable：facade，組裝 model+view+hooks+plugins
│   └── plugins/          # composition 外掛
│       ├── base.py       # TablePlugin / HeaderDecorator 介面
│       ├── header_checkbox.py  # 每欄勾選 + 全選（使用 Checkbox）
│       └── excel_io.py   # Excel 匯入 / 匯出（需 [excel] extra）
└── domain/               # GUI 無關的選用領域 helper
    └── edit_paired_columns.py  # merge_edit_paired_columns（純函式）
```

---

## 快速開始

```python
import tkinter as tk
import pandas as pd
from infinity_treeview import InfinityTable, HeaderCheckboxPlugin, ExcelIOPlugin, Events

root = tk.Tk()
df = pd.DataFrame({"ID": range(10000), "name": [f"row {i}" for i in range(10000)]})

table = InfinityTable(
    root, df,
    visible_rows=12,
    selection_mode="multi",                       # single / multi / range
    plugins=[HeaderCheckboxPlugin(on_change=lambda c, b: print(c, b)),
             ExcelIOPlugin()],
    hooks={Events.AFTER_SET_DATA: lambda d: print("rows:", len(d))},
)
table.pack(fill="both", expand=True)
root.mainloop()
```

可跑的範例見 [`examples/`](examples)：

```bash
.venv\Scripts\python.exe examples\basic_demo.py
.venv\Scripts\python.exe examples\paired_columns_orchestrator.py
```

---

## Hooks（「動作前先處理」的核心）

用 `table.on(event, cb)` / `once` / `off` 註冊，或建構時傳 `hooks={...}`。
分兩類：

- **`before_*`（可攔截）**：回 `None`＝不介入、回 `False`/`CANCEL`＝取消動作、回新值＝改寫後繼續（多個 hook 串成 pipeline）。
- **`after_*` / `on_*`（純通知）**：只觀察，回傳值忽略。

| 事件（`Events.`） | 時機 | 入參 → 回傳 |
|---|---|---|
| `BEFORE_SET_DATA` | 換資料前 | `(new_df, old_df)` → df / CANCEL |
| `AFTER_SET_DATA` | 換資料後 | `(df)` |
| `BEFORE_REFRESH` / `AFTER_REFRESH` | 重畫前後 | `(...)`；before 回 False 可跳過 |
| `BEFORE_SCROLL` / `AFTER_SCROLL` | 捲動前後 | `(next_index, direction, cur)` → int / CANCEL |
| `ON_ROW_SELECT` | 列被選取 | `(data_idx, visual_idx, row)` → idx / CANCEL |
| `ON_COLUMN_RESIZE` | 欄寬變動 | `(new_width, col, old_width)` → width |
| `BEFORE_HEADER_CHECKBOX` / `ON_HEADER_CHECKBOX_CHANGE` / `ON_SELECT_ALL` | 勾選 | 見上 |
| `BEFORE_EXPORT` / `AFTER_EXPORT` / `BEFORE_IMPORT` / `AFTER_IMPORT` | Excel | 見上 |

```python
def validate(new_df, old_df):
    if "id" not in new_df.columns:
        return False          # 取消這次 set_data
    return new_df.drop_duplicates()   # 或改寫後再套用

table.on(Events.BEFORE_SET_DATA, validate)
```

---

## 自訂外掛（composition）

實作 `TablePlugin.attach(table)` 即可；可註冊 hooks、加工具列元件、或成為 header 裝飾帶。
不需要繼承、不走 MRO，所以多個外掛彼此不會互相破壞版面。

```python
from infinity_treeview import TablePlugin

class RowCountPlugin(TablePlugin):
    def attach(self, table):
        import tkinter as tk
        self._label = tk.Label(table.toolbar, text="")
        table.add_toolbar_widget(self._label, side="left")
        table.on("after_set_data", lambda df: self._label.config(text=f"{len(df)} rows"))
    def detach(self):
        pass
```

---

## Index 欄與列查詢（label-index / `get_row`）

開啟 `show_index=True` 後，表格最左會多一條 **index gutter**，把每一列的索引值顯示
出來。在 `infinity_scroll` / `head_tail_connect` 重複顯示同一筆資料時，你可以**一眼看出
哪些畫面列其實是同一筆**（索引值相同）。這條 index 同時是 `get_row` 的查詢鍵。

```python
df = pd.DataFrame({"name": ["NTU", "MIT"], "city": ["Taipei", "Boston"]},
                  index=["ntu", "mit"])           # 你自己的 label index

table = InfinityTable(root, df, show_index=True,   # 顯示 gutter（並保留 df.index）
                      index_mode="label")          # "label"=顯示 df.index；"position"=0..n-1

table.set_index_mode("position")                   # 隨時切換，只重畫、不重建
row = table.get_row("ntu")                         # 以 label 查（df.loc）
row = table.get_row_at(0)                          # 以位置查（df.iloc）
labels = table.index_labels                        # 目前所有索引標籤
```

| 行為 | 說明 |
|---|---|
| `show_index=False`（預設） | 維持舊行為，沿用 `reset_index(drop=True)`，**不顯示 gutter**；`get_row(k)` 等同位置查詢 |
| `show_index=True` | **保留**你傳入的 `df.index` 當標籤，左側顯示 gutter；`get_row(label)` 走 `.loc` |
| `index_mode="label"` / `"position"` | gutter 顯示 `df.index` 或位置序號，可用 `set_index_mode()` 即時切換 |

> **關於 DataFrame 不被更動**：核心對資料全程**唯讀** —— 渲染只 `iloc` 讀取、Excel
> 匯出先 `.copy()` 快照，沒有任何就地寫入。預設的 `reset_index(drop=True)` 也是回傳
> **新物件**，不會改你傳進來的 df。所以「`df.copy()` 後送進來、不要動它」這個用法依舊成立；
> 唯一例外是你自己去改 `table.df`（活物件），後果自負。開 `show_index` 只是**停止 reset、
> 保留**你的 index，同樣不寫回你的資料。

---

## 測試

```bash
.venv\Scripts\python.exe -m pytest tests/      # 或 test_runner.bat
```

無 GUI 單元測試（hooks 取消/改寫/pipeline/fail-safe、model 空 df 與頭尾相連、
selection 三模式、欄寬保留、paired-column 合併）位於 [`tests/test_core_headless.py`](tests/test_core_headless.py)。

---

## License

MIT — see [`AUTHORS.md`](AUTHORS.md).
