# 用 Power BI 重做 AdventureWorks 財務與銷售儀表板

這份文件說明如何在 Power BI Desktop 重做這個儀表板：模型怎麼建、Power Query 要做哪些步驟、DAX 量值怎麼寫、每頁放哪些視覺效果、列層級安全性（RLS）怎麼設定，以及發布後怎麼重新整理。

分工：Python（`pbi_export.py`）只把官方 CSV 補上表頭、加上中文標籤，並產生兩張需要程式邏輯的維度表。匯率換算、合併事實表、星型模型和所有指標都放在 Power BI 裡做。

> 實測（2026-12-22，Power BI Desktop 2.161，Microsoft Store 版）：照這份文件的 Power Query、模型、DAX 和頁面，產生 Power BI 專案 `powerbi/AWFinanceSales.pbip`（`scripts/build_pbip.py`），在 Desktop 開啟、重新整理後，用模型裡實際的 DAX 量值和儀表板頁面的數字比對 116 項，全部一致（`uv run scripts/check_powerbi.py`）。實測發現 DAX 的中文表名要加單引號（`'財務期間'[年度序]`），本文件已改正。
>
> 標記說明：【未實測】表示還沒在 Power BI Desktop 實際操作過，【未查證】表示還沒對照官方文件。

## 1. 資料

執行 `uv run pbi_export.py`，產生 `pbi/` 資料夾，共 16 個 CSV（UTF-8、逗號分隔、含表頭）：

| 類型 | 檔案 | 列數 | 說明 |
|---|---|---|---|
| 事實 | FactFinance | 39,409 | 財務事實表，原幣金額，含實際與預算兩種情境 |
| 事實 | FactInternetSales／FactResellerSales | 60,398／60,855 | 網路與經銷銷售明細，在 Power Query 合併成 FactSales |
| 事實 | FactSalesQuota | 163 | 業務員每季配額 |
| 只在 Power Query 用 | FactCurrencyRate | 14,264 | 每日匯率，換算美元用，不載入模型 |
| 維度 | DimOrganization、DimDepartmentGroup、DimScenario | 14／7／3 | 組織（含幣別、區域、國家）、部門、情境 |
| 維度 | 損益科目 | 48 | 本期淨利底下的科目樹，含對淨利方向、報表順序、縮排、小計 |
| 維度 | 財務期間 | 39 | 財務日期 → 會計年度、期間 |
| 維度 | DimDate | 3,652 | 2005–2014 每天一列 |
| 維度 | DimProduct、DimProductSubcategory、DimProductCategory | 606／37／4 | 在 Power Query 攤平成一張 DimProduct |
| 維度 | DimSalesTerritory、DimEmployee | 11／296 | 銷售區域、員工 |

兩張由 Python 產生的維度表：

- **財務期間**：這個版本的資料日期被整批位移過，財務事實表的日期不在月底，例如 2010-12-29、2011-01-29。程式依日期先後把每個月編成期間 P01–P12，每 12 期為一個會計年度（FY2011–FY2013）。每年最後幾筆數量很少的結帳調整，併入當年度的 P12。
- **損益科目**：DimAccount 是父子結構，每個科目有自己的加減號。程式把每個科目一路往上到本期淨利的加減號相乘，得到「對淨利方向」：收入類是 +1，成本費用類是 -1。報表順序讓小計（毛利、營業利益、本期淨利）排在明細的後面。

## 2. Power Query

實測時和下面寫法不一樣的地方（`powerbi/` 的專案檔用的是這些做法）：

- **每張表明確指定型態**：在查詢裡用 `Table.TransformColumnTypes` 寫出每一欄的型態，不用「偵測資料類型」。合併的兩邊型態不同時（一邊整數、一邊文字），Power Query 不會報錯，只會一列都對不到。
- **FactFinance 拆成兩個查詢**：`FactFinanceRaw` 只讀檔，`FactFinance` 只做合併。舊版 Power BI Desktop 不允許同一個查詢既讀資料來源、又參照其他查詢（`Formula.Firewall` 錯誤）；2026 年 7 月版之後預設放寬，但拆開在每個版本都能跑。
- **`DimProductRaw`** 是讀 `DimProduct.csv` 的查詢，不載入模型；攤平後的查詢才叫 DimProduct。
- **FactSales 合併後再指定 EmployeeKey 為整數**：只有經銷有這一欄。
- **第一次重新整理會問隱私等級**：資料夾選「組織」（Organizational）。這個設定存在自己電腦的 Power BI 裡，不在專案檔裡，每台電腦第一次都要設。
- 關掉「自動日期/時間」（檔案 → 選項 → 目前的檔案 → 資料載入）：已經有 DimDate，不需要 Power BI 替每個日期欄位產生隱藏的日期表。

