"""AdventureWorksDW（微軟官方範例資料倉儲）→ 財務與銷售儀表板用的彙總檔（放在 out/）。

輸入：data/ 的官方 CSV（microsoft/sql-server-samples，MIT 授權，用 fetch_data.py 下載），欄名取自 data/instawdbdw.sql。
輸出（JSON，{"rows": [...], "meta": [...]}，meta 附上這支程式的原始碼）：
- accounts.json：損益表的科目樹（Net Income 底下的科目），含上層科目、加減方向、順序、層級
- fin.json：財務事實表依 會計年度 × 期間 × 組織 × 部門 × 情境（實際／預算）× 科目 彙總，金額換算成美元
- sales.json：網路與經銷銷售依 年 × 月 × 通路 × 區域 × 國家 × 產品類別 × 子類別 彙總
- quota.json：業務員每季配額與實際經銷銷售額
- checks.json：資料檢核（每張表的筆數、金額合計、對不上的鍵）

資料的日期在這個版本被整批位移過，財務事實表的日期不落在月底。這裡依日期先後把每個月的資料
編成會計期間 P01–P12（每 12 期一個會計年度）；每年最後幾筆筆數很少的結帳調整併入該年度 P12。
外幣組織（加拿大、法國、德國、澳洲）的金額依 FactCurrencyRate 當天的 AverageRate 換成美元
（AverageRate 是 1 單位外幣兌多少美元：英鎊約 1.4–1.7、澳幣約 0.5–0.7）。
持股比例（PercentageOfOwnership）沒有套用，各組織都以 100% 計入。
"""
import json
from pathlib import Path

import pandas as pd

from load import load

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"

ACCOUNT_ZH = {
    47: "本期淨利", 48: "營業利益", 49: "毛利", 50: "營業收入淨額", 51: "銷貨收入總額", 52: "關係企業銷貨",
    101: "一般銷貨", 53: "銷貨退回及調整", 54: "銷貨折讓", 55: "銷貨成本", 56: "標準成本", 57: "成本差異",
    58: "營業費用", 59: "人事費用", 60: "薪資", 61: "薪資稅", 62: "員工福利", 63: "佣金", 64: "差旅費",
    65: "交通費", 66: "住宿費", 67: "餐費", 68: "交際費", 69: "其他差旅", 70: "行銷費用", 71: "研討會",
    72: "行銷物料", 73: "辦公用品", 74: "專業服務費", 75: "電話及水電", 76: "電話費", 77: "水電費",
    78: "其他費用", 79: "折舊及攤銷", 80: "租賃改良折舊", 81: "運輸設備折舊", 82: "設備折舊",
    83: "辦公設備折舊", 84: "其他資產折舊", 85: "商譽攤銷", 87: "租金", 88: "營業外收支", 89: "利息收入",
    90: "利息費用", 91: "處分資產損益", 92: "其他收入", 93: "兌換損益", 94: "所得稅費用",
}
ORG_ZH = {
    3: ("北美", "美國", "美國東北區"), 4: ("北美", "美國", "美國西北區"), 5: ("北美", "美國", "美國中區"),
    6: ("北美", "美國", "美國東南區"), 7: ("北美", "美國", "美國西南區"), 8: ("北美", "加拿大", "加拿大"),
    11: ("歐洲", "法國", "法國"), 12: ("歐洲", "德國", "德國"), 13: ("亞太", "澳洲", "澳洲"),
}
DEPT_ZH = {1: "總部", 2: "管理部", 3: "存貨管理", 4: "製造", 5: "品保", 6: "研發", 7: "業務行銷"}
SCENARIO_ZH = {1: "實際", 2: "預算", 3: "預測"}
GROUP_ZH = {"North America": "北美", "Europe": "歐洲", "Pacific": "亞太"}
COUNTRY_ZH = {"United States": "美國", "Canada": "加拿大", "France": "法國", "Germany": "德國",
              "United Kingdom": "英國", "Australia": "澳洲"}
CATEGORY_ZH = {"Bikes": "自行車", "Components": "零組件", "Clothing": "服飾", "Accessories": "配件"}


