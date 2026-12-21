"""PBIR 報表頁面的定義（build_pbip.py 用）：5 頁，內容照 docs/powerbi.md 第 5 節。

這是初版：版面、欄位、篩選都放好，格式（顏色、條件式格式、參考標籤、書籤）留給在 Power BI Desktop 裡調。
"""
import json


# ---------- 欄位 ----------
def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def mea(entity, prop):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def F(prop):  # 財務量值都放在 FactFinance
    return mea("FactFinance", prop)


def S(prop):
    return mea("FactSales", prop)


def Q(prop):
    return mea("FactSalesQuota", prop)


def ref(field):
    kind = "Measure" if "Measure" in field else "Column"
    e, p = field[kind]["Expression"]["SourceRef"]["Entity"], field[kind]["Property"]
    return f"{e}.{p}", p


def proj(field):
    q, n = ref(field)
    out = {"field": field, "queryRef": q, "nativeQueryRef": n}
    if "displayName" in field:
        out["displayName"] = field["displayName"]
        out["field"] = {k: v for k, v in field.items() if k != "displayName"}
    return out


def named(field, display):
    """視覺效果裡顯示的欄位名稱（例如 CalendarYear 顯示成「年度」）。"""
    return {**field, "displayName": display}


def lit(v):
    if isinstance(v, bool):
        return {"Literal": {"Value": "true" if v else "false"}}
    if isinstance(v, int):
        return {"Literal": {"Value": f"{v}L"}}
    return {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}


def prop(v):
    return {"expr": lit(v)}


# ---------- 篩選 ----------
def in_filter(name, entity, prop_, values):
    """欄位 IN (values) 的類別篩選，用在頁面、視覺效果和交叉分析篩選器的預設選取。"""
    return {"name": name, "field": col(entity, prop_), "type": "Categorical",
            "filter": filter_def(entity, prop_, values)}


def filter_def(entity, prop_, values):
    return {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": prop_}}],
                "Values": [[lit(v)] for v in values]}}}]}


# ---------- 視覺效果 ----------
_z = [0]


def visual(name, vtype, x, y, w, h, roles, title=None, filters=None, objects=None, sort=None):
    _z[0] += 1
    v = {"visualType": vtype, "query": {"queryState": {r: {"projections": [proj(f) for f in fs]}
                                                        for r, fs in roles.items()}},
         "drillFilterOtherVisuals": True}
    if sort:
        field, direction = sort
        v["query"]["sortDefinition"] = {"sort": [{"field": field, "direction": direction}], "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    if title:
        v["visualContainerObjects"] = {"title": [{"properties": {"show": prop(True), "text": prop(title)}}]}
    out = {"name": name, "position": {"x": x, "y": y, "z": _z[0] * 1000, "width": w, "height": h,
                                      "tabOrder": _z[0] * 1000}, "visual": v}
    if filters:
        out["filterConfig"] = {"filters": filters}
    return out


def slicer(name, x, y, w, h, entity, prop_, title, default=None, single=False, only=None):
    objects = {"data": [{"properties": {"mode": prop("Dropdown")}}]}
    if single:
        objects["selection"] = [{"properties": {"strictSingleSelect": prop(True)}}]
    if default:
        objects["general"] = [{"properties": {"filter": {"filter": filter_def(entity, prop_, default)}}}]
    filters = [in_filter(f"{name}_only", entity, prop_, only)] if only else None
    # 標題用交叉分析篩選器自己的標頭（顯示欄位名稱），不另外加
    return visual(name, "slicer", x, y, w, h, {"Values": [named(col(entity, prop_), title)]}, None, filters, objects)


def card(name, x, y, w, h, field, title, filters=None):
    # 卡片下方的類別標籤就是欄位名稱，不另外加標題
    return visual(name, "card", x, y, w, h, {"Values": [named(field, title)]}, None, filters)


def row_filter(name, keys):
    """報表列只留這些科目鍵。"""
    return [in_filter(name, "報表列", "科目鍵", keys)]


def textbox(name, x, y, w, h, lines):
    _z[0] += 1
    return {"name": name, "position": {"x": x, "y": y, "z": _z[0] * 1000, "width": w, "height": h,
                                       "tabOrder": _z[0] * 1000},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [
                {"textRuns": [{"value": line, "textStyle": {"fontSize": "14pt"}}]} for line in lines]}}]}}}


