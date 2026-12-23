# 用 Power BI 重做 AdventureWorks 財務與銷售儀表板

這份文件說明如何在 Power BI Desktop 重做這個儀表板：模型怎麼建、Power Query 要做哪些步驟、DAX 量值怎麼寫、每頁放哪些視覺效果、列層級安全性（RLS）怎麼設定，以及發布後怎麼重新整理。

分工：Python（`pbi_export.py`）只把官方 CSV 補上表頭、加上中文標籤，並產生三張需要程式邏輯的維度表（財務期間、損益科目、配額期間）。匯率換算、合併事實表、星型模型和所有指標都放在 Power BI 裡做。

> 實測（2026-12-22 首次、2026-12-23 改版後重測，Power BI Desktop 2.161，Microsoft Store 版）：`powerbi/AWFinanceSales.pbip` 是 `scripts/build_pbip.py` 照這份文件的 Power Query、DAX 和頁面**用程式產生**的，在 Desktop 開啟、重新整理後，用模型裡實際的 DAX 量值比對 116 個答案，再加上 3 項加總檢查、1 項「去年虧損時年增率空白」、9 項列層級安全性（RLS）檢查，129 項全部一致（`uv run scripts/check_powerbi.py`）。儀表板頁面的 116 個數字裡，業務配額的 51 個（17 位業務員 × 配額、實際、達成率）在 2026-12-23 改成配額期間（ADR-0014）時，改由 `aw_export.quota()` 重算：儀表板（Claude 製作的 artifact）還是舊口徑。所以這 51 項比的是 Python 和 DAX 兩份實作，不是和儀表板比；兩邊也共用 `aw_export.quota_periods()` 產生的配額期間表。其他 65 項仍然是儀表板頁面的數字。
>
> 從空白的 Power BI Desktop **手動照這份文件建一次**還沒做過（第 3 階段的教材會逐步實測）。手動操作的步驟（匯入主題、依欄位值設定格式、自訂標籤值、編輯互動）標了【未實測】。實測發現 DAX 的中文表名要加單引號（`'財務期間'[年度序]`），本文件已改正。4 頁的截圖在 `docs/screenshots/powerbi-*.png`。
>
> 標記說明：【未實測】表示還沒在 Power BI Desktop 實際操作過，【未查證】表示還沒對照官方文件。

## 1. 資料

執行 `uv run pbi_export.py`，產生 `pbi/` 資料夾，共 17 個 CSV（UTF-8、逗號分隔、含表頭）：

| 類型 | 檔案 | 列數 | 說明 |
|---|---|---|---|
| 事實 | FactFinance | 39,409 | 財務事實表，原幣金額，含實際與預算兩種情境 |
| 事實 | FactInternetSales／FactResellerSales | 60,398／60,855 | 網路與經銷銷售明細，在 Power Query 合併成 FactSales |
| 事實 | FactSalesQuota | 163 | 業務員每季配額（官方的 CalendarYear、CalendarQuarter 不輸出，見下面的配額期間） |
| 只在 Power Query 用 | FactCurrencyRate | 14,264 | 每日匯率，換算美元用，不載入模型 |
| 維度 | DimOrganization、DimDepartmentGroup、DimScenario | 14／7／3 | 組織（含幣別、區域、國家）、部門、情境 |
| 維度 | 損益科目 | 48 | 本期淨利底下的科目樹，含對淨利方向、報表順序、縮排、小計 |
| 維度 | 財務期間 | 39 | 財務日期 → 會計年度、期間 |
| 維度 | 配額期間 | 1,096 | 每一天 → 所屬的配額期間（2011 Q1–2013 Q4） |
| 維度 | DimDate | 3,652 | 2005–2014 每天一列 |
| 維度 | DimProduct、DimProductSubcategory、DimProductCategory | 606／37／4 | 在 Power Query 攤平成一張 DimProduct |
| 維度 | DimSalesTerritory、DimEmployee | 11／296 | 銷售區域、員工 |

三張由 Python 產生的維度表：

- **財務期間**：這個版本的資料日期被整批位移過，財務事實表的日期不在月底，例如 2010-12-29、2011-01-29。程式依日期先後把每個月編成期間 P01–P12，每 12 期為一個會計年度（FY2011–FY2013）。每年最後幾筆數量很少的結帳調整，併入當年度的 P12。
- **配額期間**：配額日期也被位移過，落在季初的前幾天（20101229、20110331、20110701、20110929……）。用日曆季歸類的話，20110701 和 20110929 都算 2011 Q3，配額會算兩次。所以每一期從這筆配額日期起，到下一筆配額日期的前一天，名稱取起日往後 7 天所在的季，共 12 期（ADR-0014）。
- **損益科目**：DimAccount 是父子結構，每個科目有自己的加減號。程式把每個科目一路往上到本期淨利的加減號相乘，得到「對淨利方向」：收入類是 +1，成本費用類是 -1。報表順序讓小計（毛利、營業利益、本期淨利）排在明細的後面。

