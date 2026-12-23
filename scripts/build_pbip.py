"""產生 Power BI 專案（.pbip）到 powerbi/：語意模型用 TMDL，報表用 PBIR（頁面和主題在 pbip_pages.py）。

powerbi/ 的內容都由這支程式產生，要改報表就改程式再重跑（`--force` 會整個覆蓋 powerbi/）。
在 Power BI Desktop 裡手動改的話，要把改動搬回程式，否則下次重跑會被蓋掉。

實測時踩到、已經寫回 docs/powerbi.md 的地方：
- 每張表在 Power Query 裡明確寫型態，不用「偵測資料類型」
- FactFinance 拆成 FactFinanceRaw（只讀檔）和 FactFinance（只合併），避免舊版的 Formula.Firewall
- DimProductRaw 是讀 DimProduct.csv 的查詢（文件漏寫）
- FactSales 合併後再把 EmployeeKey 設成整數（只有經銷有這欄）
- 關掉自動日期/時間
- DAX 的中文表名加單引號（'財務期間'[年度序]）：沒加會語法錯誤 Invalid token（實測 2026-12-22）
- 業務配額用 Python 產生的「配額期間」表（ADR-0014），不用 DimDate 的日曆季
"""
import argparse
import re
import csv
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "pbi"
OUT = ROOT / "powerbi"
NAME = "AWFinanceSales"
# Power Query 的 DataFolder 參數預設值。repo 是公開的，所以放範例路徑，不放開發者電腦上的路徑。
# 打開後到「編輯參數」改成自己電腦上 pbi/ 的路徑；scripts/pbi_preview.sh 預覽時會暫時換成這台電腦的路徑
DATA_FOLDER = "C:\\path\\to\\aw-finance-sales\\pbi\\"
CN_TABLES = ("損益科目", "財務期間", "配額期間", "報表列", "預算橋")


def daxq(dax: str) -> str:
    """DAX 的中文表名要加單引號：'財務期間'[年度序]。沒加引號會出現語法錯誤 Invalid token（實測 2026-12-22）。"""
    for t in CN_TABLES:
        dax = re.sub(rf"(?<!['\w]){t}(?![\w'])", f"'{t}'", dax)
    return dax


NS = uuid.UUID("5b7f1c2e-6a3d-4e8f-9c1b-2d4e6f8a0b1c")  # 固定命名空間：重跑時 lineageTag 不變


def tag(*parts) -> str:
    return str(uuid.uuid5(NS, "/".join(parts)))


def q(name: str) -> str:
    """TMDL 的名字：不是英數底線就加單引號。"""
    if name.replace("_", "").isascii() and name.replace("_", "").isalnum() and not name[0].isdigit():
        return name
    return "'" + name.replace("'", "''") + "'"


# ---------- Power Query ----------
INT = ("Key", "鍵", "Quantity", "LineNumber", "Year", "Quarter", "MonthNumberOfYear", "年度序", "期間序",
       "對淨利方向", "報表順序", "縮排", "SalesPersonFlag", "配額年度")
NUM = ("Amount", "Rate", "Cost", "Quota")


def mtype(c: str) -> str:
    if c == "Date":
        return "type date"
    if c in ("小計", "末層"):
        return "type logical"
    if c.endswith(NUM):
        return "type number"
    if c.endswith(INT):
        return "Int64.Type"
    return "type text"


TMDL_TYPE = {"Int64.Type": "int64", "type number": "double", "type text": "string", "type date": "dateTime",
             "type logical": "boolean"}


def csv_columns(file: str) -> list[tuple[str, str]]:
    with open(PBI / f"{file}.csv", encoding="utf-8") as f:
        return [(c, mtype(c)) for c in next(csv.reader(f))]


def read_csv_m(file: str) -> str:
    cols = csv_columns(file)
    types = ",\n        ".join(f'{{"{c}", {t}}}' for c, t in cols)
    return f'''let
    Source = Csv.Document(File.Contents(DataFolder & "{file}.csv"),
                          [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{
        {types}}})
in
    Typed'''


FACT_FINANCE_M = '''let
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
    Result'''

FACT_SALES_M = '''let
    Internet = Table.AddColumn(FactInternetSales, "通路", each "網路", type text),
    Reseller = Table.AddColumn(FactResellerSales, "通路", each "經銷", type text),
    Combined = Table.Combine({Internet, Reseller}),
    // 只有經銷有 EmployeeKey，合併後重新指定型態，才能和 DimEmployee 建關聯
    Typed = Table.TransformColumnTypes(Combined, {{"EmployeeKey", Int64.Type}})
in
    Typed'''