OPEX_CHILDREN = [59, 63, 64, 70, 73, 74, 75, 78, 79, 87]
UP_TO_OPERATING_PROFIT = [48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69,
                          70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 87, 101]


# ---------- 頁面 ----------
def pnl():
    kpis = [("營業收入淨額", "營業收入淨額"), ("毛利率", "毛利率"), ("營業費用", "營業費用"),
            ("營業利益", "營業利益"), ("營業利益率", "營業利益率"), ("本期淨利", "本期淨利")]
    v = [slicer("pnl_fy", 20, 10, 200, 80, "財務期間", "會計年度", "會計年度", default=["FY2013"], single=True),
         slicer("pnl_region", 230, 10, 200, 80, "DimOrganization", "區域", "區域"),
         slicer("pnl_country", 440, 10, 200, 80, "DimOrganization", "國家", "國家")]
    v += [card(f"pnl_kpi{i}", 20 + i * 207, 100, 200, 100, F(m), t) for i, (m, t) in enumerate(kpis)]
    v.append(visual("pnl_trend", "lineChart", 20, 210, 620, 240,
                    {"Category": [col("財務期間", "期間")], "Y": [F("營業收入淨額"), F("營業收入淨額 去年")]},
                    "各期間營業收入淨額"))
    v.append(visual("pnl_opex", "clusteredBarChart", 650, 210, 610, 240,
                    {"Category": [col("報表列", "科目")], "Y": [F("損益金額")]}, "營業費用結構",
                    row_filter("pnl_opex_rows", OPEX_CHILDREN), sort=(F("損益金額"), "Descending")))
    v.append(visual("pnl_matrix", "pivotTable", 20, 460, 1240, 250,
                    {"Rows": [col("報表列", "科目")],
                     "Values": [F("損益金額"), F("損益金額 去年"), F("損益金額 差異"), F("損益金額 差異率"), F("占營收")]},
                    "損益表"))
    return {"name": "pnl", "displayName": "損益表", "visuals": v,
            "filters": [in_filter("pnl_actual", "DimScenario", "情境", ["實際"])]}


def budget():
    v = []
    for i, (key, t) in enumerate([(50, "營業收入淨額"), (58, "營業費用"), (48, "營業利益")]):
        v.append(visual(f"bud_kpi{i}", "multiRowCard", 20 + i * 420, 10, 410, 110,
                        {"Values": [F("實際（預算範圍）"), F("預算"), F("預算差異率")]}, t,
                        row_filter(f"bud_kpi{i}_row", [key])))
    v.append(visual("bud_cum", "lineChart", 20, 130, 620, 270,
                    {"Category": [col("財務期間", "期間")], "Y": [F("累計 實際（預算範圍）"), F("累計 預算")]},
                    "累計營業收入淨額", row_filter("bud_cum_row", [50])))
    v.append(visual("bud_org", "clusteredBarChart", 650, 130, 610, 270,
                    {"Category": [col("DimOrganization", "組織")], "Y": [F("預算差異")]}, "各組織營業利益差異",
                    row_filter("bud_org_row", [48]), sort=(F("預算差異"), "Ascending")))
    v.append(visual("bud_matrix", "pivotTable", 20, 410, 820, 300,
                    {"Rows": [col("報表列", "科目")],
                     "Values": [F("實際（預算範圍）"), F("預算"), F("預算差異"), F("預算差異率")]},
                    "預算差異表", row_filter("bud_matrix_rows", UP_TO_OPERATING_PROFIT)))
    v.append(visual("bud_dept", "clusteredBarChart", 850, 410, 410, 300,
                    {"Category": [col("DimDepartmentGroup", "部門")], "Y": [F("預算差異")]}, "各部門營業費用差異",
                    row_filter("bud_dept_row", [58]), sort=(F("預算差異"), "Descending")))
    return {"name": "budget", "displayName": "預算達成", "visuals": v,
            "filters": [in_filter("bud_fy", "財務期間", "會計年度", ["FY2011"])]}


