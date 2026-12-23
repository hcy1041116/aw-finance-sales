# 設計文件：AdventureWorks 財務與銷售儀表板

這份文件說明專案要做什麼、資料怎麼流、模型長什麼樣子、指標的口徑，以及怎麼驗證數字是對的。只講設計，Power BI 的操作步驟在 [powerbi.md](powerbi.md)，每個決定的完整理由在 [ADR](adr/)，名詞定義在 [GLOSSARY.md](../GLOSSARY.md)。文中的數字都來自 AdventureWorksDW 官方 CSV 的實際執行結果。

## 1. 目標與範圍

**要解決的問題**：管理階層要看四件事：公司賺不賺錢（損益表）、有沒有照預算走（預算達成）、東西賣到哪裡（銷售分析）、業務員有沒有達成目標（配額達成率）。資料散在好幾張事實表，幣別不同、科目是父子結構、會計期間要自己編、預算和配額的範圍都不完整。要把它整理成**口徑清楚、和原始資料對得上帳**的報表。

| | 做了的 | 還沒做（見第 7 節） |
|---|---|---|
| 資料 | 財務（實際、預算）、網路和經銷銷售、業務配額、匯率，共 16 張官方表 | 資產負債表科目、預測情境（原始資料沒有） |
| 處理 | Python 補表頭、中文標籤、會計期間、科目樹；對帳測試 | |
| 儀表板 | Claude 儀表板 5 頁（讀 `out/*.json`），當作 Power BI 的對照答案 | |
| Power BI | 建置文件和 Power BI 專案 `powerbi/`（4 頁、3 個 RLS 角色），在 Power BI Desktop 實測驗收 | 發布到 Power BI 服務（要 Pro 授權）、排程重新整理 |

**怎樣算成功**

- 整理後的筆數和金額合計等於官方原始資料（`tests/`）
- 每個會計年度的損益恆等式成立
- Power BI 文件的量值邏輯，用 pandas 重算出來和答案一致（57 項；23 項的答案來自儀表板頁面，配額的 34 項來自 `aw_export.quota()`，ADR-0010）
- Power BI 報表的驗收數字（`powerbi.md` 第 8 節）逐項一致：在 Power BI Desktop 用模型裡的 DAX 比對 129 項（`scripts/check_powerbi.py`）

## 2. 架構總覽

```mermaid
flowchart LR
  gh["microsoft/sql-server-samples<br/>16 張表 + 建表 SQL"]
  data[("data/<br/>官方 CSV<br/>無表頭")]
  gh -->|fetch_data.py<br/>檢查 SHA-256| data
  data -->|load.py<br/>欄名取自建表 SQL| py{{"共用邏輯<br/>periods()、pnl_accounts()"}}
  py -->|aw_export.py<br/>彙總、換匯| out[("out/*.json")]
  py -->|pbi_export.py<br/>明細 + 中文標籤 + 3 張維度表| pbi[("pbi/*.csv")]
  out --> dash["Claude 儀表板<br/>5 頁"]
  pbi --> pq["Power BI<br/>Power Query → 星型模型 → DAX"]
  pbi -->|check_pbi_model.py<br/>pandas 照 DAX 重算| chk{"57 項比對"}
  dash -. 頁面數字<br/>checks/page_values_*.json .-> chk
```

- **兩條路、同一份口徑**：儀表板讀 Python 彙總好的 JSON；Power BI 讀明細 CSV，換算和指標自己做（[ADR-0009](adr/0009-python-prepares-powerbi-computes.md)）。會計期間和科目樹兩段邏輯兩邊共用同一份程式。
- **用第三份實作對答案**：Power BI 還沒實際建置之前，先用 pandas 照 DAX 的邏輯重算，和儀表板頁面上的數字比（[ADR-0010](adr/0010-verify-dax-logic-with-pandas.md)）。配額改口徑之後，配額的答案改由 `aw_export.quota()` 重算。
- **資料版本鎖住**：官方檔案更新時 `fetch_data.py` 會報錯，不會默默換資料（[ADR-0001](adr/0001-adventureworksdw-official-csv.md)）。

## 3. 資料流