DIM_PRODUCT_M = '''let
    WithSub = Table.NestedJoin(DimProductRaw, {"ProductSubcategoryKey"}, DimProductSubcategory, {"ProductSubcategoryKey"}, "sub", JoinKind.LeftOuter),
    SubCols = Table.ExpandTableColumn(WithSub, "sub", {"EnglishProductSubcategoryName", "ProductCategoryKey"}),
    WithCat = Table.NestedJoin(SubCols, {"ProductCategoryKey"}, DimProductCategory, {"ProductCategoryKey"}, "cat", JoinKind.LeftOuter),
    CatCols = Table.ExpandTableColumn(WithCat, "cat", {"EnglishProductCategoryName", "產品類別"}),
    Renamed = Table.RenameColumns(CatCols, {{"EnglishProductSubcategoryName", "子類別"}})
in
    Renamed'''

# 只在 Power Query 用、不載入模型的查詢：查詢名 → CSV 檔名
STAGING = {"FactFinanceRaw": "FactFinance", "FactCurrencyRate": "FactCurrencyRate",
           "FactInternetSales": "FactInternetSales", "FactResellerSales": "FactResellerSales",
           "DimProductRaw": "DimProduct", "DimProductSubcategory": "DimProductSubcategory",
           "DimProductCategory": "DimProductCategory"}


def loaded_tables() -> dict[str, tuple[str, list[tuple[str, str]]]]:
    """載入模型的表：表名 → (M, 輸出欄位與型態)。"""
    t = {}
    for name in ["DimOrganization", "DimDepartmentGroup", "DimScenario", "損益科目", "財務期間", "DimDate", "配額期間",
                 "DimSalesTerritory", "DimEmployee", "FactSalesQuota"]:
        t[name] = (read_csv_m(name), csv_columns(name))
    ff = csv_columns("FactFinance") + [("匯率", "type number"), ("美元金額", "type number")]
    t["FactFinance"] = (FACT_FINANCE_M, ff)
    rs = csv_columns("FactResellerSales")
    sales = [c for c in rs if c[0] != "EmployeeKey"] + [("EmployeeKey", "Int64.Type"), ("通路", "type text")]
    t["FactSales"] = (FACT_SALES_M, sales)
    prod = csv_columns("DimProduct") + [("子類別", "type text"), ("ProductCategoryKey", "Int64.Type"),
                                        ("EnglishProductCategoryName", "type text"), ("產品類別", "type text")]
    t["DimProduct"] = (DIM_PRODUCT_M, prod)
    return t


# ---------- 模型 ----------
RELATIONSHIPS = [
    ("FactFinance", "DateKey", "財務期間", "DateKey"),
    ("FactFinance", "OrganizationKey", "DimOrganization", "OrganizationKey"),
    ("FactFinance", "DepartmentGroupKey", "DimDepartmentGroup", "DepartmentGroupKey"),
    ("FactFinance", "ScenarioKey", "DimScenario", "ScenarioKey"),
    ("FactFinance", "AccountKey", "損益科目", "科目鍵"),
    ("FactSales", "OrderDateKey", "DimDate", "DateKey"),
    ("FactSales", "ProductKey", "DimProduct", "ProductKey"),
    ("FactSales", "SalesTerritoryKey", "DimSalesTerritory", "SalesTerritoryKey"),
    ("FactSales", "EmployeeKey", "DimEmployee", "EmployeeKey"),
    # 配額和經銷銷售都接配額期間：配額日期被位移過，不能用 DimDate 的日曆季（ADR-0014）
    ("FactSales", "OrderDateKey", "配額期間", "DateKey"),
    ("FactSalesQuota", "DateKey", "配額期間", "DateKey"),
    ("FactSalesQuota", "EmployeeKey", "DimEmployee", "EmployeeKey"),
]
SORT_BY = {("財務期間", "會計年度"): "年度序", ("財務期間", "期間"): "期間序", ("配額期間", "季別"): "期間序"}
HIDDEN_EXTRA = {("損益科目", "上層鍵"), ("損益科目", "路徑"), ("報表列", "費用分組序")}

