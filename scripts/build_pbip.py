"""產生 Power BI 專案（.pbip）的初版到 powerbi/：語意模型用 TMDL，報表用 PBIR。

一次性的起手式：內容照 docs/powerbi.md（Power Query、模型、DAX、RLS、頁面）。產生之後以 Power BI Desktop
存出來的檔案為準，不要再重跑這支程式蓋掉手動的修改（要重跑先加 --force）。

和 docs/powerbi.md 不一樣的地方（實測後要改回文件）：
- 每張表在 Power Query 裡明確寫型態，不用「偵測資料類型」
- FactFinance 拆成 FactFinanceRaw（只讀檔）和 FactFinance（只合併），避免舊版的 Formula.Firewall
- DimProductRaw 是讀 DimProduct.csv 的查詢（文件漏寫）
- FactSales 合併後再把 EmployeeKey 設成整數（只有經銷有這欄）
- 關掉自動日期/時間
- DAX 的中文表名加單引號（'財務期間'[年度序]）：沒加會語法錯誤 Invalid token（實測 2026-12-22）
- DimDate 加「年季」計算欄，業務配額的組合圖一季一個標籤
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
DATA_FOLDER = r"C:\path\to\aw-finance-sales\pbi" + "\\"
CN_TABLES = ("損益科目", "財務期間", "報表列")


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
       "對淨利方向", "報表順序", "縮排", "SalesPersonFlag")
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
    for name in ["DimOrganization", "DimDepartmentGroup", "DimScenario", "損益科目", "財務期間", "DimDate",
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
    ("FactSalesQuota", "DateKey", "DimDate", "DateKey"),
    ("FactSalesQuota", "EmployeeKey", "DimEmployee", "EmployeeKey"),
]
SORT_BY = {("財務期間", "會計年度"): "年度序", ("財務期間", "期間"): "期間序"}
HIDDEN_EXTRA = {("損益科目", "上層鍵"), ("損益科目", "路徑")}

MONEY = r"\$#,0;-\$#,0;\$0"   # 完整金額；卡片和圖表標籤在報表裡用「顯示單位：百萬」縮成 $39.96M
MONEY_K = MONEY
PCT = "0.0%;-0.0%;0.0%"
PCT_SIGNED = "+0.0%;-0.0%;0.0%"
GOOD, BAD, NEUTRAL = "#107C10", "#D13438", "#605E5C"


def delta_text(m: str, good_when_up: bool = True) -> list[tuple[str, str, str, str]]:
    """KPI 卡片的「較去年 +26.6%　有利」和顏色。顏色之外再寫「有利／不利」：紅綠色在綠色弱的人眼中差異只有 7.2，不能只靠顏色。"""
    sign = "" if good_when_up else "-"
    return [(f"{m} 較去年", f"""VAR ly = [{m} 去年]
VAR g = DIVIDE ( [{m}] - ly, ly )
VAR f = {sign}g
RETURN IF ( ISBLANK ( ly ), "沒有前一年可比較",
    "較去年 " & FORMAT ( g, "+0.0%;-0.0%;0.0%" ) & IF ( f > 0, "　有利", IF ( f < 0, "　不利", "" ) ) )""", "", "KPI 卡片的比較文字"),
            (f"{m} 較去年 顏色", f"""VAR ly = [{m} 去年]
VAR f = {sign}DIVIDE ( [{m}] - ly, ly )
RETURN IF ( ISBLANK ( ly ) || f = 0, "{NEUTRAL}", IF ( f > 0, "{GOOD}", "{BAD}" ) )""", "", "")]


def ratio_text(m: str) -> list[tuple[str, str, str, str]]:
    """比率類 KPI（毛利率、營業利益率）：和去年差幾個百分點，越高越有利。"""
    return [(f"{m} 較去年", f"""VAR ly = [{m} 去年]
VAR d = [{m}] - ly
RETURN IF ( ISBLANK ( ly ), "沒有前一年可比較",
    "去年 " & FORMAT ( ly, "0.0%" ) & IF ( d > 0, "　有利", IF ( d < 0, "　不利", "" ) ) )""", "", ""),
            (f"{m} 較去年 顏色", f"""VAR ly = [{m} 去年]
VAR d = [{m}] - ly
RETURN IF ( ISBLANK ( ly ) || d = 0, "{NEUTRAL}", IF ( d > 0, "{GOOD}", "{BAD}" ) )""", "", "")]


def last_year(m: str) -> str:
    return f"""VAR y = MAX ( 財務期間[年度序] )