| 步驟 | 輸入 | 做什麼 | 輸出 |
|---|---|---|---|
| 下載 | GitHub 上的官方檔案 | 下載、檢查 SHA-256 | `data/` 17 個檔案 |
| 讀取 | `data/*.csv` | 用建表 SQL 補欄名；每列欄位數不對就報錯；`Key`、`Amount` 這類欄位轉成數字 | pandas DataFrame |
| 會計期間 | FactFinance 的 39 個日期 | 依先後編 FY2011–FY2013、P01–P12；結帳調整併入 P12（[ADR-0002](adr/0002-fiscal-periods-by-date-order.md)） | 財務期間 39 列 |
| 科目樹 | DimAccount 99 個科目 | 取本期淨利底下 48 個；算對淨利方向、報表順序、縮排（[ADR-0004](adr/0004-pnl-accounts-and-direction.md)） | 損益科目 48 列 |
| 配額期間 | FactSalesQuota 的 12 個日期 | 每一期從這筆配額日期到下一筆的前一天，名稱 2011 Q1–2013 Q4（[ADR-0014](adr/0014-quota-periods-by-date-order.md)） | 配額期間 1,096 列 |
| 儀表板 | 上面全部 | 換匯、彙總到 會計年度 × 期間 × 組織 × 部門 × 情境 × 科目 等粒度 | `out/` 5 個 JSON |
| Power BI | 上面全部 | 補表頭、留需要的欄位、加中文標籤，事實表不彙總 | `pbi/` 17 個 CSV |

### 一筆財務資料怎麼變成損益表上的數字

```mermaid
flowchart TB
  r["FactFinance 一列<br/>法國、2012-01-29、科目 60 薪資<br/>Amount（歐元）"]
  r -->|DateKey 對 財務期間| p["FY2012 P02"]
  r -->|OrganizationKey → 幣別 EUR<br/>CurrencyKey + DateKey 對 FactCurrencyRate| u["美元金額 = Amount × AverageRate"]
  u -->|× 對淨利方向（薪資 = -1）| s["帶號金額"]
  s -->|PATHCONTAINS：薪資在 營業費用 底下| opex["營業費用 = -(底下帶號金額的加總)<br/>顯示為正數"]
  s -->|也在 營業利益、本期淨利 底下| ni["營業利益、本期淨利<br/>直接加總帶號金額"]
```

## 4. 資料模型

Power BI 的星型模型。財務和銷售是兩個獨立的星，沒有共用的維度；銷售和配額共用配額期間和 DimEmployee。

```mermaid
erDiagram
  FiscalPeriod ||--o{ FactFinance : DateKey
  DimOrganization ||--o{ FactFinance : OrganizationKey
  DimDepartmentGroup ||--o{ FactFinance : DepartmentGroupKey
  DimScenario ||--o{ FactFinance : ScenarioKey
  PnlAccount ||--o{ FactFinance : AccountKey
  DimDate ||--o{ FactSales : OrderDateKey
  DimProduct ||--o{ FactSales : ProductKey
  DimSalesTerritory ||--o{ FactSales : SalesTerritoryKey
  DimEmployee ||--o{ FactSales : EmployeeKey
  QuotaPeriod ||--o{ FactSales : OrderDateKey
  QuotaPeriod ||--o{ FactSalesQuota : DateKey
  DimEmployee ||--o{ FactSalesQuota : EmployeeKey
```

圖裡的 FiscalPeriod 是「財務期間」表、PnlAccount 是「損益科目」表、QuotaPeriod 是「配額期間」表；不建關聯的「報表列」「預算橋」不在圖上。

| 表 | 一列是什麼 | 列數 |
|---|---|---|
| FactFinance | 一個組織 × 部門 × 情境 × 科目 × 日期的金額（Power Query 只留損益科目） | 原始 39,409；損益 29,846 |
| FactSales | 一張訂單的一行（網路 + 經銷合併） | 60,398 + 60,855 |
| FactSalesQuota | 一位業務員一期的配額 | 163 |
| 財務期間 | 一個財務日期 | 39 |
| 配額期間 | 一天，對應到所屬的配額期間（2011 Q1–2013 Q4） | 1,096 |
| 損益科目 | 一個損益科目 | 48 |
| 報表列 | 損益科目的複本，不建關聯，當損益表和預算差異表的列 | 48 |
| 預算橋 | 預算橋的 5 根柱子（預算、營收、銷貨成本、營業費用、實際），不建關聯 | 5 |
| DimDate | 一天（2005–2014） | 3,652 |

- **財務不接 DimDate**：財務日期不是真的月份，接的是財務期間（[ADR-0002](adr/0002-fiscal-periods-by-date-order.md)）。
- **配額期間和 DimEmployee 是銷售和配額共用的維度**：同一張圖可以依業務員和配額期間比較配額和實際。配額期間由 Python 依配額日期的先後劃分（[ADR-0014](adr/0014-quota-periods-by-date-order.md)）。
- **兩個「區域」**：財務的區域在 DimOrganization，銷售的區域在 DimSalesTerritory。歐洲在財務是法國和德國，在銷售還多了英國。不要用同一個篩選器。
- **單向篩選**：所有關聯都是多對一、單向。所以配額期間實際要用維度的欄位分組（[ADR-0014](adr/0014-quota-periods-by-date-order.md)）。
- **RLS**：依區域限制 DimOrganization 和 DimSalesTerritory；區域角色看不到配額，因為業務員常跨區接單，套區域篩選算出來的達成率是錯的（`powerbi.md` 第 6 節）。