MONEY = r"\$#,0;(\$#,0);\$0"   # 完整金額，負數加括號；卡片、圖表標籤在報表裡用「顯示單位：百萬」
MONEY_K = MONEY
PCT = "0.0%;-0.0%;0.0%"
PCT_SIGNED = "+0.0%;-0.0%;0.0%"
PCT_TREND = "▲ +0.0%;▼ -0.0%;0.0%"   # 年增率：三角形表示漲跌方向（照 Tableau 的損益表範本），顏色另外表示有利或不利
# 差異的顏色（ADR-0011）：藍有利、橘不利，沒有差異或不能比較時灰色。都由量值回傳，報表依欄位值設定格式。
# 同一個色相分深淺兩組：字小，要深一點才看得清楚（白底和淺灰底的對比都在 4.5:1 以上）；長條面積大，用亮一點的
TEXT = ("#0F6CBD", "#B84A12", "#5F6875")   # 有利、不利、沒有差異
BAR = ("#118DFF", "#E66C37", "#8A93A0")


def tone(expr: str, up_is_good: bool = True, colors: tuple = TEXT) -> str:
    """依數字的正負回傳顏色：正數有利（藍）、負數不利（橘）；費用這類「增加是不利」的反過來。"""
    fav, unfav, neutral = colors
    good, bad = (fav, unfav) if up_is_good else (unfav, fav)
    return f'VAR x = {expr} RETURN IF ( x > 0, "{good}", IF ( x < 0, "{bad}", "{neutral}" ) )'


KPI = {"營業收入淨額": 50, "毛利": 49, "營業費用": 58, "營業利益": 48, "本期淨利": 47}


def last_year(m: str) -> str:
    return f"""VAR y = MAX ( 財務期間[年度序] )
RETURN CALCULATE ( [{m}], REMOVEFILTERS ( 財務期間[會計年度] ), 財務期間[年度序] = y - 1 )"""


