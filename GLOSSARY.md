# AdventureWorks 財務與銷售儀表板

用 AdventureWorksDW 的財務與銷售資料，做損益表、預算達成、銷售分析和業務配額達成率。這份名詞表定義專案裡每個詞的意思，文件、程式命名、報表標題都用這裡的說法。

## 期間

**會計年度（Fiscal year）**：
財務資料的年度，FY2011–FY2013，每年 12 個期間。由程式依財務日期的先後編出來，不是日曆年，也不是公司公告的會計年度（[ADR-0002](docs/adr/0002-fiscal-periods-by-date-order.md)）。FY2011 的第一個期間是 2010-12-29。
_Avoid_：年度、年（不說是哪一種）

**期間（Period）**：
會計年度裡的第幾期，P01–P12。一個期間對應財務事實表的一個日期。
_Avoid_：月、月份（期間的日期不在月底，不能當成日曆月）

**結帳調整（Closing adjustment）**：
每個會計年度最後一個數量很少的財務日期：2011-12-28（18 筆）、2012-12-27（28 筆）、2013-12-28（33 筆）。其他日期每個都有 975 筆以上。併入當年度的 P12。

**日曆年（Calendar year）**：
銷售用的年度，取自 DimDate 的 `CalendarYear`。業務配額不用日曆年，用配額年度（見〈配額期間〉）。銷售頁只看 2011–2013 年（[ADR-0008](docs/adr/0008-sales-years-2011-2013.md)）。

## 財務

**情境（Scenario）**：
財務資料是實際數還是預算數。DimScenario 還有「預測」，但財務事實表裡沒有預測的資料。

**原幣金額／美元金額**：
原幣金額是財務事實表的 `Amount`，用組織自己的幣別記。美元金額是原幣金額乘上當天的平均匯率（[ADR-0003](docs/adr/0003-convert-to-usd-at-daily-average-rate.md)）。報表上的財務數字都是美元金額。

**組織（Organization）**：
財務資料的記帳單位，例如美國東北區、加拿大、法國。有財務資料的組織共 9 個。

**損益科目（P&L account）**：
科目樹裡「本期淨利」底下的 48 個科目（含本期淨利）。資產負債表和統計科目不算（[ADR-0004](docs/adr/0004-pnl-accounts-and-direction.md)）。

**對淨利方向（Direction to net income）**：
一個科目的數字變大時，本期淨利變大還是變小：收入類是 +1，成本費用類是 -1。從這個科目沿著科目樹往上到本期淨利，把每一層的加減號相乘得到。
_Avoid_：正負號、借貸（和會計的借貸方向不是同一件事）

**小計科目**：
損益表上排在明細後面的三列：毛利、營業利益、本期淨利。營業收入淨額、營業費用底下也有科目，但它們是標題，排在明細前面。

**報表列（Report row）**：
Power BI 損益表矩陣的列，是損益科目的複本，不和事實表建關聯。每一列的金額是它底下所有科目的加總，再轉回這一列自己的方向，所以費用顯示為正數。

**毛利（Gross profit）**：
損益表的毛利：營業收入淨額減銷貨成本，來自財務事實表。
_Avoid_：和銷售毛利混用

**預算範圍（Budget scope）**：
有預算的那一塊：FY2011、美國五區和加拿大共 6 個組織、只到營業利益。和預算比較的實際數也只取這個範圍，稱為「實際（預算範圍）」（[ADR-0006](docs/adr/0006-budget-comparison-scope.md)）。

**對利潤的影響（Impact）**：
差異乘上這一列的對淨利方向：收入多、費用少是正數（有利），收入少、費用多是負數（不利）。Power BI 報表的「影響」欄和藍、橘長條畫的都是它（[ADR-0011](docs/adr/0011-variance-colors-blue-orange.md)）。
_Avoid_：直接用差異的正負號判斷好壞（費用增加的差異是正數，但對利潤不利）

**預算橋（Budget bridge）**：
從預算營業利益一步一步加上營收、銷貨成本、營業費用三項差異，走到實際營業利益的圖（[ADR-0012](docs/adr/0012-budget-bridge-stacked-column.md)）。
_Avoid_：瀑布圖（Power BI 內建的瀑布圖是另一個視覺效果，這裡沒有用）

## 銷售

**通路（Channel）**：
網路（FactInternetSales）或經銷（FactResellerSales）。兩張事實表在 Power Query 合併成 FactSales。

**銷售額（Sales amount）**：
銷售事實表的 `SalesAmount` 加總。

**銷售毛利（Sales margin）**：
銷售額減產品成本（`TotalProductCost`），來自銷售事實表。計算口徑和損益表的毛利不同，數字不能互相比對。
_Avoid_：毛利（不加「銷售」）

**區域（Region）**：
北美、歐洲、亞太。財務和銷售各有一個「區域」，名字一樣，但來源不同：財務的區域來自組織，歐洲只有法國和德國；銷售的區域來自銷售區域（DimSalesTerritory），歐洲還包括英國。兩個不是同一個維度，交叉分析篩選器不能共用。

## 業務配額

**配額（Quota）**：
業務員每一期的經銷銷售目標，FactSalesQuota 的 `SalesAmountQuota`。網路銷售沒有業務員，不算配額。

**配額期間（Quota period）**：
從一筆配額日期起，到下一筆配額日期的前一天。共 12 期，名稱是 2011 Q1 到 2013 Q4，年度稱為「配額年度」。日期被位移過，所以不用日曆季（[ADR-0014](docs/adr/0014-quota-periods-by-date-order.md)）。
_Avoid_：季（單講「季」會被當成日曆季）

**配額期間實際（Actual in quota periods）**：
業務員在「有配額的那幾期」的經銷銷售額。業務員是陸續加入的，加入之前沒有配額的期間不算（[ADR-0014](docs/adr/0014-quota-periods-by-date-order.md)）。這份資料裡實際排除的金額是 0，報表上的卡片直接叫「經銷銷售額」。

**配額達成率（Quota attainment）**：
配額期間實際除以配額。

## 驗證

**對帳（Reconciliation）**：
整理後的資料和官方原始資料比：筆數、金額合計要一樣，損益恆等式要成立。由 `tests/` 檢查。

**儀表板（Dashboard）**：
用 `out/*.json` 做的 Claude 儀表板，是 Power BI 報表的對照答案；截圖是 `docs/screenshots/pnl.png`、`budget.png`、`sales.png`、`quota.png`、`model.png`。README 放的是 Power BI 報表的截圖（`powerbi-*.png`）。配額頁還是舊口徑（日曆季），見 ADR-0014。
_Avoid_：報表（留給 Power BI）

**Power BI 報表（Power BI report）**：
照 `docs/powerbi.md` 在 Power BI Desktop 建的報表，讀 `pbi/*.csv`。

**頁面數字（Page values）**：
從儀表板頁面讀出來的數字，存在 `checks/page_values_*.json`。是比對的「答案」，不是從 `out/` 重算的。例外：業務配額的數字（`q_rep`）在 2026-12-23 改口徑時改由 `aw_export.quota()` 重算，檔案裡的 `q_rep_來源` 有寫（ADR-0014）。

**驗收數字（Acceptance values）**：
`docs/powerbi.md` 第 8 節表格裡的數字（13 列）。Power BI 報表算出來要和它們一樣，才算建對。