## 5. 指標口徑

| 指標 | 口徑 | 決定 |
|---|---|---|
| 財務金額 | 美元，當天平均匯率換算；組織全額計入，不依持股比例 | [ADR-0003](adr/0003-convert-to-usd-at-daily-average-rate.md)、[ADR-0005](adr/0005-no-ownership-adjustment.md) |
| 損益表每一列 | 底下所有科目的帶號金額加總，再轉回這一列的方向 | [ADR-0004](adr/0004-pnl-accounts-and-direction.md) |
| 去年（財務） | 年度序減 1，保留期間的篩選 | [ADR-0002](adr/0002-fiscal-periods-by-date-order.md) |
| 預算比較 | FY2011、有預算的 6 個組織、到營業利益；實際數只取同一個範圍 | [ADR-0006](adr/0006-budget-comparison-scope.md) |
| 銷售毛利 | 銷售額 − 產品成本，和損益表的毛利不同口徑 | |
| 去年（銷售） | `SAMEPERIODLASTYEAR`，年度只看 2011–2013 | [ADR-0008](adr/0008-sales-years-2011-2013.md) |
| 配額達成率 | 只算有配額那幾期的經銷銷售額 ÷ 配額；期間依配額日期的先後劃分 | [ADR-0014](adr/0014-quota-periods-by-date-order.md) |

彙總檔和 CSV 都不在列層級四捨五入，避免加總時累積誤差；只有顯示時才格式化。

## 6. 驗證

三層，各抓不同的錯：

| 層 | 工具 | 檢查什麼 | 抓不到什麼 |
|---|---|---|---|
| 對帳 | `tests/test_exports.py` | 筆數、金額合計等於原始資料；缺匯率 0 筆；損益恆等式；預算範圍；維度鍵都對得到 | 口徑選錯（例如配額用日曆季歸類，2011 Q3 算了兩次配額，帳還是平的） |
| 邏輯 | `check_pbi_model.py` | pandas 照 DAX 重算 57 個數字，和答案比（23 個來自儀表板頁面，34 個配額數字來自 `aw_export.quota()`） | DAX 語法、Power BI 操作；沒被比對的量值（差異率、占營收） |
| 實測 | `scripts/check_powerbi.py` | 連到開著的 Power BI Desktop，用模型裡的 DAX 算 116 個答案（65 個來自儀表板頁面，51 個配額數字來自 `aw_export.quota()`）、3 個加總、1 個「去年虧損時年增率空白」、3 個 RLS 角色（9 項）共 129 項 | 版面好不好讀（靠截圖檢查，`docs/screenshots/powerbi-*.png`） |

```mermaid
flowchart LR
  raw[("官方原始資料")] --- t1{"對帳<br/>pytest 12 個"} --- agg[("out/、pbi/")]
  agg --- t2{"邏輯<br/>57 項"} --- page[("答案 checks/<br/>儀表板頁面＋配額重算")]
  agg --- t3{"實測<br/>129 項"} --- pbix[("Power BI 報表")]
```

本機實測（2026-12-19）：資料 17 個檔案 SHA-256 一致、`pytest` 9 個通過、`check_pbi_model.py` 57 項一致。Power BI Desktop 實測（2026-12-23，版本 2.161）：`pytest` 12 個通過（加了配額期間、讀檔換行、文件 DAX 的測試）、`check_powerbi.py` 129 項一致。

## 7. 已知限制與下一步

**資料本身的限制**（報表上要寫明，口徑沒辦法修）

- **組織是陸續加入的**：法國、德國從 FY2012 才有財務資料，澳洲從 FY2013。FY2013 營業收入淨額成長 26.6%，扣掉澳洲是 20.9%；營業費用成長 32.8%，扣掉澳洲是 25.8%。「費用成長快於營收」的結論不變。
- **日曆年 2013 的經銷訂單只有 11 批**：經銷一個月一批，日期被位移後第一批落在 2010-12-29，日曆年 2013 只有 11 批，2013 年經銷成長 19.1% 是 11 批比 12 批；兩年都只比 1–11 月是 31.5%（[ADR-0008](adr/0008-sales-years-2011-2013.md)）。
- **預算只有一年、6 個組織、到營業利益**（[ADR-0006](adr/0006-budget-comparison-scope.md)）。
- **日期被整批位移過**：財務、銷售、配額的日期都不在月初或月底，經銷訂單 2011 年 2、4、6 月沒有批次。財務和配額另外劃分期間（[ADR-0002](adr/0002-fiscal-periods-by-date-order.md)、[ADR-0014](adr/0014-quota-periods-by-date-order.md)），銷售頁的月份趨勢沒有處理（[ADR-0008](adr/0008-sales-years-2011-2013.md)）。
- **金額不是合併報表**：沒有依持股比例或合併原則處理（[ADR-0005](adr/0005-no-ownership-adjustment.md)）。