RETURN CALCULATE ( [{m}], REMOVEFILTERS ( 財務期間[會計年度] ), 財務期間[年度序] = y - 1 )"""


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
          "損益表矩陣用：每一列是它底下所有科目的加總，再轉回這一列自己的方向")]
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
            m.append((f"{name} 年增率", f"DIVIDE ( [{name}] - [{name} 去年], [{name} 去年] )", PCT_SIGNED, ""))
    m += [("損益金額 去年", last_year("損益金額"), MONEY, ""),
          ("損益金額 差異", "[損益金額] - [損益金額 去年]", MONEY, ""),
          ("損益金額 差異率", "DIVIDE ( [損益金額 差異], ABS ( [損益金額 去年] ) )", PCT_SIGNED, ""),
          ("占營收", "DIVIDE ( [損益金額], [營業收入淨額] )", PCT, ""),
          ("預算", 'CALCULATE ( [損益金額], DimScenario[情境] = "預算" )', MONEY, ""),
          ("實際（預算範圍）", """VAR orgs = CALCULATETABLE ( VALUES ( FactFinance[OrganizationKey] ), DimScenario[情境] = "預算" )
RETURN CALCULATE ( [損益金額], DimScenario[情境] = "實際", KEEPFILTERS ( TREATAS ( orgs, DimOrganization[OrganizationKey] ) ) )""",
           MONEY, "實際只取有編預算的組織（美國五區和加拿大），兩邊才能比較"),
          ("預算差異", "IF ( ISBLANK ( [預算] ), BLANK (), [實際（預算範圍）] - [預算] )", MONEY,
           "沒有編預算的科目（營業外收支、所得稅）是空白，不是實際數"),
          ("累計 實際（預算範圍）", """VAR p = MAX ( 財務期間[期間序] )
RETURN CALCULATE ( [實際（預算範圍）], REMOVEFILTERS ( 財務期間[期間], 財務期間[期間序] ), 財務期間[期間序] <= p )""", MONEY, ""),
          ("累計 預算", """VAR p = MAX ( 財務期間[期間序] )
RETURN CALCULATE ( [預算], REMOVEFILTERS ( 財務期間[期間], 財務期間[期間序] ), 財務期間[期間序] <= p )""", MONEY, ""),
          ("預算差異率", "DIVIDE ( [預算差異], ABS ( [預算] ) )", PCT_SIGNED, ""),
          ("差異有利", "SIGN ( [預算差異] ) * SELECTEDVALUE ( 報表列[對淨利方向] )", "0",
           "差異對淨利是否有利：收入多是有利，費用多是不利")]
    m += delta_text("營業收入淨額") + delta_text("營業費用", good_when_up=False) + delta_text("營業利益") \
        + delta_text("本期淨利") + ratio_text("毛利率") + ratio_text("營業利益率")
    m += [("損益差異 顏色", f"""VAR d = [損益金額 差異]
VAR s = SELECTEDVALUE ( 報表列[對淨利方向] )
RETURN IF ( ISBLANK ( d ) || d = 0, "{NEUTRAL}", IF ( d * s > 0, "{GOOD}", "{BAD}" ) )""", "", "損益表差異欄的字色：對淨利有利綠、不利紅"),
          ("預算差異 顏色", f"""VAR d = [預算差異]
VAR s = SELECTEDVALUE ( 報表列[對淨利方向] )
RETURN IF ( ISBLANK ( d ) || d = 0, "{NEUTRAL}", IF ( d * s > 0, "{GOOD}", "{BAD}" ) )""", "", ""),
          ("損益差異 評估", """VAR d = [損益金額 差異]
VAR s = SELECTEDVALUE ( 報表列[對淨利方向] )
RETURN IF ( ISBLANK ( d ) || d = 0, BLANK (), IF ( d * s > 0, "有利", "不利" ) )""", "", "表格的「影響」欄：顏色之外再用文字說明"),
          ("預算差異 評估", """VAR d = [預算差異]
VAR s = SELECTEDVALUE ( 報表列[對淨利方向] )
RETURN IF ( ISBLANK ( d ) || d = 0, BLANK (), IF ( d * s > 0, "有利", "不利" ) )""", "", ""),
          ("損益表 重點", """VAR fy = SELECTEDVALUE ( 財務期間[會計年度] )
VAR g = [營業收入淨額 年增率]
VAR ge = [營業費用 年增率]
RETURN
    IF ( ISBLANK ( [營業收入淨額 去年] ), fy & " 是第一個會計年度，沒有前一年可比較",
        "營收 " & FORMAT ( g, "+0.0%;-0.0%" ) & "、營業費用 " & FORMAT ( ge, "+0.0%;-0.0%" )
            & IF ( ge > g, "，費用成長較快", "，營收成長較快" )
            & "；營業利益率 " & FORMAT ( [營業利益率], "0.0%" ) & "（去年 " & FORMAT ( [營業利益率 去年], "0.0%" ) & "）" )""",
           "", "損益表頁的標題：一句話講結論，跟著篩選器變"),
          ("預算 重點", """VAR op = CALCULATE ( DIVIDE ( [實際（預算範圍）], [預算] ), 報表列[科目鍵] = 48 )