def pnl_accounts() -> pd.DataFrame:
    """Net Income（47）底下的科目樹，依原本的科目順序排，算出層級。"""
    acc = load("DimAccount", ["AccountKey", "ParentAccountKey", "AccountDescription", "Operator"])
    children = acc.groupby("ParentAccountKey")["AccountKey"].apply(list).to_dict()
    rows, order = [], 0

    def walk(key, level):
        nonlocal order
        r = acc[acc.AccountKey == key].iloc[0]
        order += 1
        rows.append({"科目鍵": int(key), "上層鍵": None if pd.isna(r.ParentAccountKey) else int(r.ParentAccountKey),
                     "科目": ACCOUNT_ZH[int(key)], "英文科目": r.AccountDescription, "加減": r.Operator,
                     "順序": order, "層級": level, "末層": int(key) not in children})
        for c in sorted(children.get(float(key), []) or children.get(key, [])):
            walk(c, level + 1)

    walk(47, 0)
    df = pd.DataFrame(rows)
    # 對淨利的方向：從這個科目一路往上到本期淨利，把每一層的加減相乘。+1 代表數字變大對淨利有利（收入類），-1 代表不利（成本費用類）
    sign = {}
    parent = df.set_index("科目鍵")["上層鍵"].to_dict()
    opmap = df.set_index("科目鍵")["加減"].to_dict()
    for k in df["科目鍵"]:
        s, cur = 1, k
        while parent[cur] is not None and not pd.isna(parent[cur]):
            s *= 1 if opmap[cur] == "+" else -1
            cur = int(parent[cur])
        sign[k] = s
    df["對淨利方向"] = df["科目鍵"].map(sign)
    # 損益表的列印順序：小計（毛利、營業利益、本期淨利）排在它的明細後面，其他科目先列標題再列明細；
    # 縮排 = 深度扣掉上面有幾層小計
    subtotal = {47, 48, 49}
    kids = df.groupby("上層鍵")["科目鍵"].apply(lambda x: sorted(x, key=lambda k: df.set_index("科目鍵").at[k, "順序"])).to_dict()
    order, indent = {}, {}

    def emit(k, depth, subs):
        ch = kids.get(float(k), kids.get(k, []))
        if k in subtotal:
            for c in ch:
                emit(c, depth + 1, subs + 1)
            order[k] = len(order) + 1
        else:
            order[k] = len(order) + 1
            for c in ch:
                emit(c, depth + 1, subs)
        indent[k] = depth - subs if k not in subtotal else 0

    emit(47, 0, 0)
    df["報表順序"] = df["科目鍵"].map(order)
    df["縮排"] = df["科目鍵"].map(indent)
    df["小計"] = df["科目鍵"].isin(subtotal)
    return df.sort_values("報表順序").reset_index(drop=True)


def periods(dates: pd.Series) -> pd.DataFrame:
    """財務日期 → 會計年度與期間。筆數很少的日期（每年一次的結帳調整）併入前一期。"""
    counts = dates.value_counts().sort_index()
    main = [d for d, n in counts.items() if n >= 100]
    adj = [d for d, n in counts.items() if n < 100]
    m = {}
    for i, d in enumerate(main):
        m[d] = (f"FY{2011 + i // 12}", f"P{i % 12 + 1:02d}")
    for d in adj:
        prev = max(x for x in main if x < d)
        m[d] = m[prev]
    return pd.DataFrame([{"DateKey": d, "會計年度": fy, "期間": p} for d, (fy, p) in m.items()])