前 4 項已經寫在 Power BI 報表裡：損益表的 KPI 說明鈕和頁尾（組織陸續加入）、銷售頁的 KPI 和趨勢圖說明鈕、副標和頁尾（日曆年 2013 只有 11 批、日期位移造成的月份空缺）、預算頁的 KPI 說明鈕和頁尾（預算範圍）、配額頁的說明鈕和頁尾（配額期間）。持股比例沒有寫進報表，只寫在 README。

**驗證的限制**

- Power BI 的專案是用程式產生（`scripts/build_pbip.py`）再在 Desktop 開啟驗收的；照 `powerbi.md` 從空白檔案手動建一次的步驟還沒走過。
- RLS 只在 Desktop 用角色身分查詢驗過，沒有發布到服務、指派使用者。
- `checks/page_values_*.json` 沒有程式能重新產生，儀表板改版後要重讀（[ADR-0010](adr/0010-verify-dax-logic-with-pandas.md)）。
- 指標口徑有三份實作，改口徑要三份一起改。
- **三份實作一致，不代表口徑是對的**：三份用的是同一個假設時，錯誤會一起出現。配額用日曆季歸類的錯，就是 2026-12-23 另外請一個沒看過程式的 agent 審查時才找到的（[ADR-0014](adr/0014-quota-periods-by-date-order.md)）。口徑要另外看資料本身合不合理（例如某一季的達成率只有 12.6%）。

**下一步**

1. 教學教材：從空白的 Power BI Desktop 一步一步建出 `powerbi/` 這份報表，做完用 `scripts/check_powerbi.py` 對答案
2. 怎麼給別人看：README 的截圖之外，匯出 PDF；發布到網路要 Pro 授權

## 8. 相關文件

| 文件 | 內容 |
|---|---|
| [powerbi.md](powerbi.md) | Power BI 建置文件：Power Query、模型、DAX、頁面、RLS、發布、驗收數字 |
| [ADR-0001](adr/0001-adventureworksdw-official-csv.md) | 資料來源用 AdventureWorksDW 官方 CSV，用 SHA-256 鎖住版本 |
| [ADR-0002](adr/0002-fiscal-periods-by-date-order.md) | 會計期間依財務日期的先後編號，結帳調整併入 P12 |
| [ADR-0003](adr/0003-convert-to-usd-at-daily-average-rate.md) | 外幣金額用當天的平均匯率換成美元 |
| [ADR-0004](adr/0004-pnl-accounts-and-direction.md) | 損益只取本期淨利底下的科目，正負號用「對淨利方向」 |
| [ADR-0005](adr/0005-no-ownership-adjustment.md) | 不依持股比例調整 |
| [ADR-0006](adr/0006-budget-comparison-scope.md) | 預算比較只在有預算的範圍裡比 |
| [ADR-0007](adr/0007-quota-actual-only-in-quota-quarters.md) | 配額達成率的分子只算有配額的那幾季（已被 ADR-0014 取代） |
| [ADR-0008](adr/0008-sales-years-2011-2013.md) | 銷售頁的年度只保留 2011–2013 |
| [ADR-0009](adr/0009-python-prepares-powerbi-computes.md) | Python 只準備檔案，換算、模型和指標都在 Power BI 做 |
| [ADR-0010](adr/0010-verify-dax-logic-with-pandas.md) | 用 pandas 照 DAX 公式重算，和答案比對 |
| [ADR-0011](adr/0011-variance-colors-blue-orange.md) | 差異用藍色（有利）、橘色（不利）表示，數字和長條直接上色 |
| [ADR-0012](adr/0012-budget-bridge-stacked-column.md) | 預算達成頁用預算橋說明營業利益差在哪裡 |
| [ADR-0013](adr/0013-opex-top5-and-other.md) | 營業費用圖列前 5 大科目，其餘合併成「其他 5 項」 |
| [ADR-0014](adr/0014-quota-periods-by-date-order.md) | 配額期間依配額日期的先後劃分，不用日曆季 |
| [GLOSSARY.md](../GLOSSARY.md) | 專案的名詞 |
| [LESSONS.md](../LESSONS.md) | 踩過的坑 |