def finance_measures() -> list[tuple[str, str, str, str]]:
    """(名稱, DAX, 格式, 說明)"""
    m = [("_帶號金額", "SUMX ( FactFinance, FactFinance[美元金額] * RELATED ( 損益科目[對淨利方向] ) )", MONEY,
          "每一列依對淨利方向帶正負號後加總：收入為正，成本費用為負"),
         ("損益金額", """VAR r = SELECTEDVALUE ( 報表列[科目鍵] )
VAR d = SELECTEDVALUE ( 報表列[對淨利方向] )
RETURN
    d * CALCULATE ( [_帶號金額], FILTER ( ALL ( 損益科目 ), PATHCONTAINS ( 損益科目[路徑], r ) ) )""", MONEY,
          "損益表矩陣用：每一列是它底下所有科目的加總，再轉回這一列自己的方向"),
         ("損益金額 合計", "SUMX ( VALUES ( 報表列[科目鍵] ), [損益金額] )", MONEY,
          "一列包含好幾個科目時（例如營業費用的「其他 5 項」）逐科目算損益金額再加總")]
    for name, key in KPI.items():
        sign = "- " if name == "營業費用" else ""
        m.append((name, f"{sign}CALCULATE ( [_帶號金額], FILTER ( ALL ( 損益科目 ), PATHCONTAINS ( 損益科目[路徑], {key} ) ) )",
                  MONEY, f"科目 {key} 底下所有科目的加總"))
    m += [("毛利率", "DIVIDE ( [毛利], [營業收入淨額] )", PCT, ""),
          ("營業利益率", "DIVIDE ( [營業利益], [營業收入淨額] )", PCT, "")]
    for name in ["營業收入淨額", "營業費用", "營業利益", "本期淨利", "毛利率", "營業利益率"]:
        fmt = PCT if name.endswith("率") else MONEY
        m.append((f"{name} 去年", last_year(name), fmt,
                  "會計年度不是真的日期，不能用 SAMEPERIODLASTYEAR：改成年度序減 1，保留期間的篩選"))
        if not name.endswith("率"):
            m.append((f"{name} 年增率", f"IF ( [{name} 去年] > 0, DIVIDE ( [{name}] - [{name} 去年], [{name} 去年] ) )",
                      PCT_TREND, "去年是虧損（0 或負數）時不算年增率（財報寫 n.m.），否則由虧轉盈會顯示成負成長"))
            m.append((f"{name} 年增率 字色", tone(f"[{name} 年增率]", up_is_good=name != "營業費用"), "",
                      "卡片上年增率的字色：費用增加是不利（橘）"))
    m += [("損益金額 去年", last_year("損益金額"), MONEY, ""),
          ("損益金額 差異", "IF ( NOT ISBLANK ( [損益金額 去年] ), [損益金額] - [損益金額 去年] )", MONEY,
           "去年沒有資料（FY2011、新加入的組織）時是空白，不然差異會等於整個本年金額"),
          ("損益金額 差異率", "DIVIDE ( [損益金額 差異], ABS ( [損益金額 去年] ) )", PCT_SIGNED, ""),
          ("占營收", "DIVIDE ( [損益金額], [營業收入淨額] )", PCT, ""),
          ("預算", 'CALCULATE ( [損益金額], DimScenario[情境] = "預算" )', MONEY, ""),
          ("實際（預算範圍）", """VAR orgs = CALCULATETABLE ( VALUES ( FactFinance[OrganizationKey] ), DimScenario[情境] = "預算",
    REMOVEFILTERS ( DimDepartmentGroup ) )
RETURN CALCULATE ( [損益金額], DimScenario[情境] = "實際", KEEPFILTERS ( TREATAS ( orgs, DimOrganization[OrganizationKey] ) ) )""",
           MONEY, "實際只取有編預算的組織（美國五區和加拿大），兩邊才能比較"),
          ("預算差異", "IF ( ISBLANK ( [預算] ), BLANK (), [實際（預算範圍）] - [預算] )", MONEY,
           "沒有編預算的科目（營業外收支、所得稅）是空白，不是實際數"),
          ("預算差異率", "DIVIDE ( [預算差異], ABS ( [預算] ) )", PCT_SIGNED, "")]
    m += [("損益差異率 影響", "DIVIDE ( [損益差異 影響], ABS ( [損益金額 去年] ) )", PCT_SIGNED,
           "差異率照財務報表的慣例：正數有利、負數不利"),
          ("預算差異率 影響", "DIVIDE ( [預算差異 影響], ABS ( [預算] ) )", PCT_SIGNED, "差異率照財務報表的慣例：正數有利、負數不利"),
          ("損益差異 影響", "[損益金額 差異] * SELECTEDVALUE ( 報表列[對淨利方向] )", MONEY,
           "差異換算成對淨利的影響：正數有利、負數不利（費用增加是負數）"),
          ("預算差異 影響", "[預算差異] * SELECTEDVALUE ( 報表列[對淨利方向] )", MONEY, ""),
          ("損益差異 字色", tone("[損益差異 影響]"), "", "表格「有利(不利)」兩欄的字色"),
          ("預算差異 字色", tone("[預算差異 影響]"), "", ""),
          ("預算差異 長條顏色", tone("[預算差異 影響]", colors=BAR), "", "依組織、依部門的長條圖"),
          ("損益差異 影響 合計", "SUMX ( VALUES ( 報表列[科目鍵] ), [損益差異 影響] )", MONEY,
           "一列包含好幾個科目時（營業費用的「其他 5 項」）逐科目加總"),
          ("損益差異 合計 長條顏色", tone("[損益差異 影響 合計]", colors=BAR), "", "營業費用長條圖：比去年省是藍、比去年多花是橘"),
          ("橋 影響", """VAR s = SELECTEDVALUE ( 預算橋[順序] )
VAR k = SELECTEDVALUE ( 預算橋[科目鍵] )
RETURN IF ( s >= 2 && s <= 4, CALCULATE ( [預算差異 影響], 報表列[科目鍵] = k ) )""", MONEY,
           "預算橋中間三步：營收、銷貨成本、營業費用的差異對營業利益的影響"),
          ("橋 前一步累計", """VAR s = SELECTEDVALUE ( 預算橋[順序] )
VAR budget_op = CALCULATE ( [預算], 報表列[科目鍵] = 48 )
VAR prior = SUMX ( FILTER ( ALL ( 預算橋 ), 預算橋[順序] >= 2 && 預算橋[順序] < s ),
    VAR k = 預算橋[科目鍵] RETURN CALCULATE ( [預算差異 影響], 報表列[科目鍵] = k ) )
RETURN budget_op + prior""", MONEY, "變數不要叫 start、before：都是 DAX 的保留字，會整個量值語法錯誤"),
          ("橋 基底", """VAR d = [橋 影響]
VAR c = [橋 前一步累計]
RETURN IF ( NOT ISBLANK ( d ), MIN ( c, c + d ) )""", MONEY,
           "堆疊柱狀圖底下看不見的那一段，把差異的柱子抬到對的高度"),
          ("橋 預算或實際", """VAR s = SELECTEDVALUE ( 預算橋[順序] )
RETURN SWITCH ( s, 1, CALCULATE ( [預算], 報表列[科目鍵] = 48 ), 5, CALCULATE ( [實際（預算範圍）], 報表列[科目鍵] = 48 ) )""",
           MONEY, "預算橋頭尾的灰色柱子：預算營業利益、實際營業利益"),
          ("橋 有利", "VAR d = [橋 影響] RETURN IF ( d > 0, d )", MONEY, ""),
          ("橋 不利", "VAR d = [橋 影響] RETURN IF ( d < 0, -d )", MONEY,
           "不利的差異：疊加直條圖只能往上疊，所以取正值，靠「橋 基底」把它墊在對的位置"),
          ("報表列 底色", 'IF ( SELECTEDVALUE ( 報表列[縮排] ) = 0, "#F3F4F6", "#FFFFFF" )', "", "主要科目（沒有縮排的列）上淺灰底"),
          ]
    return m


