# 0010 用 pandas 照 DAX 公式重算，和儀表板的數字比對

- 狀態：accepted（2026-12-19 補記。決定在專案建置時就做了，這份紀錄是接手時依程式和資料查證寫的）

Power BI 建置文件 `docs/powerbi.md` 寫好時，還沒有在 Power BI Desktop 實際建過。DAX 的寫法（例如 `PATHCONTAINS` 找科目樹、`REMOVEFILTERS` 換年度、`SUMMARIZE` 依維度分組）邏輯錯了，第一次建置時要花很多時間才找得到是哪裡錯。

## 決定

- `check_pbi_model.py` 只讀 `pbi/` 的 CSV（Power BI 會讀的那些檔），用 pandas 一步一步照 Power Query 和 DAX 的邏輯重算。每個函式的 docstring 寫的是它對應的 DAX。
- 「答案」不是從 `out/` 重算的，是從儀表板頁面讀出來的數字（`checks/page_values_base.json`：預設篩選；`checks/page_values_fy2012_na.json`：FY2012、區域北美）。兩邊是不同的程式算的，比對才有意義。
- 2026-12-23 更正：業務配額的答案（每位業務員的配額和配額期間實際，57 個裡的 34 個）改由 `aw_export.quota()` 重算，因為改成配額期間（ADR-0014）之後，儀表板頁面還是舊口徑。這 34 項比的是同一個 repo 裡的兩份 Python，而且共用配額期間的定義，獨立性比其他 23 項弱。
- 比 57 個數字：損益 KPI、去年值、區域篩選、預算範圍、銷售 KPI、通路、每位業務員的配額和配額期間實際。金額容許差 0.01，比率差 1e-9，筆數和配額要完全一樣。
- `tests/test_exports.py` 的 `test_powerbi_logic_matches_dashboard` 跑一次完整比對，所以 `pytest` 也會抓到。

## 其他做法（補記時列出）

- **直接在 Power BI Desktop 建好再對答案**：最直接，但需要 Windows 和 Power BI Desktop，沒辦法自動化，每次改口徑都要手動再點一次。
- **用 DAX 查詢工具（例如 DAX Studio）對 `.pbix` 跑查詢**：能驗到真正的 DAX，但同樣需要先建好模型，也要 Windows。

## 後果

- 證明的是「公式的邏輯」對，不是 DAX 語法對、Power BI 操作對。`docs/powerbi.md` 保留【未實測】【未查證】的標記，第 8 節列了驗收數字（2026-12-23 起是 13 列），第一次在 Power BI 建置時逐項核對。
- `checks/page_values_*.json` 是建置時從儀表板頁面讀的，這個 repo 裡沒有程式能重新產生。儀表板改版後要重讀，不然比對的答案是舊的。
- 口徑有三份實作（[ADR-0009](0009-python-prepares-powerbi-computes.md)），比對只涵蓋這 57 個數字用到的量值。差異率、累計、占營收這幾個量值沒有被比對到。