VAR rev = CALCULATE ( [預算差異率], 報表列[科目鍵] = 50 )
VAR ex = CALCULATE ( [預算差異率], 報表列[科目鍵] = 58 )
RETURN "營業利益只達成預算的 " & FORMAT ( op, "0.0%" )
    & "：營收比預算" & IF ( rev < 0, "少 ", "多 " ) & FORMAT ( ABS ( rev ), "0.0%" )
    & "，營業費用比預算" & IF ( ex < 0, "少 ", "多 " ) & FORMAT ( ABS ( ex ), "0.0%" )""", "", "預算頁的標題"),
          ("報表列 底色", 'IF ( SELECTEDVALUE ( 報表列[縮排] ) = 0, "#F3F4F6", "#FFFFFF" )', "", "主要科目（沒有縮排的列）上淺灰底"),
          ("預算達成", f"""VAR b = [預算]
VAR f = [差異有利]
RETURN IF ( ISBLANK ( b ), BLANK (), "預算 " & FORMAT ( b / 1000000, "$#,0.00" ) & "M　差異 "
    & FORMAT ( [預算差異率], "+0.0%;-0.0%;0.0%" ) & IF ( f > 0, "　有利", IF ( f < 0, "　不利", "" ) ) )""", "",
           "預算頁 KPI 下方的文字。不寫「達成 108.8%」：費用超出預算是不利，「達成」會讓人以為是好事"),
          ("預算達成 顏色", f'IF ( [差異有利] > 0, "{GOOD}", IF ( [差異有利] < 0, "{BAD}", "{NEUTRAL}" ) )', "", "")]
    return m


SALES_MEASURES = [
    ("銷售額", "SUM ( FactSales[SalesAmount] )", MONEY, ""),
    ("產品成本", "SUM ( FactSales[TotalProductCost] )", MONEY, ""),
    ("銷售毛利", "[銷售額] - [產品成本]", MONEY, "銷售額減產品成本，和損益表的毛利不同口徑"),
    ("銷售毛利率", "DIVIDE ( [銷售毛利], [銷售額] )", PCT, ""),
    ("銷售數量", "SUM ( FactSales[OrderQuantity] )", "#,0", ""),
    ("銷售額 去年", "CALCULATE ( [銷售額], SAMEPERIODLASTYEAR ( DimDate[Date] ) )", MONEY, ""),
    ("銷售額 年增率", "DIVIDE ( [銷售額] - [銷售額 去年], [銷售額 去年] )", PCT_SIGNED, ""),
    ("經銷銷售額", 'CALCULATE ( [銷售額], FactSales[通路] = "經銷" )', MONEY, ""),
    ("銷售數量 去年", "CALCULATE ( [銷售數量], SAMEPERIODLASTYEAR ( DimDate[Date] ) )", "#,0", ""),
    ("銷售毛利率 去年", "CALCULATE ( [銷售毛利率], SAMEPERIODLASTYEAR ( DimDate[Date] ) )", PCT, ""),
    ("銷售 重點", """VAR y = SELECTEDVALUE ( DimDate[CalendarYear] )
VAR web = CALCULATE ( [銷售額 年增率], FactSales[通路] = "網路" )
VAR rs = CALCULATE ( [銷售額 年增率], FactSales[通路] = "經銷" )
RETURN y & " 年銷售額較去年 " & FORMAT ( [銷售額 年增率], "+0.0%;-0.0%" )
    & "：網路 " & FORMAT ( web, "+0.0%;-0.0%" ) & "、經銷 " & FORMAT ( rs, "+0.0%;-0.0%" ) & "（經銷只到 2013 年 11 月）"