SALES_MEASURES = [
    ("銷售額", "SUM ( FactSales[SalesAmount] )", MONEY, ""),
    ("產品成本", "SUM ( FactSales[TotalProductCost] )", MONEY, ""),
    ("銷售毛利", "[銷售額] - [產品成本]", MONEY, "銷售額減產品成本，和損益表的毛利不同口徑"),
    ("銷售毛利率", "DIVIDE ( [銷售毛利], [銷售額] )", PCT, ""),
    ("銷售數量", "SUM ( FactSales[OrderQuantity] )", "#,0", ""),
    ("銷售額 去年", "VAR y = MAX ( DimDate[CalendarYear] ) RETURN IF ( y - 1 >= 2011, CALCULATE ( [銷售額], SAMEPERIODLASTYEAR ( DimDate[Date] ) ) )", MONEY,
     "去年不是完整年度（2010 年只有 12/29–31）時是空白，ADR-0008"),
    ("銷售額 年增率", "IF ( NOT ISBLANK ( [銷售額] ), DIVIDE ( [銷售額] - [銷售額 去年], [銷售額 去年] ) )", PCT_TREND,
     "今年沒有銷售就不算年增率：7 個子類別 2012-11 之後停賣，不然會顯示 -100%"),
    ("銷售額 年增率 字色", tone("[銷售額 年增率]"), "", "比去年多是藍、比去年少是橘；去年沒有資料是灰"),
    ("銷售額 年增率 長條顏色", tone("[銷售額 年增率]", colors=BAR), "", ""),
    ("經銷銷售額", 'CALCULATE ( [銷售額], FactSales[通路] = "經銷" )', MONEY, ""),
    ("銷售數量 去年", "VAR y = MAX ( DimDate[CalendarYear] ) RETURN IF ( y - 1 >= 2011, CALCULATE ( [銷售數量], SAMEPERIODLASTYEAR ( DimDate[Date] ) ) )", "#,0", ""),
    ("銷售毛利率 去年", "VAR y = MAX ( DimDate[CalendarYear] ) RETURN IF ( y - 1 >= 2011, CALCULATE ( [銷售毛利率], SAMEPERIODLASTYEAR ( DimDate[Date] ) ) )", PCT, ""),
]
QUOTA_MEASURES = [
    ("配額", "SUM ( FactSalesQuota[SalesAmountQuota] )", MONEY_K, ""),
    ("配額期間實際", """SUMX (
    SUMMARIZE ( FactSalesQuota, DimEmployee[EmployeeKey], 配額期間[期間序] ),
    CALCULATE ( [經銷銷售額] )
)""", MONEY_K, "每位業務員只算有配額的那幾期的經銷銷售額（業務員是陸續加入的）"),
    ("配額達成率", "DIVIDE ( [配額期間實際], [配額] )", PCT, ""),
    ("業務員數", "COUNTROWS ( FILTER ( VALUES ( DimEmployee[EmployeeKey] ), NOT ISBLANK ( [配額] ) ) )", "0", ""),
    ("達成人數", "IF ( NOT ISBLANK ( [配額] ), COUNTROWS ( FILTER ( VALUES ( DimEmployee[EmployeeKey] ), [配額達成率] >= 1 ) ) + 0 )",
     "0", "配額達成率 100% 以上的業務員；沒有人達成時顯示 0，不是空白"),
    ("配額差額", "[配額期間實際] - [配額]", MONEY, "實際減配額：正數超過配額（藍），負數未達（橘）"),
    ("配額差額 字色", 'IF ( NOT ISBLANK ( [配額] ), IF ( [配額差額] >= 0, "#0F6CBD", "#B84A12" ) )', "",
     "剛好達成也算達成（藍）"),
    ("配額差額 長條顏色", 'IF ( NOT ISBLANK ( [配額] ), IF ( [配額差額] >= 0, "#118DFF", "#E66C37" ) )', "", ""),
]
MEASURES = {"FactFinance": finance_measures(), "FactSales": SALES_MEASURES, "FactSalesQuota": QUOTA_MEASURES}