先建立一個文字參數 `DataFolder`，值填 `pbi/` 資料夾的完整路徑，結尾要加 `\`。每張表用同一個模式讀取：

```powerquery
let
    Source = Csv.Document(File.Contents(DataFolder & "DimOrganization.csv"),
                          [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted
```

讀完後到「轉換 → 偵測資料類型」設定型態，或手動指定：鍵值用整數，Amount、SalesAmount 這類金額用小數，DimDate[Date] 用日期。

### FactFinance：只留損益科目，換算成美元

```powerquery
let
    Source = Csv.Document(File.Contents(DataFolder & "FactFinance.csv"),
                          [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"FinanceKey", Int64.Type}, {"DateKey", Int64.Type}, {"OrganizationKey", Int64.Type},
        {"DepartmentGroupKey", Int64.Type}, {"ScenarioKey", Int64.Type}, {"AccountKey", Int64.Type},
        {"Amount", type number}}),
    // 只留損益科目（資產負債表、統計科目不納入）
    PnlOnly = Table.NestedJoin(Typed, {"AccountKey"}, 損益科目, {"科目鍵"}, "acc", JoinKind.Inner),
    DropAcc = Table.RemoveColumns(PnlOnly, {"acc"}),
    // 組織 → 幣別
    WithOrg = Table.NestedJoin(DropAcc, {"OrganizationKey"}, DimOrganization, {"OrganizationKey"}, "org", JoinKind.LeftOuter),
    OrgCols = Table.ExpandTableColumn(WithOrg, "org", {"CurrencyKey", "幣別"}),
    // 幣別 + 日期 → 當天的平均匯率（1 單位外幣兌多少美元）
    WithFx = Table.NestedJoin(OrgCols, {"CurrencyKey", "DateKey"}, FactCurrencyRate, {"CurrencyKey", "DateKey"}, "fx", JoinKind.LeftOuter),
    FxCols = Table.ExpandTableColumn(WithFx, "fx", {"AverageRate"}),
    Rate = Table.AddColumn(FxCols, "匯率", each if [幣別] = "USD" then 1 else [AverageRate], type number),
    Usd = Table.AddColumn(Rate, "美元金額", each [Amount] * [匯率], type number),
    Result = Table.RemoveColumns(Usd, {"CurrencyKey", "幣別", "AverageRate"})
in
    Result
```

- 驗收：新增一個暫時步驟 `Table.SelectRows(Result, each [匯率] = null)`，結果應為 0 列（外幣列都找得到匯率）。確認後刪除這個步驟。
- FactCurrencyRate 和 DimOrganization 讀取時要把 CurrencyKey、DateKey 設成整數，合併的兩邊型態才會一致。
- FactCurrencyRate：右鍵 → 取消勾選「啟用載入」。它只在這裡用，不必進入模型。
- 持股比例沒有套用，每個組織都以 100% 計入，和儀表板一致。

### FactSales：合併網路與經銷

```powerquery
let
    Internet = Table.AddColumn(FactInternetSales, "通路", each "網路", type text),
    Reseller = Table.AddColumn(FactResellerSales, "通路", each "經銷", type text),
    Combined = Table.Combine({Internet, Reseller})
in
    Combined
```

網路銷售沒有 EmployeeKey，合併後該欄是空值，屬於正常情況。FactInternetSales 和 FactResellerSales 兩張原始查詢都取消勾選「啟用載入」。

### DimProduct：雪花攤平成星型

```powerquery
let
    WithSub = Table.NestedJoin(DimProductRaw, {"ProductSubcategoryKey"}, DimProductSubcategory, {"ProductSubcategoryKey"}, "sub", JoinKind.LeftOuter),
    SubCols = Table.ExpandTableColumn(WithSub, "sub", {"EnglishProductSubcategoryName", "ProductCategoryKey"}),
    WithCat = Table.NestedJoin(SubCols, {"ProductCategoryKey"}, DimProductCategory, {"ProductCategoryKey"}, "cat", JoinKind.LeftOuter),
    CatCols = Table.ExpandTableColumn(WithCat, "cat", {"EnglishProductCategoryName", "產品類別"}),
    Renamed = Table.RenameColumns(CatCols, {{"EnglishProductSubcategoryName", "子類別"}})
in
    Renamed
```

子類別和類別兩張查詢都取消勾選「啟用載入」。沒有子類別的產品（零件）類別會是空值，但銷售事實表裡不會出現這些產品：`pbi_export.py` 的檢核「對不到產品類別的筆數」為 0。

## 3. 模型

| 從（多） | 到（一） | 說明 |
|---|---|---|
| FactFinance[DateKey] | 財務期間[DateKey] | 財務用自己的會計期間，不接 DimDate |
| FactFinance[OrganizationKey] | DimOrganization[OrganizationKey] | |
| FactFinance[DepartmentGroupKey] | DimDepartmentGroup[DepartmentGroupKey] | |
| FactFinance[ScenarioKey] | DimScenario[ScenarioKey] | |
| FactFinance[AccountKey] | 損益科目[科目鍵] | |
| FactSales[OrderDateKey] | DimDate[DateKey] | |
| FactSales[ProductKey] | DimProduct[ProductKey] | |
| FactSales[SalesTerritoryKey] | DimSalesTerritory[SalesTerritoryKey] | |
| FactSales[EmployeeKey] | DimEmployee[EmployeeKey] | 網路銷售為空值 |
| FactSalesQuota[DateKey] | DimDate[DateKey] | 配額日期都在季內，對應的年和季與 CalendarYear、CalendarQuarter 一致（已檢查 163 列） |
| FactSalesQuota[EmployeeKey] | DimEmployee[EmployeeKey] | |

- 所有關聯都是多對一、單向篩選。DimDate 和 DimEmployee 是 FactSales 和 FactSalesQuota 共用的維度，兩張事實表可以在同一張圖裡依員工和季比較。
- DimDate：資料表工具 → 標示為日期資料表，日期欄選 DimDate[Date]。DimDate 涵蓋 2005–2014 每一天，沒有缺日。
- 隱藏所有鍵值欄位，報表只顯示中文標籤欄位。
- 依其他資料行排序：財務期間[會計年度] 依 財務期間[年度序]；財務期間[期間] 依 財務期間[期間序]。
- 損益科目新增計算資料行：

```DAX
路徑 = PATH ( '損益科目'[科目鍵], '損益科目'[上層鍵] )
```

本期淨利的上層鍵是空值，`pbi_export.py` 已處理。否則 PATH 會因為找不到上層科目而出錯。

- 新增一張不建關聯的「報表列」表，當作損益表矩陣的列：

```DAX
報表列 = SELECTCOLUMNS ( '損益科目', "科目鍵", '損益科目'[科目鍵], "科目", '損益科目'[科目],
                        "對淨利方向", '損益科目'[對淨利方向], "報表順序", '損益科目'[報表順序],
                        "縮排", '損益科目'[縮排], "小計", '損益科目'[小計] )
```

報表列[科目] 依 報表列[報表順序] 排序。

## 4. DAX 量值

### 財務

```DAX
-- 每一列依「對淨利方向」帶正負號後加總：收入為正，成本費用為負
_帶號金額 = SUMX ( FactFinance, FactFinance[美元金額] * RELATED ( '損益科目'[對淨利方向] ) )

-- 損益表矩陣用：每一列（含小計）都是它底下所有科目的加總，再轉回這一列自己的方向，所以費用顯示為正數
損益金額 =
VAR r = SELECTEDVALUE ( '報表列'[科目鍵] )
VAR d = SELECTEDVALUE ( '報表列'[對淨利方向] )
RETURN
    d * CALCULATE ( [_帶號金額], FILTER ( ALL ( '損益科目' ), PATHCONTAINS ( '損益科目'[路徑], r ) ) )

-- KPI 卡片用：固定科目（50 營業收入淨額、49 毛利、58 營業費用、48 營業利益、47 本期淨利）
營業收入淨額 = CALCULATE ( [_帶號金額], FILTER ( ALL ( '損益科目' ), PATHCONTAINS ( '損益科目'[路徑], 50 ) ) )
毛利 = CALCULATE ( [_帶號金額], FILTER ( ALL ( '損益科目' ), PATHCONTAINS ( '損益科目'[路徑], 49 ) ) )
營業費用 = - CALCULATE ( [_帶號金額], FILTER ( ALL ( '損益科目' ), PATHCONTAINS ( '損益科目'[路徑], 58 ) ) )
營業利益 = CALCULATE ( [_帶號金額], FILTER ( ALL ( '損益科目' ), PATHCONTAINS ( '損益科目'[路徑], 48 ) ) )
本期淨利 = CALCULATE ( [_帶號金額], FILTER ( ALL ( '損益科目' ), PATHCONTAINS ( '損益科目'[路徑], 47 ) ) )
毛利率 = DIVIDE ( [毛利], [營業收入淨額] )
營業利益率 = DIVIDE ( [營業利益], [營業收入淨額] )

-- 去年：會計年度不是真的日期，不能用 SAMEPERIODLASTYEAR，改成年度序減 1，並保留期間的篩選
營業收入淨額 去年 =
VAR y = MAX ( '財務期間'[年度序] )
RETURN CALCULATE ( [營業收入淨額], REMOVEFILTERS ( '財務期間'[會計年度] ), '財務期間'[年度序] = y - 1 )
營業收入淨額 年增率 = DIVIDE ( [營業收入淨額] - [營業收入淨額 去年], [營業收入淨額 去年] )
-- 營業費用、營業利益、本期淨利、損益金額的去年和年增率照同樣寫法，例如：
損益金額 去年 =
VAR y = MAX ( '財務期間'[年度序] )
RETURN CALCULATE ( [損益金額], REMOVEFILTERS ( '財務期間'[會計年度] ), '財務期間'[年度序] = y - 1 )
損益金額 差異 = [損益金額] - [損益金額 去年]
損益金額 差異率 = DIVIDE ( [損益金額 差異], ABS ( [損益金額 去年] ) )
占營收 = DIVIDE ( [損益金額], [營業收入淨額] )
```

- 損益表頁加上頁面層級篩選：DimScenario[情境] = 實際。
- `REMOVEFILTERS ( '財務期間'[會計年度] )` 不能省略：交叉分析篩選器篩的是會計年度，只換掉年度序的篩選，會計年度的篩選仍會留下，兩者衝突就會得到空白。

### 預算

```DAX
預算 = CALCULATE ( [損益金額], DimScenario[情境] = "預算" )

-- 實際只取有編預算的組織（美國五區和加拿大），兩邊才能比較
實際（預算範圍） =
VAR orgs = CALCULATETABLE ( VALUES ( FactFinance[OrganizationKey] ), DimScenario[情境] = "預算" )
RETURN CALCULATE ( [損益金額], DimScenario[情境] = "實際", KEEPFILTERS ( TREATAS ( orgs, DimOrganization[OrganizationKey] ) ) )

預算差異 = [實際（預算範圍）] - [預算]

-- 累計（折線圖 X 軸是期間）：期間依期間序排序，兩欄的篩選都要先移除
累計 實際（預算範圍） =
VAR p = MAX ( '財務期間'[期間序] )
RETURN CALCULATE ( [實際（預算範圍）], REMOVEFILTERS ( '財務期間'[期間], '財務期間'[期間序] ), '財務期間'[期間序] <= p )
累計 預算 =
VAR p = MAX ( '財務期間'[期間序] )
RETURN CALCULATE ( [預算], REMOVEFILTERS ( '財務期間'[期間], '財務期間'[期間序] ), '財務期間'[期間序] <= p )
預算差異率 = DIVIDE ( [預算差異], ABS ( [預算] ) )
-- 差異對淨利是否有利：收入多是有利，費用多是不利
差異有利 = SIGN ( [預算差異] ) * SELECTEDVALUE ( '報表列'[對淨利方向] )
```

預算只有 FY2011，範圍是美國五區和加拿大，而且沒有編營業外收支和所得稅，所以預算頁比到營業利益為止。預算頁加上頁面層級篩選：財務期間[會計年度] = FY2011。

### 銷售

```DAX
銷售額 = SUM ( FactSales[SalesAmount] )
產品成本 = SUM ( FactSales[TotalProductCost] )
銷售毛利 = [銷售額] - [產品成本]
銷售毛利率 = DIVIDE ( [銷售毛利], [銷售額] )
銷售數量 = SUM ( FactSales[OrderQuantity] )

-- DimDate 已標示為日期資料表，時間智慧函數會自動移除日期表上原有的年份篩選
銷售額 去年 = CALCULATE ( [銷售額], SAMEPERIODLASTYEAR ( DimDate[Date] ) )
銷售額 年增率 = DIVIDE ( [銷售額] - [銷售額 去年], [銷售額 去年] )
```

銷售頁的年度篩選器只保留 2011–2013。2010 年只有 12/29–31、2014 年只有 1 月，不是完整年度。

### 業務配額

```DAX
配額 = SUM ( FactSalesQuota[SalesAmountQuota] )
經銷銷售額 = CALCULATE ( [銷售額], FactSales[通路] = "經銷" )

-- 只算有配額的那幾季：2013 年的配額只到 Q3，直接用年度的經銷銷售額會多算 Q4
配額期間實際 =
SUMX (
    SUMMARIZE ( FactSalesQuota, DimEmployee[EmployeeKey], DimDate[CalendarYear], DimDate[CalendarQuarter] ),
    CALCULATE ( [經銷銷售額] )
)
配額達成率 = DIVIDE ( [配額期間實際], [配額] )
```

SUMMARIZE 要用 DimEmployee 和 DimDate 的欄位分組，不能用 FactSalesQuota[EmployeeKey]：篩選只會從維度傳到事實表，篩 FactSalesQuota 自己的欄位傳不到 FactSales。

## 5. 頁面與視覺效果

### 第 1 頁：損益表

| 儀表板 | 視覺效果 | 欄位與設定 |
|---|---|---|
| 篩選：會計年度、區域、國家 | 下拉式交叉分析篩選器 × 3 | 財務期間[會計年度]（單選，預設 FY2013）、DimOrganization[區域]、DimOrganization[國家] |
| 6 張 KPI | 卡片（新） | 營業收入淨額、毛利率、營業費用、營業利益、營業利益率、本期淨利；參考標籤放年增率或去年值 |
| 各期間營業收入淨額 | 折線圖 | X：財務期間[期間]；Y：營業收入淨額、營業收入淨額 去年 |
| 營業費用結構 | 橫條圖 | Y：報表列[科目]，視覺效果層級篩選只留營業費用底下的 10 個科目；X：損益金額 |
| 損益表 | 矩陣 | 列：報表列[科目]；值：損益金額、損益金額 去年、損益金額 差異、損益金額 差異率、占營收。小計列以規則把字型設為粗體【未實測】；縮排可在科目名稱前加全形空白，用計算資料行做 |

「顯示明細科目」開關可以用書籤做：建兩個書籤，一個篩選 報表列[縮排] ≤ 1，一個不篩選，再用按鈕切換。

### 第 2 頁：預算達成

| 儀表板 | 視覺效果 | 欄位與設定 |
|---|---|---|
| 3 張實際／預算 KPI | 卡片 | 報表列固定為營業收入淨額、營業費用、營業利益（視覺效果層級篩選），值：實際（預算範圍）、預算 |
| 累計營業收入淨額 | 折線圖 | X：財務期間[期間]；Y：累計 實際（預算範圍）、累計 預算；報表列篩選營業收入淨額 |
| 各組織營業利益差異 | 橫條圖 | Y：DimOrganization[組織]；X：預算差異（報表列篩選營業利益） |
| 預算差異表 | 矩陣 | 列：報表列[科目]（篩選到營業利益以上）；值：實際（預算範圍）、預算、預算差異、預算差異率；差異欄的字型色彩依 `差異有利` 套用規則 |
| 各部門營業費用差異 | 橫條圖 | Y：DimDepartmentGroup[部門]；X：預算差異（報表列篩選營業費用） |

### 第 3 頁：銷售分析

| 儀表板 | 視覺效果 | 欄位與設定 |
|---|---|---|
| 篩選：年度、通路、區域、產品類別 | 交叉分析篩選器 × 4 | DimDate[CalendarYear]、FactSales[通路]、DimSalesTerritory[區域]、DimProduct[產品類別] |
| 3 張 KPI | 卡片 | 銷售額、銷售毛利率、銷售數量，參考標籤放年增率 |
| 每月銷售額 | 折線圖 | X：DimDate[MonthNumberOfYear]；Y：銷售額、銷售額 去年 |
| 各通路／區域／產品類別 | 橫條圖 × 3 | 點長條就會交叉篩選整頁，和儀表板的點圖篩選相同 |
| 銷售額前 10 名子類別 | 資料表 | DimProduct[子類別]、銷售額、銷售毛利率、銷售額 年增率；視覺效果層級篩選「前 N 個」= 10，依銷售額 |

### 第 4 頁：業務配額

| 儀表板 | 視覺效果 | 欄位與設定 |
|---|---|---|
| 每季配額與實際 | 折線與群組直條圖 | X：DimDate[CalendarYear] 和 [CalendarQuarter]（關閉向下切入、展開到季）；直條：配額；折線：配額期間實際 |
| 業務員達成率 | 資料表 | DimEmployee[業務員]、[Title]、配額、配額期間實際、配額達成率；達成率加資料橫條，色彩規則 ≥ 1 綠、< 1 紅 |

原始資料沒有 2011 Q2 的配額，所以那一季不會出現。業務員姓名是範例資料庫裡的虛構人物。

### 第 5 頁：資料模型

放模型檢視的截圖，加上資料檢核表（讀 `out/checks.json`，或直接用文字方塊）和口徑說明。

## 6. 列層級安全性（RLS）

區域主管只能看自己區域的財務和銷售：

1. 模型化 → 管理角色 → 新增角色「北美」。
2. 資料表選 DimOrganization，切換到 DAX 編輯器，輸入 `[區域] = "北美"`；再選 DimSalesTerritory，輸入 `[區域] = "北美"`。
3. 「歐洲」「亞太」照同樣方式建立。
4. 模型化 → 以角色身分檢視，選「北美」，確認損益表只剩美國五區和加拿大、銷售只剩北美。

用同一套角色依登入者動態篩選：新增一張不建關聯的「使用者區域」表（Email、區域），建一個角色，規則為：

```DAX
-- DimOrganization
[區域] IN CALCULATETABLE ( VALUES ( 使用者區域[區域] ), 使用者區域[Email] = USERPRINCIPALNAME () )
-- DimSalesTerritory 同上
```

- 在 Power BI Desktop 不能把使用者加進角色，要發布後在服務的語意模型「安全性」頁面指派。
- 在服務中，RLS 只對工作區的「檢視者」生效，管理員、成員、參與者不受 RLS 限制。
- 配額頁不在這套角色的範圍內：FactSalesQuota 沒有區域欄位。如果把規則加在 DimEmployee，網路銷售沒有員工，可能整批被篩掉【未查證】，所以不建議這樣做。要限制配額頁，可以在 DimEmployee 加上區域欄位，並另外設計角色。

## 7. 發布與重新整理

- 常用 → 發佈，選擇工作區。
- 資料來源是本機 CSV，服務端要排程重新整理就需要閘道（個人模式即可），而且重新整理時那台電腦必須開機。
- 不想裝閘道的話，可以把 `pbi/` 放到 OneDrive 或 SharePoint，改用 Web 連接器讀線上版本的 CSV，Power BI 會定期同步檔案。
- 這份範例資料不會變動，作品展示不需要排程重新整理。

## 8. 驗收：Power BI 算出的數字要和儀表板一致

| 條件 | 指標 | 應得數字 |
|---|---|---|
| FY2013 | 營業收入淨額 | $39,955,825.88 |
| FY2013 | 營業費用 | $17,426,673.26 |
| FY2013 | 營業利益 | $9,989,196.41 |
| FY2013 | 本期淨利 | $7,642,405.12 |
| FY2013 | 毛利率 | 68.6% |
| FY2013，區域 = 歐洲 | 營業收入淨額 | $6,145,873.39 |
| FY2011 | 營業收入淨額 實際（預算範圍）／預算 | $19,975,873.47／$22,105,058.73 |
| FY2011 | 營業利益 實際（預算範圍）／預算 | $5,499,139.93／$7,422,755.27 |
| 2013 年 | 銷售額 | $49,926,384.50 |
| 2013 年 | 銷售額 去年 | $34,036,116.73 |
| 2013 年 | 網路／經銷銷售額 | $16,351,550.34／$33,574,834.16 |
| 2013 年 | Syed Abbas 配額／配額期間實際 | $73,000／$151,257.12 |

完整的 57 項比對見 `uv run check_pbi_model.py`。

參考資料：
- [SAMEPERIODLASTYEAR](https://learn.microsoft.com/dax/sameperiodlastyear-function-dax)
- [Power BI 的列層級安全性](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
- [RLS 設計指引](https://learn.microsoft.com/power-bi/guidance/rls-guidance)
- [Power BI 的資料重新整理](https://learn.microsoft.com/power-bi/connect-data/refresh-data)
- [重新整理 OneDrive／SharePoint 上的 CSV](https://learn.microsoft.com/power-bi/connect-data/refresh-csv-file-onedrive)
