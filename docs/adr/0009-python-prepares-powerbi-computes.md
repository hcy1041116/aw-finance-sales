# 0009 Python 只準備 Power BI 讀的檔案，換算、模型和指標都在 Power BI 做

- 狀態：accepted（2026-12-19 補記。決定在專案建置時就做了，這份紀錄是接手時依程式和資料查證寫的）

同一份資料有兩個去處：Claude 儀表板讀 `aw_export.py` 彙總好的 JSON；Power BI 報表要展示 Power Query、星型模型和 DAX 的能力。如果 Python 把指標都算好再給 Power BI，Power BI 只剩畫圖。

## 決定

`pbi_export.py` 只做三件事：

1. 補上表頭，只留報表用得到的欄位。事實表維持明細粒度，不彙總。
2. 加上中文標籤欄位：組織、部門、情境、區域、國家、產品類別、業務員。
3. 產生兩張需要程式邏輯的維度表：**財務期間**（[ADR-0002](0002-fiscal-periods-by-date-order.md)）和**損益科目**（[ADR-0004](0004-pnl-accounts-and-direction.md)）。這兩張和 `aw_export.py` 共用同一段程式（`periods()`、`pnl_accounts()`），兩邊的口徑不會分岔。

其他都在 Power BI 裡做：

| 在哪裡 | 做什麼 |
|---|---|
| Power Query | 外幣換成美元（[ADR-0003](0003-convert-to-usd-at-daily-average-rate.md)）、只留損益科目、合併網路和經銷成 FactSales、產品的雪花結構攤平成一張 DimProduct |
| 模型 | 星型模型的關聯、日期表、排序欄位 |
| DAX | 科目樹加總、去年、預算比較、配額期間實際等所有指標 |

## 其他做法（補記時列出）

- **Python 算好所有指標，Power BI 只負責畫**：最容易對答案，但作品看不出 Power BI 的能力，篩選互動也要在 Python 先排列組合。
- **Power BI 直接讀官方的 `|` 分隔、無表頭 CSV**：Power Query 要手動補幾十個欄名，科目樹和會計期間的邏輯也要用 M 語言重寫，和 Python 的版本可能不一致。

## 後果

- `pbi/` 的 16 個 CSV 是 UTF-8、逗號分隔、有表頭，Power Query 每張表用同一個讀法。
- 2026-12-23 補充：同樣的理由，又加了第三張由程式產生的維度表「配額期間」（[ADR-0014](0014-quota-periods-by-date-order.md)），共用 `aw_export.quota_periods()`，`pbi/` 變成 17 個 CSV。
- 指標口徑有三份實作：`aw_export.py`（儀表板）、`docs/powerbi.md` 的 DAX（Power BI）、`check_pbi_model.py`（pandas 照 DAX 重算）。改口徑時三份都要改，見 [ADR-0010](0010-verify-dax-logic-with-pandas.md)。
- Power BI 的資料來源是本機 CSV，發布後要排程重新整理就需要閘道（`docs/powerbi.md` 第 7 節）。
