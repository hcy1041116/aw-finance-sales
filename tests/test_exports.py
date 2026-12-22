"""對帳測試：匯出的彙總和官方原始資料的筆數、金額要對得起來，損益表的恆等式要成立。"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import aw_export  # noqa: E402
import pbi_export  # noqa: E402
from load import load  # noqa: E402


@pytest.fixture(scope="module")
def accounts():
    return aw_export.pnl_accounts()


@pytest.fixture(scope="module")
def fin(accounts):
    return aw_export.finance(accounts)


def test_account_tree(accounts):
    assert len(accounts) == 48
    assert accounts["科目鍵"].is_unique and accounts["科目"].is_unique
    d = accounts.set_index("科目鍵")["對淨利方向"]
    # 收入類對淨利 +1，成本費用類 -1
    assert d[50] == 1 and d[51] == 1 and d[92] == 1
    assert d[53] == -1 and d[54] == -1 and d[55] == -1 and d[58] == -1 and d[90] == -1 and d[94] == -1
    order = accounts.set_index("科目鍵")["報表順序"]
    # 小計排在明細後面
    assert order[49] > order[55] > order[50]
    assert order[48] > order[58] > order[49]
    assert order[47] == accounts["報表順序"].max()


def test_periods_are_36_months():
    ff = load("FactFinance", ["DateKey"])
    p = aw_export.periods(ff.DateKey)
    main = p.drop_duplicates(["會計年度", "期間"])
    assert len(main) == 36
    assert sorted(main["會計年度"].unique()) == ["FY2011", "FY2012", "FY2013"]
    assert p["DateKey"].is_unique


def test_finance_reconciles(fin):
    out, info = fin
    assert info["缺匯率筆數"] == 0
    assert info["損益科目筆數"] + info["非損益科目筆數（資產負債表、統計科目，不納入）"] == info["財務事實表筆數"] == 39409
    # 美國組織不換匯：彙總後的美元金額要等於原始金額
    ff = load("FactFinance")
    us = ff[ff.OrganizationKey.isin([3, 4, 5, 6, 7]) & ff.AccountKey.isin(out["科目鍵"].unique())]
    got = out[out["國家"] == "美國"]["金額"].sum()
    assert got == pytest.approx(us.Amount.astype(float).sum(), abs=0.01)


def test_pnl_identities(fin, accounts):
    out, _ = fin
    sign = accounts.set_index("科目鍵")["對淨利方向"]
    parent = accounts.set_index("科目鍵")["上層鍵"]

    def under(k):
        keys = {k}
        changed = True
        while changed:
            new = set(parent[parent.isin(keys)].index) - keys
            changed = bool(new)
            keys |= new
        return keys

    def value(df, k):
        rows = df[df["科目鍵"].isin(under(k))]
        return sign[k] * (rows["金額"] * rows["科目鍵"].map(sign)).sum()

    for fy in ["FY2011", "FY2012", "FY2013"]:
        a = out[(out["情境"] == "實際") & (out["會計年度"] == fy)]
        net_sales, cogs, gp = value(a, 50), value(a, 55), value(a, 49)
        opex, op, other, tax, ni = value(a, 58), value(a, 48), value(a, 88), value(a, 94), value(a, 47)
        assert gp == pytest.approx(net_sales - cogs, abs=0.01)
        assert op == pytest.approx(gp - opex, abs=0.01)
        assert ni == pytest.approx(op + other - tax, abs=0.01)
    assert value(out[(out["情境"] == "實際") & (out["會計年度"] == "FY2013")], 50) == pytest.approx(39955825.88, abs=0.01)


def test_budget_scope(fin):
    out, _ = fin
    b = out[out["情境"] == "預算"]
    assert set(b["會計年度"]) == {"FY2011"}
    assert set(b["組織"]) == {"美國東北區", "美國西北區", "美國中區", "美國東南區", "美國西南區", "加拿大"}


def test_sales_reconcile():
    out, info = aw_export.sales()
    assert info["對不到產品類別的筆數"] == 0 and info["對不到銷售區域的筆數"] == 0
    assert out["明細筆數"].sum() == 60398 + 60855
    for table, ch in [("FactInternetSales", "網路"), ("FactResellerSales", "經銷")]:
        raw = load(table, ["SalesAmount"]).SalesAmount.astype(float).sum()
        assert out.loc[out["通路"] == ch, "銷售額"].sum() == pytest.approx(raw, abs=0.01)


def test_quota():
    out, info = aw_export.quota()
    assert len(out) == 163
    # 每筆配額都對得到同一期的經銷銷售，每筆經銷銷售都落在某一期（ADR-0014）
    assert info["有配額但該期沒有經銷銷售的筆數"] == 0
    assert info["不在任何配額期間的經銷銷售筆數"] == 0
    assert out["配額"].sum() == load("FactSalesQuota", ["SalesAmountQuota"]).SalesAmountQuota.astype(float).sum()
    reseller = load("FactResellerSales", ["SalesAmount"]).SalesAmount.astype(float).sum()
    # 每位業務員每期只有一筆配額，所以各期實際加總不會重複算
    assert not out.duplicated(["業務員", "季度"]).any()
    assert out["實際銷售額"].sum() <= reseller + 0.01


def test_quota_calendar_quarter_double_counts():
    """用日曆季歸類配額會出錯：20110701 和 20110929 都落在 2011 Q3，10 位業務員那一季各有兩筆配額。"""
    q = load("FactSalesQuota", ["EmployeeKey", "DateKey"])
    d = pd.to_datetime(q.DateKey.astype(str))
    dup = q.assign(y=d.dt.year, qq=d.dt.quarter).duplicated(["EmployeeKey", "y", "qq"], keep=False)
    assert sorted(q.loc[dup, "DateKey"].unique()) == [20110701, 20110929]
    qp = aw_export.quota_periods(q.DateKey)
    assert len(qp) == 12 and qp["季別"].is_unique


def test_pbi_tables():
    t = pbi_export.tables()
    acc = t["損益科目"]
    assert acc.loc[acc["科目鍵"] == 47, "上層鍵"].isna().all()
    assert acc["上層鍵"].dropna().isin(acc["科目鍵"]).all()
    d = t["DimDate"]
    assert pd.to_datetime(d["Date"]).diff().dropna().dt.days.eq(1).all()
    for fact, key in [("FactFinance", "DateKey"), ("FactSalesQuota", "DateKey")]:
        assert t[fact][key].isin(d["DateKey"]).all()
    # 配額和經銷銷售的日期都對得到配額期間
    qp = t["配額期間"]
    assert t["FactSalesQuota"]["DateKey"].isin(qp["DateKey"]).all()
    assert t["FactResellerSales"]["OrderDateKey"].isin(qp["DateKey"]).all()
    for fact in ["FactInternetSales", "FactResellerSales"]:
        assert t[fact]["OrderDateKey"].isin(d["DateKey"]).all()
        assert t[fact]["ProductKey"].isin(t["DimProduct"]["ProductKey"]).all()


def test_powerbi_logic_matches_dashboard(capsys):
    pbi_export.main()  # check_pbi_model 讀 pbi/ 的 CSV
    import check_pbi_model
    check_pbi_model.main()
    assert "全部一致" in capsys.readouterr().out


def test_load_strips_crlf():
    """DimProduct.csv 每行是 \r\n 結尾：最後一欄不能帶 \r。"""
    status = load("DimProduct", ["Status"]).Status
    assert not status.str.contains("\r").any()
    assert set(status) <= {"Current", ""}