BRIDGE_DAX = """DATATABLE ( "順序", INTEGER, "項目", STRING, "科目鍵", INTEGER,
    { { 1, "預算", 48 }, { 2, "營收", 50 }, { 3, "銷貨成本", 55 }, { 4, "營業費用", 58 }, { 5, "實際", 48 } } )"""

REPORT_ROWS_DAX = """SELECTCOLUMNS ( 損益科目, "科目鍵", 損益科目[科目鍵], "科目", 損益科目[科目],
    "對淨利方向", 損益科目[對淨利方向], "報表順序", 損益科目[報表順序],
    "縮排", 損益科目[縮排], "小計", 損益科目[小計],
    "科目顯示", REPT ( "　", 損益科目[縮排] ) & 損益科目[科目], "末層", 損益科目[末層],
    "費用分組", IF ( 損益科目[上層鍵] = 58,
        IF ( 損益科目[科目鍵] IN { 59, 63, 75, 79, 64 }, 損益科目[科目], "其他 5 項" ) ),
    "費用分組序", IF ( 損益科目[上層鍵] = 58,
        SWITCH ( 損益科目[科目鍵], 59, 1, 63, 2, 75, 3, 79, 4, 64, 5, 6 ) ) )"""
REPORT_ROWS_COLS = [("科目鍵", "int64"), ("科目", "string"), ("對淨利方向", "int64"), ("報表順序", "int64"),
                    ("縮排", "int64"), ("小計", "boolean"), ("科目顯示", "string"), ("末層", "boolean"),
                    ("費用分組", "string"), ("費用分組序", "int64")]

ROLES = {"北美": "北美", "歐洲": "歐洲", "亞太": "亞太"}


def indent(text: str, n: int) -> str:
    return "\n".join(("\t" * n + line) if line.strip() else "" for line in text.splitlines())


def column_tmdl(table: str, col: str, dtype: str, calc_table=False) -> str:
    hidden = col.endswith(("Key", "鍵")) or (table, col) in HIDDEN_EXTRA
    numeric = dtype in ("int64", "double") and not hidden and not col.endswith(
        ("Year", "Quarter", "MonthNumberOfYear", "序", "方向", "順序", "縮排", "Flag", "LineNumber", "年度"))
    lines = [f"\tcolumn {q(col)}", f"\t\tdataType: {dtype}"]
    if dtype == "double" and col in ("匯率", "AverageRate"):
        lines.append("\t\tformatString: 0.0000")
    elif dtype == "double":
        lines.append(f"\t\tformatString: {MONEY}")
    elif dtype == "dateTime":
        lines.append("\t\tformatString: yyyy-mm-dd")
    if hidden:
        lines.append("\t\tisHidden")
    if table == "DimDate" and col == "Date":
        lines.append("\t\tisKey")
    lines.append(f"\t\tlineageTag: {tag(table, col)}")
    lines.append(f"\t\tsummarizeBy: {'sum' if numeric else 'none'}")
    if calc_table:
        lines += ["\t\tisNameInferred", f"\t\tsourceColumn: [{col}]"]
    else:
        lines.append(f"\t\tsourceColumn: {col}")
    if (table, col) in SORT_BY:
        lines.append(f"\t\tsortByColumn: {q(SORT_BY[(table, col)])}")
    return "\n".join(lines)


def measure_tmdl(table: str, name: str, dax: str, fmt: str, desc: str) -> str:
    dax = daxq(dax)
    head = (f"\t/// {desc}\n" if desc else "") + f"\tmeasure {q(name)} ="
    body = f"{head}\n{indent(dax, 3)}" if "\n" in dax else f"{head} {dax}"
    props = ([f"\t\tformatString: {fmt}"] if fmt else []) + [f"\t\tlineageTag: {tag(table, 'measure', name)}"]
    if name.startswith("_"):
        props.insert(0, "\t\tisHidden")
    return body + "\n" + "\n".join(props)


