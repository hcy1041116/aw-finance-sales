"""把 AdventureWorksDW 官方 CSV 整理成 Power BI 直接讀的 CSV（放在 pbi/）。

官方檔案以 | 分隔、沒有表頭，Power Query 讀起來要手動補幾十個欄名。這支程式只做三件事：
1. 補上表頭、只留儀表板用得到的欄位（事實表維持明細粒度，不彙總）
2. 加上中文標籤（組織、部門、情境、區域、國家、產品類別）
3. 產生三張需要程式邏輯的維度表：
   - 財務期間.csv：財務日期 → 會計年度與期間（日期被整批位移過，邏輯同 aw_export.periods）
   - 配額期間.csv：每一天 → 所屬的配額期間（配額日期也被位移過，邏輯同 aw_export.quota_periods）
   - 損益科目.csv：科目樹攤平，含對淨利方向、報表順序、縮排、小計（邏輯同 aw_export.pnl_accounts）

匯率換算、星型模型的關聯、所有指標都留給 Power BI（Power Query 與 DAX），步驟見 docs/powerbi.md。
"""
from pathlib import Path

import pandas as pd

from aw_export import (CATEGORY_ZH, COUNTRY_ZH, DEPT_ZH, GROUP_ZH, ORG_ZH, SCENARIO_ZH, assign_quota_period,
                       periods, pnl_accounts, quota_periods)
from load import load

HERE = Path(__file__).resolve().parent
PBI = HERE / "pbi"


def tables() -> dict[str, pd.DataFrame]:
    t = {}
    ff = load("FactFinance", ["FinanceKey", "DateKey", "OrganizationKey", "DepartmentGroupKey", "ScenarioKey",
                              "AccountKey", "Amount"])
    t["FactFinance"] = ff
    t["FactCurrencyRate"] = load("FactCurrencyRate", ["CurrencyKey", "DateKey", "AverageRate"])
    cur = load("DimCurrency", ["CurrencyKey", "CurrencyAlternateKey"])
    org = load("DimOrganization", ["OrganizationKey", "OrganizationName", "CurrencyKey"])
    org = org.merge(cur, on="CurrencyKey", how="left", validate="many_to_one")
    org["區域"] = org.OrganizationKey.map(lambda k: ORG_ZH.get(k, (None,))[0])
    org["國家"] = org.OrganizationKey.map(lambda k: ORG_ZH.get(k, (None, None))[1])
    org["組織"] = org.OrganizationKey.map(lambda k: ORG_ZH.get(k, (None, None, None))[2])
    t["DimOrganization"] = org.rename(columns={"CurrencyAlternateKey": "幣別"})
    dept = load("DimDepartmentGroup", ["DepartmentGroupKey", "DepartmentGroupName"])
    dept["部門"] = dept.DepartmentGroupKey.map(DEPT_ZH)
    t["DimDepartmentGroup"] = dept
    sc = load("DimScenario", ["ScenarioKey", "ScenarioName"])
    sc["情境"] = sc.ScenarioKey.map(SCENARIO_ZH)
    t["DimScenario"] = sc

    acc = pnl_accounts()
    acc = acc[["科目鍵", "上層鍵", "科目", "英文科目", "對淨利方向", "報表順序", "縮排", "小計", "末層"]].copy()
    # 本期淨利是這張表的根：上層留空，DAX 的 PATH() 才不會因為找不到上層而出錯
    acc.loc[acc["科目鍵"] == 47, "上層鍵"] = None
    acc["上層鍵"] = acc["上層鍵"].astype("Int64")
    t["損益科目"] = acc
    per = periods(ff.DateKey)
    per["年度序"] = per["會計年度"].str[2:].astype(int)
    per["期間序"] = per["期間"].str[1:].astype(int)
    t["財務期間"] = per.sort_values("DateKey")

    d = load("DimDate", ["DateKey", "FullDateAlternateKey", "MonthNumberOfYear", "CalendarQuarter", "CalendarYear"])
    t["DimDate"] = d.rename(columns={"FullDateAlternateKey": "Date"})

    sales_cols = ["ProductKey", "OrderDateKey", "SalesTerritoryKey", "SalesOrderNumber", "SalesOrderLineNumber",
                  "OrderQuantity", "SalesAmount", "TotalProductCost"]
    t["FactInternetSales"] = load("FactInternetSales", sales_cols)
    t["FactResellerSales"] = load("FactResellerSales", sales_cols[:2] + ["EmployeeKey"] + sales_cols[2:])

    prod = load("DimProduct", ["ProductKey", "EnglishProductName", "ProductSubcategoryKey"])
    t["DimProduct"] = prod
    sub = load("DimProductSubcategory", ["ProductSubcategoryKey", "EnglishProductSubcategoryName", "ProductCategoryKey"])
    t["DimProductSubcategory"] = sub
    cat = load("DimProductCategory", ["ProductCategoryKey", "EnglishProductCategoryName"])
    cat["產品類別"] = cat.EnglishProductCategoryName.map(CATEGORY_ZH)
    t["DimProductCategory"] = cat

    terr = load("DimSalesTerritory", ["SalesTerritoryKey", "SalesTerritoryRegion", "SalesTerritoryCountry",
                                      "SalesTerritoryGroup"])
    terr["區域"] = terr.SalesTerritoryGroup.map(GROUP_ZH)
    terr["國家"] = terr.SalesTerritoryCountry.map(COUNTRY_ZH)
    t["DimSalesTerritory"] = terr
    emp = load("DimEmployee", ["EmployeeKey", "FirstName", "LastName", "Title", "SalesPersonFlag"])
    emp["業務員"] = emp.FirstName + " " + emp.LastName
    t["DimEmployee"] = emp
    # 官方的 CalendarYear、CalendarQuarter 是依位移後的日期算的，2011 Q3 有兩筆，不輸出，改接配額期間
    sq = load("FactSalesQuota", ["SalesQuotaKey", "EmployeeKey", "DateKey", "SalesAmountQuota"])
    t["FactSalesQuota"] = sq
    qp = quota_periods(sq.DateKey)
    days = d[["DateKey"]].copy()
    days["期間序"] = assign_quota_period(days.DateKey, qp)
    days = days.dropna(subset=["期間序"]).merge(qp[["期間序", "配額年度", "季別"]], on="期間序", validate="many_to_one")
    t["配額期間"] = days.sort_values("DateKey")
    return t


def main():
    PBI.mkdir(exist_ok=True)
    for name, df in tables().items():
        df.to_csv(PBI / f"{name}.csv", index=False, encoding="utf-8")
        print(f"{name}.csv: {len(df):,} 列, {len(df.columns)} 欄")


if __name__ == "__main__":
    main()