""", "",
     "銷售頁的標題"),
] + delta_text("銷售額") + delta_text("銷售數量") + ratio_text("銷售毛利率")
QUOTA_MEASURES = [
    ("配額", "SUM ( FactSalesQuota[SalesAmountQuota] )", MONEY_K, ""),
    ("配額期間實際", """SUMX (
    SUMMARIZE ( FactSalesQuota, DimEmployee[EmployeeKey], DimDate[CalendarYear], DimDate[CalendarQuarter] ),
    CALCULATE ( [經銷銷售額] )
)""", MONEY_K, "只算有配額的那幾季：2013 年的配額只到 Q3，直接用年度的經銷銷售額會多算 Q4"),
    ("配額達成率", "DIVIDE ( [配額期間實際], [配額] )", PCT, ""),
    ("業務員數", "COUNTROWS ( FILTER ( VALUES ( DimEmployee[EmployeeKey] ), NOT ISBLANK ( [配額] ) ) )", "0", ""),
    ("達成人數", "COUNTROWS ( FILTER ( VALUES ( DimEmployee[EmployeeKey] ), [配額達成率] >= 1 ) )", "0", "配額達成率 100% 以上的業務員"),
    ("達成人數 文字", '"共 " & [業務員數] & " 位業務員"', "", ""),
    ("配額達成率 顏色", f'IF ( ISBLANK ( [配額達成率] ), "{NEUTRAL}", IF ( [配額達成率] >= 1, "{GOOD}", "{BAD}" ) )', "", ""),
    ("配額 重點", """VAR y = SELECTEDVALUE ( DimDate[CalendarYear] )
RETURN y & " 年 " & [業務員數] & " 位業務員中 " & [達成人數] & " 位達成配額，整體達成率 " & FORMAT ( [配額達成率], "0.0%" )""",
     "", "業務配額頁的標題"),
    ("配額達成率 文字", f'"配額 " & FORMAT ( [配額] / 1000, "$#,0" ) & "K　實際 " & FORMAT ( [配額期間實際] / 1000, "$#,0" ) & "K"', "", ""),
]
MEASURES = {"FactFinance": finance_measures(), "FactSales": SALES_MEASURES, "FactSalesQuota": QUOTA_MEASURES}

REPORT_ROWS_DAX = """SELECTCOLUMNS ( 損益科目, "科目鍵", 損益科目[科目鍵], "科目", 損益科目[科目],
    "對淨利方向", 損益科目[對淨利方向], "報表順序", 損益科目[報表順序],
    "縮排", 損益科目[縮排], "小計", 損益科目[小計],
    "科目顯示", REPT ( "　", 損益科目[縮排] ) & 損益科目[科目] )"""
REPORT_ROWS_COLS = [("科目鍵", "int64"), ("科目", "string"), ("對淨利方向", "int64"), ("報表順序", "int64"),
                    ("縮排", "int64"), ("小計", "boolean"), ("科目顯示", "string")]

ROLES = {"北美": "北美", "歐洲": "歐洲", "亞太": "亞太"}


def indent(text: str, n: int) -> str:
    return "\n".join(("\t" * n + line) if line.strip() else "" for line in text.splitlines())


def column_tmdl(table: str, col: str, dtype: str, calc_table=False) -> str:
    hidden = col.endswith(("Key", "鍵")) or (table, col) in HIDDEN_EXTRA
    numeric = dtype in ("int64", "double") and not hidden and not col.endswith(
        ("Year", "Quarter", "MonthNumberOfYear", "序", "方向", "順序", "縮排", "Flag", "LineNumber"))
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
    if name == "DimDate":
        # 業務配額的組合圖用：一季一個標籤（2013 Q1），依年季序排序
        out += ["\tcolumn 年季 = DimDate[CalendarYear] & \" Q\" & DimDate[CalendarQuarter]", "\t\tdataType: string",
                f"\t\tlineageTag: {tag(name, '年季')}", "\t\tsummarizeBy: none", "\t\tsortByColumn: 年季序", "",
                "\tcolumn 年季序 = DimDate[CalendarYear] * 10 + DimDate[CalendarQuarter]", "\t\tdataType: int64",
                "\t\tisHidden", f"\t\tlineageTag: {tag(name, '年季序')}", "\t\tsummarizeBy: none", ""]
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
        out += [c, ""]
    out += ["\tpartition 報表列 = calculated", "\t\tmode: import", "\t\tsource =", indent(daxq(REPORT_ROWS_DAX), 3), ""]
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
    names = list(tables) + ["報表列"]
    write(d / "model.tmdl", model_tmdl(names))
    write(d / "expressions.tmdl", expressions_tmdl())
    write(d / "relationships.tmdl", relationships_tmdl())
    for name, (m, cols) in tables.items():
        write(d / "tables" / f"{name}.tmdl", table_tmdl(name, m, cols))
    write(d / "tables" / "報表列.tmdl", report_rows_tmdl())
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
            raise SystemExit("powerbi/ 已經存在。這是一次性的起手式；確定要覆蓋 Power BI 裡的修改就加 --force")
        shutil.rmtree(OUT)
    from pbip_pages import THEME, pages  # 報表頁面和主題定義放在另一個檔案
    build_model()
    build_report(pages(), THEME)
    build_pbip()
    print(f"寫好 {OUT}")


if __name__ == "__main__":
    main()