def table_tmdl(name: str, m: str, cols: list[tuple[str, str]]) -> str:
    out = [f"table {q(name)}", f"\tlineageTag: {tag(name)}"]
    if name == "DimDate":
        out.append("\tdataCategory: Time")
    out.append("")
    for mname, dax, fmt, desc in MEASURES.get(name, []):
        out += [measure_tmdl(name, mname, dax, fmt, desc), ""]
    for col, mt in cols:
        out += [column_tmdl(name, col, TMDL_TYPE[mt]), ""]
    if name == "DimOrganization":
        out += ["\tcolumn 組織簡稱 = SUBSTITUTE ( DimOrganization[組織], \"美國\", \"\" )", "\t\tdataType: string",
                f"\t\tlineageTag: {tag(name, '組織簡稱')}", "\t\tsummarizeBy: none", ""]
    if name == "DimEmployee":
        out += ["\tcolumn 職稱 =",
                "\t\t\tSWITCH ( DimEmployee[Title], \"Sales Representative\", \"業務代表\",",
                "\t\t\t    \"North American Sales Manager\", \"北美業務經理\", \"European Sales Manager\", \"歐洲業務經理\",",
                "\t\t\t    \"Pacific Sales Manager\", \"亞太業務經理\", DimEmployee[Title] )", "\t\tdataType: string",
                f"\t\tlineageTag: {tag(name, '職稱')}", "\t\tsummarizeBy: none", ""]
    if name == "損益科目":
        out += [daxq("\tcolumn 路徑 = PATH ( 損益科目[科目鍵], 損益科目[上層鍵] )"), "\t\tdataType: string", "\t\tisHidden",
                f"\t\tlineageTag: {tag(name, '路徑')}", "\t\tsummarizeBy: none", ""]
    out += [f"\tpartition {q(name)} = m", "\t\tmode: import", "\t\tsource =", indent(m, 3), ""]
    out += ["\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def report_rows_tmdl() -> str:
    out = ["table 報表列", f"\tlineageTag: {tag('報表列')}", ""]
    for col, dt in REPORT_ROWS_COLS:
        c = column_tmdl("報表列", col, dt, calc_table=True)
        if col in ("科目", "科目顯示"):
            c += "\n\t\tsortByColumn: 報表順序"
        if col == "費用分組":  # 營業費用的前 5 大照金額排，「其他 5 項」固定放最後
            c += "\n\t\tsortByColumn: 費用分組序"
        out += [c, ""]
    out += ["\tpartition 報表列 = calculated", "\t\tmode: import", "\t\tsource =", indent(daxq(REPORT_ROWS_DAX), 3), ""]
    return "\n".join(out)


def bridge_tmdl() -> str:
    out = ["table 預算橋", f"\tlineageTag: {tag('預算橋')}", ""]
    for col, dt in [("順序", "int64"), ("項目", "string"), ("科目鍵", "int64")]:
        c = column_tmdl("預算橋", col, dt, calc_table=True)
        if col == "項目":
            c += "\n\t\tsortByColumn: 順序"
        out += [c, ""]
    out += ["\tpartition 預算橋 = calculated", "\t\tmode: import", "\t\tsource =", indent(BRIDGE_DAX, 3), ""]
    return "\n".join(out)


def expressions_tmdl() -> str:
    out = [f'expression DataFolder = "{DATA_FOLDER}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
           f"\tlineageTag: {tag('expr', 'DataFolder')}", "", "\tannotation PBI_ResultType = Text", ""]
    for name, file in STAGING.items():
        out += [f"expression {q(name)} =", indent(read_csv_m(file), 2), f"\tlineageTag: {tag('expr', name)}", "",
                "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def relationships_tmdl() -> str:
    out = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        out += [f"relationship {tag('rel', ft, fc, tt)}", f"\tfromColumn: {q(ft)}.{q(fc)}",
                f"\ttoColumn: {q(tt)}.{q(tc)}", ""]
    return "\n".join(out)


def roles_tmdl() -> dict[str, str]:
    return {r: "\n".join([f"role {q(r)}", "\tmodelPermission: read", "",
                          f'\ttablePermission DimOrganization = [區域] = "{v}"', "",
                          f'\ttablePermission DimSalesTerritory = [區域] = "{v}"', "",
                          # 配額是全公司的考核，業務員常跨區接單：區域角色看不到配額，不顯示算錯的達成率
                          "\ttablePermission FactSalesQuota = FALSE ()", "",
                          ])
            for r, v in ROLES.items()}


def model_tmdl(tables: list[str]) -> str:
    order = json.dumps(list(STAGING) + tables + ["DataFolder"], ensure_ascii=False)
    out = ["model Model", "\tculture: zh-TW", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
           "\tsourceQueryCulture: zh-TW", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull",
           "", f"annotation PBI_QueryOrder = {order}", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "",
           ]
    out += [f"ref table {q(t)}" for t in tables]
    out += [""] + [f"ref role {q(r)}" for r in ROLES] + [""]
    return "\n".join(out)


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")


def write_json(path: Path, obj):
    write(path, json.dumps(obj, ensure_ascii=False, indent=2))


def build_model():
    sm = OUT / f"{NAME}.SemanticModel"
    write_json(sm / "definition.pbism", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}})
    d = sm / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    tables = loaded_tables()
    names = list(tables) + ["報表列", "預算橋"]
    write(d / "model.tmdl", model_tmdl(names))
    write(d / "expressions.tmdl", expressions_tmdl())
    write(d / "relationships.tmdl", relationships_tmdl())
    for name, (m, cols) in tables.items():
        write(d / "tables" / f"{name}.tmdl", table_tmdl(name, m, cols))
    write(d / "tables" / "報表列.tmdl", report_rows_tmdl())
    write(d / "tables" / "預算橋.tmdl", bridge_tmdl())
    for r, text in roles_tmdl().items():
        write(d / "roles" / f"{r}.tmdl", text)