def sales():
    v = [slicer("s_year", 20, 10, 200, 80, "DimDate", "CalendarYear", "年度", default=[2013], single=True,
                only=[2011, 2012, 2013]),
         slicer("s_channel", 230, 10, 200, 80, "FactSales", "通路", "通路"),
         slicer("s_region", 440, 10, 200, 80, "DimSalesTerritory", "區域", "區域"),
         slicer("s_cat", 650, 10, 200, 80, "DimProduct", "產品類別", "產品類別")]
    for i, (m, t) in enumerate([("銷售額", "銷售額"), ("銷售額 年增率", "銷售額年增率"),
                                ("銷售毛利率", "銷售毛利率"), ("銷售數量", "銷售數量")]):
        v.append(card(f"s_kpi{i}", 20 + i * 310, 100, 300, 100, S(m), t))
    v.append(visual("s_trend", "lineChart", 20, 210, 620, 240,
                    {"Category": [col("DimDate", "MonthNumberOfYear")], "Y": [S("銷售額"), S("銷售額 去年")]},
                    "每月銷售額"))
    for i, (e, p, t) in enumerate([("FactSales", "通路", "各通路"), ("DimSalesTerritory", "區域", "各區域"),
                                   ("DimProduct", "產品類別", "各產品類別")]):
        v.append(visual(f"s_bar{i}", "clusteredBarChart", 650 + i * 205, 210, 200, 240,
                        {"Category": [col(e, p)], "Y": [S("銷售額")]}, t, sort=(S("銷售額"), "Descending")))
    v.append(visual("s_top", "tableEx", 20, 460, 1240, 250,
                    {"Values": [col("DimProduct", "子類別"), S("銷售額"), S("銷售毛利率"), S("銷售額 年增率")]},
                    "子類別銷售額", sort=(S("銷售額"), "Descending")))
    return {"name": "sales", "displayName": "銷售分析", "visuals": v}


def quota():
    v = [slicer("q_year", 20, 10, 200, 80, "DimDate", "CalendarYear", "年度", default=[2013], single=True,
                only=[2010, 2011, 2012, 2013]),
         visual("q_combo", "lineClusteredColumnComboChart", 20, 100, 1240, 270,
                {"Category": [named(col("DimDate", "年季"), "季")],
                 "Y": [Q("配額")], "Y2": [Q("配額期間實際")]}, "每季配額與實際"),
         visual("q_reps", "tableEx", 20, 380, 1240, 330,
                {"Values": [col("DimEmployee", "業務員"), col("DimEmployee", "Title"), Q("配額"), Q("配額期間實際"),
                            Q("配額達成率")]}, "業務員達成率", sort=(Q("配額達成率"), "Descending"))]
    # 年度篩選器只篩業務員表，組合圖照樣顯示每一季
    return {"name": "quota", "displayName": "業務配額", "visuals": v, "interactions": [("q_year", "q_combo")]}


def model_page():
    lines = ["資料：AdventureWorksDW 官方範例（MIT 授權）",
             "財務：會計期間依財務日期先後編號（FY2011–FY2013、P01–P12），外幣以當天平均匯率換成美元，不依持股比例調整",
             "預算：只有 FY2011、美國五區和加拿大，只比到營業利益",
             "銷售：年度只看 2011–2013；經銷銷售只到 2013 年 11 月",
             "組織：法國、德國從 FY2012 才有資料，澳洲從 FY2013",
             "配額：只算有配額那幾季的經銷銷售額；沒有 2011 Q2，2013 年只到 Q3"]
    return {"name": "model", "displayName": "資料說明", "visuals": [textbox("m_text", 20, 20, 1240, 400, lines)]}


def pages():
    return [pnl(), budget(), sales(), quota(), model_page()]


if __name__ == "__main__":
    print(json.dumps(pages()[0]["visuals"][0], ensure_ascii=False, indent=1)[:1500])