## 2. Power Query

下面的程式碼就是 `powerbi/` 專案裡實際用的版本。幾個要注意的地方（都是實測時踩到的）：

- **每張表明確指定型態**：在查詢裡用 `Table.TransformColumnTypes` 寫出每一欄的型態，不用「偵測資料類型」。合併的兩邊型態不同時（一邊整數、一邊文字），Power Query 不會報錯，只會一列都對不到。
- **FactFinance 拆成兩個查詢**：`FactFinanceRaw` 只讀檔，`FactFinance` 只做合併。舊版 Power BI Desktop 不允許同一個查詢既讀資料來源、又參照其他查詢（`Formula.Firewall` 錯誤）；2026 年 7 月版之後預設放寬，但拆開在每個版本都能跑。
- **只在 Power Query 用、不載入模型的查詢**：FactFinanceRaw、FactCurrencyRate、FactInternetSales、FactResellerSales、DimProductRaw（讀 `DimProduct.csv`）、DimProductSubcategory、DimProductCategory。右鍵 → 取消勾選「啟用載入」。
- **第一次重新整理會問隱私等級**：資料夾選「組織」（Organizational）。這個設定存在自己電腦的 Power BI 裡，不在專案檔裡，每台電腦第一次都要設。
- 關掉「自動日期/時間」（檔案 → 選項 → 目前的檔案 → 資料載入）：已經有 DimDate，不需要 Power BI 替每個日期欄位產生隱藏的日期表。