# ---------- 報表 ----------
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"


def build_report(pages: list[dict], theme: dict):
    rp = OUT / f"{NAME}.Report"
    write_json(rp / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    d = rp / "definition"
    write_json(d / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    # 自訂主題：檔名加內容雜湊，Power BI 依檔名快取主題，內容改了檔名就跟著換
    import hashlib
    body = json.dumps(theme, ensure_ascii=False, indent=2)
    tname = f"AWFinance-{hashlib.sha1(body.encode()).hexdigest()[:8]}.json"
    theme = {**theme, "name": tname}
    write_json(rp / "StaticResources" / "RegisteredResources" / tname, theme)
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/report/2.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": tname, "reportVersionAtImport": "5.55", "type": "RegisteredResources"}},
        # 篩選窗格預設收合（照微軟 Regional Sales 範例），讀者要看再展開；頁面上的切片器才是主要的篩選方式
        "objects": {"outspacePane": [{"properties": {"expanded": {"expr": {"Literal": {"Value": "false"}}}}}]},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": tname, "path": tname, "type": "CustomTheme"}]}]})
    write_json(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                                             "pageOrder": [p["name"] for p in pages], "activePageName": pages[0]["name"]})
    for p in pages:
        pd_ = d / "pages" / p["name"]
        page = {"$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": p["name"], "displayName": p["displayName"],
                "displayOption": p.get("displayOption", "FitToPage"), "height": p.get("height", 720), "width": 1280}
        if p.get("filters"):
            page["filterConfig"] = {"filters": p["filters"]}
        if p.get("interactions"):
            page["visualInteractions"] = [{"source": s, "target": d, "type": "NoFilter"} for s, d in p["interactions"]]
        write_json(pd_ / "page.json", page)
        for v in p["visuals"]:
            write_json(pd_ / "visuals" / v["name"] / "visual.json", {"$schema": f"{SCHEMA}/visualContainer/2.0.0/schema.json", **v})


def build_pbip():
    write_json(OUT / f"{NAME}.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="powerbi/ 已經存在時照樣覆蓋")
    args = ap.parse_args()
    if OUT.exists():
        if not args.force:
            raise SystemExit("powerbi/ 已經存在。確定要用程式的版本覆蓋（Power BI 裡手動改的會不見）就加 --force")
        shutil.rmtree(OUT)
    from pbip_pages import THEME, pages  # 報表頁面和主題定義放在另一個檔案
    build_model()
    build_report(pages(), THEME)
    build_pbip()
    print(f"寫好 {OUT}")


if __name__ == "__main__":
    main()