def finance(accounts: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    ff = load("FactFinance")
    org = load("DimOrganization", ["OrganizationKey", "CurrencyKey"])
    cur = load("DimCurrency", ["CurrencyKey", "CurrencyAlternateKey"])
    fx = load("FactCurrencyRate", ["CurrencyKey", "DateKey", "AverageRate"])
    fx["AverageRate"] = fx["AverageRate"].astype(float)

    leaf = set(accounts.loc[accounts["末層"], "科目鍵"])
    f = ff[ff.AccountKey.isin(leaf)].merge(org, on="OrganizationKey", how="left", validate="many_to_one")
    f = f.merge(fx, on=["CurrencyKey", "DateKey"], how="left", validate="many_to_one")
    usd = f.CurrencyKey == cur.loc[cur.CurrencyAlternateKey == "USD", "CurrencyKey"].iloc[0]
    f.loc[usd, "AverageRate"] = 1.0
    missing_fx = int(f.AverageRate.isna().sum())
    f["美元金額"] = f.Amount.astype(float) * f.AverageRate

    f = f.merge(periods(ff.DateKey), on="DateKey", how="left", validate="many_to_one")
    f["區域"] = f.OrganizationKey.map(lambda k: ORG_ZH[k][0])
    f["國家"] = f.OrganizationKey.map(lambda k: ORG_ZH[k][1])
    f["組織"] = f.OrganizationKey.map(lambda k: ORG_ZH[k][2])
    f["部門"] = f.DepartmentGroupKey.map(DEPT_ZH)
    f["情境"] = f.ScenarioKey.map(SCENARIO_ZH)
    out = (f.groupby(["會計年度", "期間", "區域", "國家", "組織", "部門", "情境", "AccountKey"], as_index=False)
             .agg(金額=("美元金額", "sum")).rename(columns={"AccountKey": "科目鍵"}))
    info = {"財務事實表筆數": len(ff), "損益科目筆數": len(f), "缺匯率筆數": missing_fx,
            "非損益科目筆數（資產負債表、統計科目，不納入）": len(ff) - len(f)}
    return out, info


def sales() -> tuple[pd.DataFrame, dict]:
    prod = load("DimProduct", ["ProductKey", "ProductSubcategoryKey"])
    sub = load("DimProductSubcategory", ["ProductSubcategoryKey", "EnglishProductSubcategoryName", "ProductCategoryKey"])
    cat = load("DimProductCategory", ["ProductCategoryKey", "EnglishProductCategoryName"])
    terr = load("DimSalesTerritory", ["SalesTerritoryKey", "SalesTerritoryCountry", "SalesTerritoryGroup"])
    p = prod.merge(sub, on="ProductSubcategoryKey", how="left").merge(cat, on="ProductCategoryKey", how="left")
    cols = ["ProductKey", "SalesTerritoryKey", "OrderDate", "SalesOrderNumber", "OrderQuantity", "SalesAmount", "TotalProductCost"]
    parts, info = [], {}
    for table, channel in [("FactInternetSales", "網路"), ("FactResellerSales", "經銷")]:
        d = load(table, cols)
        info[f"{table} 筆數"] = len(d)
        info[f"{table} 銷售額合計"] = round(float(d.SalesAmount.astype(float).sum()), 2)
        d["通路"] = channel
        parts.append(d)
    s = pd.concat(parts, ignore_index=True)
    s = s.merge(p, on="ProductKey", how="left", validate="many_to_one").merge(terr, on="SalesTerritoryKey", how="left", validate="many_to_one")
    info["對不到產品類別的筆數"] = int(s.EnglishProductCategoryName.isna().sum())
    info["對不到銷售區域的筆數"] = int(s.SalesTerritoryGroup.isna().sum())
    dt = pd.to_datetime(s.OrderDate)
    s["年"], s["月"] = dt.dt.year, dt.dt.month
    s["區域"] = s.SalesTerritoryGroup.map(GROUP_ZH)
    s["國家"] = s.SalesTerritoryCountry.map(COUNTRY_ZH)
    s["產品類別"] = s.EnglishProductCategoryName.map(CATEGORY_ZH)
    s["子類別"] = s.EnglishProductSubcategoryName
    for c in ["SalesAmount", "TotalProductCost"]:
        s[c] = s[c].astype(float)
    out = (s.groupby(["年", "月", "通路", "區域", "國家", "產品類別", "子類別"], as_index=False)
             .agg(銷售額=("SalesAmount", "sum"), 產品成本=("TotalProductCost", "sum"),
                  數量=("OrderQuantity", "sum"), 明細筆數=("SalesAmount", "size")))
    # 不在列層級四捨五入，避免加總時累積誤差
    info["銷售日期範圍"] = f"{dt.min().date()} 到 {dt.max().date()}"
    return out, info


def quota_periods(quota_dates: pd.Series) -> pd.DataFrame:
    """配額日期 → 配額期間（ADR-0014）。

    資料的日期被整批往前位移了幾天（ADR-0002），配額日期落在季初的前 2–3 天（20101229、20110331、20110701、
    20110929…），經銷訂單也一樣。用日曆季歸類的話，20110701 和 20110929 都算 2011 Q3，配額會算兩次。
    所以每筆配額的期間改成「這筆配額日期到下一筆配額日期的前一天」，名稱取起日往後 7 天所在的季。
    最後一期沒有下一筆，迄日取和前一期一樣長。"""
    starts = sorted(pd.to_datetime(pd.Series(quota_dates).astype(str)).unique())
    rows = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else start + (start - starts[i - 1])
        label = start + pd.Timedelta(days=7)
        rows.append({"期間序": i + 1, "起日": start, "迄日": end, "配額年度": label.year,
                     "季別": f"{label.year} Q{label.quarter}"})
    qp = pd.DataFrame(rows)
    # 名稱要剛好是一季接一季，沒有重複也沒有跳過
    n = qp["配額年度"] * 4 + qp["季別"].str[-1].astype(int)
    assert n.diff().iloc[1:].eq(1).all(), qp
    return qp


def assign_quota_period(dates: pd.Series, qp: pd.DataFrame) -> pd.Series:
    """每個日期 → 所屬的配額期間序（起日 <= 日期 < 迄日）；不在任何期間裡的是空值。"""
    d = pd.to_datetime(dates.astype(str))
    out = pd.Series(pd.NA, index=dates.index, dtype="Int64")
    for r in qp.itertuples():
        out[(d >= r.起日) & (d < r.迄日)] = r.期間序
    return out


def quota() -> tuple[pd.DataFrame, dict]:
    q = load("FactSalesQuota", ["EmployeeKey", "DateKey", "SalesAmountQuota"])
    emp = load("DimEmployee", ["EmployeeKey", "FirstName", "LastName", "Title"])
    r = load("FactResellerSales", ["EmployeeKey", "OrderDateKey", "SalesAmount"])
    qp = quota_periods(q.DateKey)
    q["期間序"] = assign_quota_period(q.DateKey, qp)
    r["期間序"] = assign_quota_period(r.OrderDateKey, qp)
    r["SalesAmount"] = r.SalesAmount.astype(float)
    actual = r.groupby(["EmployeeKey", "期間序"], as_index=False).agg(實際銷售額=("SalesAmount", "sum"))
    q = q.rename(columns={"SalesAmountQuota": "配額"})
    out = (q.merge(actual, on=["EmployeeKey", "期間序"], how="left", validate="one_to_one")
           .merge(qp, on="期間序", how="left").merge(emp, on="EmployeeKey", how="left"))
    out["實際銷售額"] = out["實際銷售額"].fillna(0)
    out["業務員"] = out.FirstName + " " + out.LastName
    out["職稱"] = out.Title.map({"Sales Representative": "業務代表", "North American Sales Manager": "北美業務經理",
                               "European Sales Manager": "歐洲業務經理", "Pacific Sales Manager": "亞太業務經理"}).fillna(out.Title)
    out = out.rename(columns={"配額年度": "年", "季別": "季度"})
    out["季"] = out["季度"].str[-1].astype(int)
    info = {"配額筆數": len(q), "配額期間": f"{out['季度'].min()} 到 {out['季度'].max()}",
            "有配額但該期沒有經銷銷售的筆數": int((out["實際銷售額"] == 0).sum()),
            "不在任何配額期間的經銷銷售筆數": int(r["期間序"].isna().sum())}
    return out[["業務員", "職稱", "年", "季", "季度", "配額", "實際銷售額"]], info


def write(name, df, code):
    meta = [{"label": "aw_export.py", "value": code, "type": "code", "lang": "python"},
            {"label": "Input", "value": "microsoft/sql-server-samples：samples/databases/adventure-works/data-warehouse-install-script（MIT 授權）"}]
    df = df.astype(object).where(df.notna(), None)
    rows = df.to_dict(orient="records")
    for r in rows:
        for k, v in r.items():
            if hasattr(v, "item"):
                r[k] = v.item()
    (OUT / name).write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{name}: {len(rows):,} 列")


def main():
    OUT.mkdir(exist_ok=True)
    code = Path(__file__).read_text(encoding="utf-8")
    acc = pnl_accounts()
    fin, fin_info = finance(acc)
    sal, sal_info = sales()
    quo, quo_info = quota()
    checks = pd.DataFrame([{"項目": k, "值": (f"{v:,}" if isinstance(v, (int, float)) else str(v))} for k, v in {**fin_info, **sal_info, **quo_info}.items()])
    for name, df in [("accounts.json", acc), ("fin.json", fin), ("sales.json", sal), ("quota.json", quo), ("checks.json", checks)]:
        write(name, df, code)
    print(checks.to_string(index=False))


if __name__ == "__main__":
    main()
