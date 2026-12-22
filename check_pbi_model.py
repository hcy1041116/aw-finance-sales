"""用 pandas 照 docs/powerbi.md 的 Power Query 步驟和 DAX 量值重算一次，確認和答案（checks/page_values_*.json）一樣。

只讀 pbi/ 的 CSV（Power BI 會讀的那些檔），不讀 out/。每個函式對應文件裡的一個量值，註解寫的是對應的 DAX。
這不是在 Power BI 裡跑，只能確認「量值的邏輯」對；Power BI 本身的操作仍要在 Power BI Desktop 裡驗。
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PBI = HERE / "pbi"


def read(name):
    return pd.read_csv(PBI / f"{name}.csv")


# ---------- Power Query ----------
def fact_finance_usd() -> pd.DataFrame:
    """FactFinance → 合併 DimOrganization 取幣別 → 合併 FactCurrencyRate（CurrencyKey + DateKey）→ 美元金額。"""
    ff, org, fx = read("FactFinance"), read("DimOrganization"), read("FactCurrencyRate")
    f = ff.merge(org[["OrganizationKey", "CurrencyKey", "幣別"]], on="OrganizationKey", how="left")
    f = f.merge(fx, on=["CurrencyKey", "DateKey"], how="left")
    f["匯率"] = f["AverageRate"].where(f["幣別"] != "USD", 1.0)
    assert f["匯率"].notna().all(), "有外幣列找不到匯率"
    f["美元金額"] = f["Amount"] * f["匯率"]
    return f


def fact_sales() -> pd.DataFrame:
    """Table.Combine：網路 + 經銷，加一欄「通路」。"""
    i, r = read("FactInternetSales"), read("FactResellerSales")
    i["通路"], r["通路"] = "網路", "經銷"
    return pd.concat([i, r], ignore_index=True)


# ---------- 模型 ----------
acc = read("損益科目")
parent = dict(zip(acc["科目鍵"], acc["上層鍵"]))


def path(k):
    """PATH ( 損益科目[科目鍵], 損益科目[上層鍵] )"""
    out = [k]
    while not pd.isna(parent[out[-1]]):
        out.append(int(parent[out[-1]]))
    return out[::-1]


acc["路徑"] = acc["科目鍵"].map(path)
direction = dict(zip(acc["科目鍵"], acc["對淨利方向"]))
period = read("財務期間")
org = read("DimOrganization")
scen = read("DimScenario")
FIN = (fact_finance_usd()
       .merge(period, on="DateKey")
       .merge(org[["OrganizationKey", "區域", "國家"]], on="OrganizationKey")
       .merge(scen[["ScenarioKey", "情境"]], on="ScenarioKey")
       .merge(acc[["科目鍵", "路徑", "對淨利方向"]], left_on="AccountKey", right_on="科目鍵"))  # 只有損益科目接得上


def report_amount(f: pd.DataFrame, row_key: int) -> float:
    """報表金額 =
    VAR r = SELECTEDVALUE ( 報表列[科目鍵] )
    VAR d = SELECTEDVALUE ( 報表列[對淨利方向] )
    RETURN d * CALCULATE ( SUMX ( FactFinance, FactFinance[美元金額] * RELATED ( 損益科目[對淨利方向] ) ),
                           FILTER ( ALL ( 損益科目 ), PATHCONTAINS ( 損益科目[路徑], r ) ) )"""
    sel = f[f["路徑"].map(lambda p: row_key in p)]
    return direction[row_key] * float((sel["美元金額"] * sel["對淨利方向"]).sum())


def actual(fy, **flt):
    f = FIN[(FIN["情境"] == "實際") & (FIN["會計年度"] == fy)]
    for k, v in flt.items():
        f = f[f[k] == v]
    return f


def budget_scope(fy):
    """有預算的組織 = CALCULATETABLE ( VALUES ( FactFinance[OrganizationKey] ), DimScenario[ScenarioName] = "Budget" )
    實際(預算範圍) = CALCULATE ( [實際], KEEPFILTERS ( TREATAS ( 有預算的組織, DimOrganization[OrganizationKey] ) ) )"""
    b = FIN[(FIN["情境"] == "預算") & (FIN["會計年度"] == fy)]
    orgs = set(b["OrganizationKey"])
    a = actual(fy)
    return a[a["OrganizationKey"].isin(orgs)], b


SALES = (fact_sales().merge(read("DimDate"), left_on="OrderDateKey", right_on="DateKey")
         .merge(read("DimEmployee")[["EmployeeKey", "業務員"]], on="EmployeeKey", how="left"))


def quota_attainment(year):
    """配額 = SUM ( FactSalesQuota[SalesAmountQuota] )
    經銷銷售額 = CALCULATE ( [銷售額], FactSales[通路] = "經銷" )
    配額期間實際 = SUMX ( SUMMARIZE ( FactSalesQuota, DimEmployee[EmployeeKey], '配額期間'[期間序] ),
                          CALCULATE ( [經銷銷售額] ) )
    達成率 = DIVIDE ( [配額期間實際], [配額] )
    FactSales[OrderDateKey] 和 FactSalesQuota[DateKey] 都接 配額期間[DateKey]；年度篩選是 配額期間[配額年度]"""
    qp = read("配額期間")
    q = read("FactSalesQuota").merge(qp, on="DateKey", validate="many_to_one")
    q = q[q["配額年度"] == year]
    keys = q[["EmployeeKey", "期間序"]].drop_duplicates()
    s = (SALES[SALES["通路"] == "經銷"].merge(qp, left_on="OrderDateKey", right_on="DateKey", suffixes=("", "_qp"))
         .merge(keys, on=["EmployeeKey", "期間序"]))
    act = s.groupby("EmployeeKey")["SalesAmount"].sum()
    quo = q.groupby("EmployeeKey")["SalesAmountQuota"].sum()
    emp = read("DimEmployee").set_index("EmployeeKey")["業務員"]
    out = pd.DataFrame({"配額": quo, "實際": act}).fillna(0)
    out.index = out.index.map(emp)
    return out


def main():
    """答案是從儀表板頁面讀出來的數字（checks/page_values_*.json），不是從 out/ 重算；例外是配額（q_rep），改口徑後由 aw_export.quota() 重算（ADR-0014）。"""
    base = json.loads((HERE / "checks" / "page_values_base.json").read_text(encoding="utf-8"))
    na12 = json.loads((HERE / "checks" / "page_values_fy2012_na.json").read_text(encoding="utf-8"))
    rows = []

    def cmp(name, got, want, tol=0.01):
        rows.append({"項目": name, "Power BI 邏輯": f"{got:,.4f}", "答案": f"{want:,.4f}", "一致": abs(got - want) <= tol})

    p = base["pnl_kpi"]
    cmp("FY2013 營業收入淨額", report_amount(actual("FY2013"), 50), p["營收"])
    cmp("FY2013 營業費用", report_amount(actual("FY2013"), 58), p["營業費用"])
    cmp("FY2013 營業利益", report_amount(actual("FY2013"), 48), p["營業利益"])
    cmp("FY2013 本期淨利", report_amount(actual("FY2013"), 47), p["淨利"])
    cmp("FY2012 營業收入淨額（去年）", report_amount(actual("FY2012"), 50), p["營收去年"])
    cmp("FY2012 營業費用（去年）", report_amount(actual("FY2012"), 58), p["營業費用去年"])
    gm = report_amount(actual("FY2013"), 49) / report_amount(actual("FY2013"), 50)
    cmp("FY2013 毛利率", gm, p["毛利率"], 1e-9)
    cmp("FY2013 歐洲營業收入淨額", report_amount(actual("FY2013", 區域="歐洲"), 50), base["pnl_kpi_eu"]["營收"])
    n = na12["pnl_kpi"]
    cmp("FY2012 北美營業收入淨額", report_amount(actual("FY2012", 區域="北美"), 50), n["營收"])
    cmp("FY2011 北美營業收入淨額（去年）", report_amount(actual("FY2011", 區域="北美"), 50), n["營收去年"])
    cmp("FY2012 北美本期淨利", report_amount(actual("FY2012", 區域="北美"), 47), n["淨利"])
    a, b = budget_scope("FY2011")
    bk = base["bud_kpi"]
    for key, name, k in [(50, "營業收入淨額", "營收"), (58, "營業費用", "費用"), (48, "營業利益", "利益")]:
        cmp(f"FY2011 {name} 實際（預算範圍）", report_amount(a, key), bk[f"{k}實際"])
        cmp(f"FY2011 {name} 預算", report_amount(b, key), bk[f"{k}預算"])
    s13 = SALES[SALES["CalendarYear"] == 2013]
    s12 = SALES[SALES["CalendarYear"] == 2012]
    sk = base["s_kpi"]
    cmp("2013 銷售額", s13["SalesAmount"].sum(), sk["銷售額"])
    cmp("2012 銷售額（SAMEPERIODLASTYEAR）", s12["SalesAmount"].sum(), sk["銷售額去年"])
    cmp("2013 毛利率", 1 - s13["TotalProductCost"].sum() / s13["SalesAmount"].sum(), sk["毛利率"], 1e-9)
    cmp("2013 銷售數量", s13["OrderQuantity"].sum(), sk["數量"], 0)
    for ch in base["s_channel"]:
        cmp(f"2013 {ch['通路']}銷售額", s13.loc[s13["通路"] == ch["通路"], "SalesAmount"].sum(), ch["銷售額"])
    q = quota_attainment(2013)
    for r in base["q_rep"]:
        cmp(f"2013 {r['業務員']} 配額", q.loc[r["業務員"], "配額"], r["配額"], 0)
        cmp(f"2013 {r['業務員']} 配額期間實際", q.loc[r["業務員"], "實際"], r["實際銷售額"])

    df = pd.DataFrame(rows)
    print(df.to_string(index=False))
    assert df["一致"].all(), "有數字對不上"
    print(f"\n{len(df)} 項全部一致")


if __name__ == "__main__":
    main()
