# 0001 資料來源用 AdventureWorksDW 官方 CSV，用 SHA-256 鎖住版本

- 狀態：accepted（2026-12-19 補記。決定在專案建置時就做了，這份紀錄是接手時依程式和資料查證寫的）

專案要做財務與銷售的管理報表，需要同一家公司的損益（含預算）、銷售明細和業務配額。微軟的範例資料倉儲 AdventureWorksDW 這幾種都有，而且已經是星型模型：財務事實表 39,409 筆（實際和預算）、網路與經銷銷售 121,253 筆、業務配額 163 筆、每日匯率、父子結構的科目樹。

## 決定

- 從 [microsoft/sql-server-samples](https://github.com/microsoft/sql-server-samples/tree/master/samples/databases/adventure-works/data-warehouse-install-script) 的建置腳本資料夾下載 CSV，不還原 `.bak` 備份檔，不需要 SQL Server。
- 只下載用到的 16 張表，加上建表 SQL `instawdbdw.sql`。CSV 沒有表頭，欄名從建表 SQL 取（`load.py`）。
- `fetch_data.py` 記下每個檔案的 SHA-256。官方之後更新檔案，雜湊值對不上就報錯，不會默默用到不同版本的資料。
- 資料檔不進 repo（約 47 MB），用 `fetch_data.py` 重新下載；MIT 授權檔留在 `data/`。

## 其他做法（補記時列出）

- **還原 AdventureWorksDW 的 `.bak` 到 SQL Server，Power BI 直接連資料庫**：比較接近公司的實際環境，但要裝 SQL Server，WSL 上的 Python 測試也要另外接資料庫。
- **自己產生模擬資料**：口徑可以完全照需要設計，但數字是自己編的，別人沒辦法用公開的來源核對。

## 後果

- 任何人都能下載同一份資料重跑，測試和文件裡的數字可以重現。
- 這份資料的日期被整批位移過（推論：財務日期不在月底，例如 2010-12-29、2011-01-29、2011-03-01，見 [ADR-0002](0002-fiscal-periods-by-date-order.md)），報表的年度和真實的 AdventureWorks 範例報表對不起來。
- 資料是虛構公司的範例，業務員姓名也是虛構的；金額規模和真實公司的比例不一定合理。