先建立一個文字參數 `DataFolder`，值填 `pbi/` 資料夾的完整路徑，結尾要加 `\`。每張表用同一個模式讀取：

```powerquery
let
    Source = Csv.Document(File.Contents(DataFolder & "DimOrganization.csv"),
                          [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {
        {"OrganizationKey", Int64.Type},
        {"OrganizationName", type text},
        {"CurrencyKey", Int64.Type},
        {"幣別", type text},
        {"區域", type text},
        {"國家", type text},
        {"組織", type text}})
in
    Typed
```

型態的規則：`Key`、`鍵` 結尾和年、季、序號這類欄位用整數（`Int64.Type`），Amount、Rate、Cost、Quota 這類金額用小數（`type number`），DimDate[Date] 用日期，其他用文字。每一張表都照這個模式寫，只有欄位清單不同。

### FactFinance：只留損益科目，換算成美元

先建 `FactFinanceRaw`：照上面的模式讀 `FactFinance.csv`、指定型態，不載入模型。再建 `FactFinance` 只做合併：

```powerquery
let
    Typed = FactFinanceRaw,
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
- 持股比例沒有套用，每個組織都以 100% 計入，和儀表板一致。

### FactSales：合併網路與經銷

```powerquery
let
    Internet = Table.AddColumn(FactInternetSales, "通路", each "網路", type text),
    Reseller = Table.AddColumn(FactResellerSales, "通路", each "經銷", type text),
    Combined = Table.Combine({Internet, Reseller}),
    // 只有經銷有 EmployeeKey，合併後重新指定型態，才能和 DimEmployee 建關聯
    Typed = Table.TransformColumnTypes(Combined, {{"EmployeeKey", Int64.Type}})
in
    Typed
```

網路銷售沒有 EmployeeKey，合併後該欄是空值，屬於正常情況。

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

沒有子類別的產品（零件）類別會是空值，但銷售事實表裡不會出現這些產品：`pbi_export.py` 的檢核「對不到產品類別的筆數」為 0。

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
| FactSales[OrderDateKey] | 配額期間[DateKey] | 業務配額頁用：經銷銷售依配額期間歸類 |
| FactSalesQuota[DateKey] | 配額期間[DateKey] | 配額不接 DimDate：日曆季會把 2011 Q3 的配額算兩次（ADR-0014） |
| FactSalesQuota[EmployeeKey] | DimEmployee[EmployeeKey] | |

- 所有關聯都是多對一、單向篩選。配額期間和 DimEmployee 是 FactSales 和 FactSalesQuota 共用的維度，兩張事實表可以在同一張圖裡依業務員和配額期間比較。
- DimDate：資料表工具 → 標示為日期資料表，日期欄選 DimDate[Date]。DimDate 涵蓋 2005–2014 每一天，沒有缺日。
- 隱藏所有鍵值欄位，報表只顯示中文標籤欄位。
- 依其他資料行排序：財務期間[會計年度] 依 財務期間[年度序]；財務期間[期間] 依 財務期間[期間序]；配額期間[季別] 依 配額期間[期間序]。
- 損益科目新增計算資料行：

```DAX
路徑 = PATH ( '損益科目'[科目鍵], '損益科目'[上層鍵] )
```

本期淨利的上層鍵是空值，`pbi_export.py` 已處理。否則 PATH 會因為找不到上層科目而出錯。

- 新增一張不建關聯的計算資料表「報表列」，當作損益表和預算差異表的列：

```DAX
報表列 = SELECTCOLUMNS ( '損益科目', "科目鍵", '損益科目'[科目鍵], "科目", '損益科目'[科目],
    "對淨利方向", '損益科目'[對淨利方向], "報表順序", '損益科目'[報表順序],
    "縮排", '損益科目'[縮排], "小計", '損益科目'[小計],
    -- 依層級在科目名稱前加全形空白，表格裡看起來就有縮排
    "科目顯示", REPT ( "　", '損益科目'[縮排] ) & '損益科目'[科目], "末層", '損益科目'[末層],
    -- 營業費用圖用：前 5 大科目各一列，其餘合併成「其他 5 項」（ADR-0013）
    "費用分組", IF ( '損益科目'[上層鍵] = 58,
        IF ( '損益科目'[科目鍵] IN { 59, 63, 75, 79, 64 }, '損益科目'[科目], "其他 5 項" ) ),
    "費用分組序", IF ( '損益科目'[上層鍵] = 58,
        SWITCH ( '損益科目'[科目鍵], 59, 1, 63, 2, 75, 3, 79, 4, 64, 5, 6 ) ) )
```

報表列[科目] 和 報表列[科目顯示] 依 報表列[報表順序] 排序；報表列[費用分組] 依 報表列[費用分組序] 排序，「其他 5 項」固定在最後。

- 新增一張計算資料表「預算橋」，當作預算橋的 X 軸（ADR-0012）。項目依順序排序：

```DAX
預算橋 = DATATABLE ( "順序", INTEGER, "項目", STRING, "科目鍵", INTEGER,
    { { 1, "預算", 48 }, { 2, "營收", 50 }, { 3, "銷貨成本", 55 }, { 4, "營業費用", 58 }, { 5, "實際", 48 } } )
```

- 其他計算資料行：

```DAX
-- DimOrganization：圖表上的組織名稱去掉「美國」兩字（美國西南區 → 西南區），比較短
組織簡稱 = SUBSTITUTE ( DimOrganization[組織], "美國", "" )
-- DimEmployee：職稱翻成中文
職稱 = SWITCH ( DimEmployee[Title], "Sales Representative", "業務代表",
    "North American Sales Manager", "北美業務經理", "European Sales Manager", "歐洲業務經理",
    "Pacific Sales Manager", "亞太業務經理", DimEmployee[Title] )
```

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

-- 一列包含好幾個科目時（例如營業費用的「其他 5 項」），損益金額的 SELECTEDVALUE 會是空白，改成逐科目算再加總
損益金額 合計 = SUMX ( VALUES ( '報表列'[科目鍵] ), [損益金額] )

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
-- 去年是虧損（0 或負數）時不算年增率（財報寫 n.m.）：德國 FY2013 營業利益由虧轉盈，不擋的話會顯示 -1068.2%
營業收入淨額 年增率 = IF ( [營業收入淨額 去年] > 0, DIVIDE ( [營業收入淨額] - [營業收入淨額 去年], [營業收入淨額 去年] ) )
-- 營業費用、營業利益、本期淨利的去年和年增率，毛利率、營業利益率、損益金額的去年，都照同樣寫法，例如：
損益金額 去年 =
VAR y = MAX ( '財務期間'[年度序] )
RETURN CALCULATE ( [損益金額], REMOVEFILTERS ( '財務期間'[會計年度] ), '財務期間'[年度序] = y - 1 )
-- 去年沒有資料（FY2011、新加入的組織）時是空白，不然差異會等於整個本年金額
損益金額 差異 = IF ( NOT ISBLANK ( [損益金額 去年] ), [損益金額] - [損益金額 去年] )
損益金額 差異率 = DIVIDE ( [損益金額 差異], ABS ( [損益金額 去年] ) )
占營收 = DIVIDE ( [損益金額], [營業收入淨額] )

-- 差異換算成對淨利的影響：正數有利、負數不利（費用增加是負數），表格的「有利(不利)」顯示的是這個（ADR-0011）
損益差異 影響 = [損益金額 差異] * SELECTEDVALUE ( '報表列'[對淨利方向] )
-- 表格的「差異率」也照財務報表的慣例：正數有利、負數不利
損益差異率 影響 = DIVIDE ( [損益差異 影響], ABS ( [損益金額 去年] ) )
-- 顏色量值回傳色碼，報表用「依欄位值設定格式」套用。小字用深一點的藍、橘，長條用亮一點的（ADR-0011）
損益差異 字色 = VAR x = [損益差異 影響] RETURN IF ( x > 0, "#0F6CBD", IF ( x < 0, "#B84A12", "#5F6875" ) )
-- 年增率的字色：營業收入淨額、營業利益、本期淨利同樣寫法；營業費用增加是不利，藍、橘對調
營業收入淨額 年增率 字色 = VAR x = [營業收入淨額 年增率] RETURN IF ( x > 0, "#0F6CBD", IF ( x < 0, "#B84A12", "#5F6875" ) )
-- 營業費用長條圖：一列可能包含好幾個科目（「其他 5 項」），所以逐科目加總
損益差異 影響 合計 = SUMX ( VALUES ( '報表列'[科目鍵] ), [損益差異 影響] )
損益差異 合計 長條顏色 = VAR x = [損益差異 影響 合計] RETURN IF ( x > 0, "#118DFF", IF ( x < 0, "#E66C37", "#8A93A0" ) )
-- 主要科目（沒有縮排的列）上淺灰底，用在表格的「依欄位值設定背景色彩」
報表列 底色 = IF ( SELECTEDVALUE ( '報表列'[縮排] ) = 0, "#F3F4F6", "#FFFFFF" )
```

- 損益表頁加上頁面層級篩選：DimScenario[情境] = 實際。
- `REMOVEFILTERS ( '財務期間'[會計年度] )` 不能省略：交叉分析篩選器篩的是會計年度，只換掉年度序的篩選，會計年度的篩選仍會留下，兩者衝突就會得到空白。

### 預算

```DAX
預算 = CALCULATE ( [損益金額], DimScenario[情境] = "預算" )

-- 實際只取有編預算的組織（美國五區和加拿大），兩邊才能比較
實際（預算範圍） =
-- 範圍的粒度是組織：找組織時移除部門的篩選，否則各部門的差異加起來不等於營業費用的差異（ADR-0006）
VAR orgs = CALCULATETABLE ( VALUES ( FactFinance[OrganizationKey] ), DimScenario[情境] = "預算",
    REMOVEFILTERS ( DimDepartmentGroup ) )
RETURN CALCULATE ( [損益金額], DimScenario[情境] = "實際", KEEPFILTERS ( TREATAS ( orgs, DimOrganization[OrganizationKey] ) ) )

-- 沒有編預算的科目（營業外收支、所得稅）是空白，不是實際數
預算差異 = IF ( ISBLANK ( [預算] ), BLANK (), [實際（預算範圍）] - [預算] )
預算差異率 = DIVIDE ( [預算差異], ABS ( [預算] ) )
預算差異 影響 = [預算差異] * SELECTEDVALUE ( '報表列'[對淨利方向] )
預算差異率 影響 = DIVIDE ( [預算差異 影響], ABS ( [預算] ) )
預算差異 字色 = VAR x = [預算差異 影響] RETURN IF ( x > 0, "#0F6CBD", IF ( x < 0, "#B84A12", "#5F6875" ) )
預算差異 長條顏色 = VAR x = [預算差異 影響] RETURN IF ( x > 0, "#118DFF", IF ( x < 0, "#E66C37", "#8A93A0" ) )

-- 預算橋（ADR-0012）。中間三步：營收、銷貨成本、營業費用的差異對營業利益的影響
橋 影響 =
VAR s = SELECTEDVALUE ( '預算橋'[順序] )
VAR k = SELECTEDVALUE ( '預算橋'[科目鍵] )
RETURN IF ( s >= 2 && s <= 4, CALCULATE ( [預算差異 影響], '報表列'[科目鍵] = k ) )
-- 走到這一步之前的累計。變數不要叫 start、before：都是 DAX 的保留字
橋 前一步累計 =
VAR s = SELECTEDVALUE ( '預算橋'[順序] )
VAR budget_op = CALCULATE ( [預算], '報表列'[科目鍵] = 48 )
VAR prior = SUMX ( FILTER ( ALL ( '預算橋' ), '預算橋'[順序] >= 2 && '預算橋'[順序] < s ),
    VAR k = '預算橋'[科目鍵] RETURN CALCULATE ( [預算差異 影響], '報表列'[科目鍵] = k ) )
RETURN budget_op + prior
-- 疊加直條圖底下看不見的那一段，把差異的柱子墊到對的高度
橋 基底 =
VAR d = [橋 影響]
VAR c = [橋 前一步累計]
RETURN IF ( NOT ISBLANK ( d ), MIN ( c, c + d ) )
-- 頭尾的灰色柱子
橋 預算或實際 =
VAR s = SELECTEDVALUE ( '預算橋'[順序] )
RETURN SWITCH ( s, 1, CALCULATE ( [預算], '報表列'[科目鍵] = 48 ), 5, CALCULATE ( [實際（預算範圍）], '報表列'[科目鍵] = 48 ) )
橋 有利 = VAR d = [橋 影響] RETURN IF ( d > 0, d )
-- 疊加直條圖只能往上疊，不利的差異取正值
橋 不利 = VAR d = [橋 影響] RETURN IF ( d < 0, -d )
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
-- 去年不是完整年度（2010 年只有 12/29–31）時是空白，否則 2011 年的年增率會是 +4,643%（ADR-0008）
銷售額 去年 =
VAR y = MAX ( DimDate[CalendarYear] )
RETURN IF ( y - 1 >= 2011, CALCULATE ( [銷售額], SAMEPERIODLASTYEAR ( DimDate[Date] ) ) )
-- 今年沒有銷售就不算年增率：7 個子類別 2012-11 之後停賣，不然會顯示 -100%
銷售額 年增率 = IF ( NOT ISBLANK ( [銷售額] ), DIVIDE ( [銷售額] - [銷售額 去年], [銷售額 去年] ) )
銷售額 年增率 字色 = VAR x = [銷售額 年增率] RETURN IF ( x > 0, "#0F6CBD", IF ( x < 0, "#B84A12", "#5F6875" ) )
銷售額 年增率 長條顏色 = VAR x = [銷售額 年增率] RETURN IF ( x > 0, "#118DFF", IF ( x < 0, "#E66C37", "#8A93A0" ) )
-- 銷售數量 去年、銷售毛利率 去年 照同樣寫法（y - 1 >= 2011 才算）
```

銷售頁的年度篩選器只保留 2011–2013。2010 年只有 12/29–31、2014 年只有 1 月，不是完整年度。

### 業務配額

```DAX
配額 = SUM ( FactSalesQuota[SalesAmountQuota] )
經銷銷售額 = CALCULATE ( [銷售額], FactSales[通路] = "經銷" )

-- 每位業務員只算有配額的那幾期的經銷銷售額（業務員是陸續加入的）
配額期間實際 =
SUMX (
    SUMMARIZE ( FactSalesQuota, DimEmployee[EmployeeKey], '配額期間'[期間序] ),
    CALCULATE ( [經銷銷售額] )
)
配額達成率 = DIVIDE ( [配額期間實際], [配額] )
-- 實際減配額：正數超過配額（藍），負數未達（橘）
配額差額 = [配額期間實際] - [配額]
配額差額 字色 = IF ( NOT ISBLANK ( [配額] ), IF ( [配額差額] >= 0, "#0F6CBD", "#B84A12" ) )
配額差額 長條顏色 = IF ( NOT ISBLANK ( [配額] ), IF ( [配額差額] >= 0, "#118DFF", "#E66C37" ) )
業務員數 = COUNTROWS ( FILTER ( VALUES ( DimEmployee[EmployeeKey] ), NOT ISBLANK ( [配額] ) ) )
-- 沒有人達成時要顯示 0，不是空白
達成人數 = IF ( NOT ISBLANK ( [配額] ),
    COUNTROWS ( FILTER ( VALUES ( DimEmployee[EmployeeKey] ), [配額達成率] >= 1 ) ) + 0 )
```

SUMMARIZE 要用 DimEmployee 和配額期間的欄位分組，不能用 FactSalesQuota 自己的欄位：篩選只會從維度傳到事實表，篩 FactSalesQuota 自己的欄位傳不到 FactSales。

## 5. 頁面與視覺效果

### 共同的版面與格式

4 頁都是 1280×720（16:9），一個畫面看完，長的表格在表格裡捲動。版面照微軟的報表設計指引和官方範例報表 Corporate Spend：

- **8px 網格**：頁面邊界 24、元件間距 16。每頁由上到下是：頁首（品牌名稱、頁籤）→ 標題列（頁面標題＋一句用途，右邊是交叉分析篩選器）→ KPI 卡片列（y 120，高 112）→ 圖表區（y 248 到 680）→ 頁尾（資料來源、金額單位）。
- **頁籤**：頁面導覽器（Page navigator），選到的頁面藍底白字。
- **自訂主題**【未實測：在 Desktop 裡匯入主題的步驟。程式產生的主題檔在 `powerbi/AWFinanceSales.Report/StaticResources/RegisteredResources/`，檔名帶內容雜湊】：白色圓角卡片放在淺灰頁面上；折線圖的本年用深灰 `#3A4250`，去年、預算、配額這類對照用中灰 `#8A93A0`。藍、橘只表示有利、不利；藍色 `#257DE0` 只用在頁籤和表頭底線。
- **KPI 卡片**用新版卡片（cardVisual）：指標名稱、大數字（$39.96M），下面一行參考標籤（「年增率 ▲ +26.6%」）。金額的參考標籤用和大數字一樣的單位（百萬）。有兩個參考標籤時放在大數字右邊（「預算 $22.11M／有利(不利) ($2.13M)」）。大數字黑色；年增率、有利(不利)、差額依量值上藍、橘色。
- **圖表都有主標和副標**，例如「營業費用／本年；藍色比去年省，橘色比去年多花」。顏色的意思寫在副標，口徑放在圖表右上角的「?」說明鈕（視覺效果標頭的工具提示）。
- **差異**（ADR-0011）：照財務報表的慣例，表格的「有利(不利)」「有利(不利)%」是差異對利潤的影響：正數有利，括號（負數）不利，副標寫明。KPI 卡片的「年增率」是成長率，維持原本的正負號，所以營業費用的卡片是橘色的「年增率 ▲ +32.8%」，表格是「有利(不利)% -32.8%」。差異的數字用藍 `#0F6CBD`（有利）、橘 `#B84A12`（不利），長條用同色系亮一點的 `#118DFF`、`#E66C37`，都由「… 字色」「… 長條顏色」量值決定（格式設定的「欄位值」）。年增率的 ▲▼ 寫在格式字串裡：`▲ +0.0%;▼ -0.0%;0.0%`。
- **交叉分析篩選器排除空白值**（視覺效果層級篩選「不是空白」）：例如上層組織沒有區域，不排除的話清單會多一個「(空白)」。
- **篩選窗格預設收合**：頁面上的交叉分析篩選器才是主要的篩選方式。
- **頁尾**：資料來源，加上這一頁最重要的資料說明（例如「日曆年 2013 只有 11 批經銷訂單」）。說明鈕只有在 Power BI 裡看得到，靜態截圖和 PDF 看不到，所以會影響解讀的說明要放在頁面上。
- 長條圖每個類別至少要 20px，類別太多會出現捲軸。這是版面決定圖表內容的原因之一（見損益表頁的營業費用圖）。

### 第 1 頁：損益表

「所選會計年度與前一年比較」。頁面層級篩選：DimScenario[情境] = 實際。

| 位置 | 視覺效果 | 欄位與設定 |
|---|---|---|
| 標題列右側 | 下拉式交叉分析篩選器 × 3 | 財務期間[會計年度]（單選，預設 FY2013）、DimOrganization[區域]、DimOrganization[國家] |
| KPI 列 | 卡片 × 6 | 營業收入淨額、毛利率、營業費用、營業利益、營業利益率、本期淨利。金額的參考標籤放年增率，比率的放去年值 |
| 左（7 欄寬） | 資料表 | 報表列[科目顯示]、損益金額 去年、損益金額、損益差異 影響（欄名「有利(不利)」）、損益差異率 影響（欄名「有利(不利)%」）、占營收。有利(不利) 兩欄的字色依 `損益差異 字色`。依科目顯示排序；每一欄的背景色彩依 `報表列 底色` |
| 右上 | 折線圖 | X：財務期間[期間]；Y：營業收入淨額（本年）、營業收入淨額 去年 |
| 右下 | 橫條圖 | Y：報表列[費用分組]；X：損益金額 合計（本年）。視覺效果層級篩選：報表列[科目鍵] 是營業費用底下的 10 個科目。依費用分組排序（ADR-0013）。長條顏色依 `損益差異 合計 長條顏色` |

### 第 2 頁：預算達成

「FY2011　美國五區與加拿大　實際與預算比較」。頁面層級篩選：財務期間[會計年度] = FY2011。這頁沒有交叉分析篩選器：預算的範圍是固定的（ADR-0006）。

| 位置 | 視覺效果 | 欄位與設定 |
|---|---|---|
| KPI 列 | 卡片 × 3 | 實際（預算範圍），參考標籤是預算和有利(不利)（`預算差異 影響`）。不放達成率：費用的「達成 108.8%」看起來像超標完成，其實是超支；各自用視覺效果層級篩選固定報表列[科目鍵] = 50 營業收入淨額、58 營業費用、48 營業利益 |
| 左（6 欄寬） | 資料表 | 報表列[科目顯示]、實際（預算範圍）、預算、預算差異 影響（欄名「有利(不利)」）、預算差異率 影響（欄名「有利(不利)%」），兩欄的字色依 `預算差異 字色`。報表列篩選到營業利益以上的科目 |
| 右上 | 疊加直條圖（預算橋） | X：預算橋[項目]；Y：橋 基底（白色、不顯示標籤）、橋 預算或實際（灰）、橋 有利（藍）、橋 不利（橘）。差異的數字用「自訂標籤值」顯示在橋 基底的頂端，值是 `橋 影響`（ADR-0012）。【未實測：在 Desktop 介面裡設定自訂標籤值的步驟】 |
| 右下左 | 橫條圖 | Y：DimOrganization[組織簡稱]；X：預算差異 影響（報表列篩選營業利益）；依金額由小到大排序，標籤單位千元。長條顏色依 `預算差異 長條顏色` |
| 右下右 | 橫條圖 | Y：DimDepartmentGroup[部門]；X：預算差異 影響（報表列篩選營業費用）；其餘同上 |

### 第 3 頁：銷售分析

「所選年度與前一年比較」。

| 位置 | 視覺效果 | 欄位與設定 |
|---|---|---|
| 標題列右側 | 下拉式交叉分析篩選器 × 3 | DimDate[CalendarYear]（單選，預設 2013，只列 2011–2013）、FactSales[通路]、DimSalesTerritory[區域] |
| KPI 列 | 卡片 × 3 | 銷售額（參考標籤：年增率）、銷售毛利率（去年）、銷售數量（去年） |
| 上左 | 折線圖 | X：DimDate[MonthNumberOfYear]；Y：銷售額（本年）、銷售額 去年 |
| 上中、上右 | 橫條圖 × 2 | 依 DimProduct[產品類別]、DimSalesTerritory[區域] 的銷售額。長條顏色依 `銷售額 年增率 長條顏色` |
| 下左 | 橫條圖 | 依 FactSales[通路] 的銷售額，長條顏色同上 |
| 下右 | 資料表 | DimProduct[子類別]、銷售額、銷售毛利率、銷售額 年增率；依銷售額排序，全部子類別都列，在表格裡捲動 |

點長條會交叉篩選整頁，和儀表板的點圖篩選相同。2013 年停賣的 7 個子類別（Wheels、Forks 等，最後一筆在 2012-11-28）沒有銷售額，不會出現在表格裡。

### 第 4 頁：業務配額

「業務員每一期的配額與經銷銷售額」。這頁的「年」和「季」都是配額期間（ADR-0014），不是日曆年、季。

| 位置 | 視覺效果 | 欄位與設定 |
|---|---|---|
| 標題列右側 | 下拉式交叉分析篩選器 | 配額期間[配額年度]（單選，預設 2013） |
| KPI 列 | 卡片 × 3 | 配額達成率（參考標籤：配額）、配額期間實際（差額 = 配額差額）、達成人數（業務員 = 業務員數） |
| 左（5 欄寬） | 折線與群組直條圖 | X：配額期間[季別]；直條：配額期間實際（顏色依 `配額差額 長條顏色`）；線：配額（中灰）。第二座標軸關掉，兩者用同一把尺。年度篩選器不篩這張圖（編輯互動設成「無」【未實測：介面操作】），一直顯示 12 期 |
| 右（7 欄寬） | 資料表 | DimEmployee[業務員]、DimEmployee[職稱]、配額、配額期間實際、配額達成率、配額差額；達成率和差額的字色依 `配額差額 字色`；依達成率排序 |

12 期（2011 Q1 到 2013 Q4）每一期都有配額，也都有經銷銷售。業務員姓名是範例資料庫裡的虛構人物。

### 和 Claude 儀表板不同的地方

- 原本的第 5 頁「資料模型」拿掉了：資料來源寫在每頁的頁尾，口徑寫在各圖表的「?」說明鈕，正式報表一般不會放一整頁說明。
- 預算頁的「累計營業收入淨額」折線圖換成預算橋：預算達成要回答的是「差在哪裡」，橋直接畫出每一項差異。
- 銷售頁的子類別表格不限前 10 名，全部列出並在表格裡捲動；拿掉產品類別篩選器（產品類別的長條圖點一下就能篩選）。
- 損益表沒有「顯示明細科目」開關，全部科目都列出，主要科目上淺灰底。

## 6. 列層級安全性（RLS）

區域主管只能看自己區域的財務和銷售：

1. 模型化 → 管理角色 → 新增角色「北美」。
2. 資料表選 DimOrganization，切換到 DAX 編輯器，輸入 `[區域] = "北美"`；再選 DimSalesTerritory，輸入 `[區域] = "北美"`；再選 FactSalesQuota，輸入 `FALSE ()`（區域角色看不到配額，理由見下面）。
3. 「歐洲」「亞太」照同樣方式建立。
4. 模型化 → 以角色身分檢視，選「北美」，確認損益表只剩美國五區和加拿大、銷售只剩北美。

> 實測（2026-12-23）：`powerbi/` 的模型已建好這 3 個角色。用角色的身分查詢（連線字串加 `Roles=北美`），FY2013 營業收入淨額和 2013 年銷售額都等於不套角色、只篩該區域的數字，配額合計是 0，3 個角色 9 項全部一致（`uv run scripts/check_powerbi.py` 的最後 9 項）。北美角色只看得到 6 個組織。

用同一套角色依登入者動態篩選：新增一張不建關聯的「使用者區域」表（Email、區域），建一個角色，規則為【未實測：`powerbi/` 沒有建這個角色】：

```DAX
-- DimOrganization
[區域] IN CALCULATETABLE ( VALUES ( '使用者區域'[區域] ), '使用者區域'[Email] = USERPRINCIPALNAME () )
-- DimSalesTerritory 同上
-- FactSalesQuota：和區域角色一樣看不到配額（理由見下面）
FALSE ()
```

中文表名一樣要加單引號。`tests/test_docs.py` 會檢查這份文件和 ADR 裡每一段 DAX 的中文表名都有加引號。

- 在 Power BI Desktop 不能把使用者加進角色，要發布後在服務的語意模型「安全性」頁面指派。
- 在服務中，RLS 只對工作區的「檢視者」生效，管理員、成員、參與者不受 RLS 限制。
- **區域角色看不到配額**（FactSalesQuota 的規則是 `FALSE ()`）。配額是全公司的考核，業務員常跨區接單：英國的 Jae Pak 有 6,738 筆經銷訂單在北美，加拿大的 José Saraiva 有 3,165 筆在歐洲。套用區域角色後，實際銷售額會被銷售區域篩掉，配額卻不會，算出來的達成率是錯的（審查時實測：2013 年北美角色 66.7%、歐洲角色 20.2%，全公司是 91.0%，當時還是舊口徑），而且 DAX 沒辦法移除 RLS 的篩選。所以讓角色看不到配額，配額頁在角色下是空白。要讓區域主管看自己業務員的配額，需要另外依業務員設計角色。

## 7. 發布與重新整理

- 常用 → 發佈，選擇工作區。
- 資料來源是本機 CSV，服務端要排程重新整理就需要閘道（個人模式即可），而且重新整理時那台電腦必須開機。
- 不想裝閘道的話，可以把 `pbi/` 放到 OneDrive 或 SharePoint，改用 Web 連接器讀線上版本的 CSV，Power BI 會定期同步檔案。
- 這份範例資料不會變動，作品展示不需要排程重新整理。

## 8. 驗收數字：Power BI 算出來要和這些數字一致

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
| 2013 配額年度 | Syed Abbas 配額／配額期間實際 | $205,000／$172,524.45 |
| 2013 配額年度 | 整體配額達成率／達成人數 | 83.8%／0 人（17 位業務員）。配額這兩列由 `aw_export.quota()` 算，儀表板上還是舊口徑的 91.0%／4 人 |

完整的 57 項比對見 `uv run check_pbi_model.py`（pandas 照 DAX 重算）；在 Power BI Desktop 裡用實際的量值比對 129 項見 `uv run scripts/check_powerbi.py`。

參考資料：
- [SAMEPERIODLASTYEAR](https://learn.microsoft.com/dax/sameperiodlastyear-function-dax)
- [Power BI 的列層級安全性](https://learn.microsoft.com/fabric/security/service-admin-row-level-security)
- [RLS 設計指引](https://learn.microsoft.com/power-bi/guidance/rls-guidance)
- [Power BI 的資料重新整理](https://learn.microsoft.com/power-bi/connect-data/refresh-data)
- [重新整理 OneDrive／SharePoint 上的 CSV](https://learn.microsoft.com/power-bi/connect-data/refresh-csv-file-onedrive)
