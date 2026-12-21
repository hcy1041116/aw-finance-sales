"""PBIR 報表頁面和主題的定義（build_pbip.py 用）：5 頁，內容照 docs/powerbi.md 第 5 節。

設計依據（2026-12-22 研究）：
- Microsoft 的 Power BI 報表設計指引（microsoft/skills-for-fabric 的 powerbi-report-cli design 參考）：
  8px 網格、頁面邊界 24、群組內間距 16；1–3 個交叉分析篩選器放在標題列右側；KPI 要有比較基準
  （較去年 +x%）；隱藏視覺效果標頭；卡片用 cardVisual；表格用 grow-to-fit。
- 原本的 Claude 儀表板（docs/screenshots/）：白色圓角卡片放在淺灰頁面上、本年藍色、對照灰色、
  損益表依層級縮排、差異依對淨利的影響上紅綠色。
- 顏色：本年 #257DE0；去年、預算這類對照用灰 #8A93A0（對白底 3:1 以上）；綠 #107C10、紅 #D13438 只表示有利、不利。
"""
import json

INK, INK2, LINE, PAGE_BG = "#252423", "#605E5C", "#E6E8EB", "#F4F5F7"
BLUE, GRAY = "#257DE0", "#8A93A0"
FONT, FONT_SB = "Segoe UI", "Segoe UI Semibold"
W, M, G = 1280, 24, 16           # 頁寬、邊界、間距
CONTENT = W - 2 * M              # 1232

THEME = {
    "name": "AWFinance",
    "dataColors": [BLUE, GRAY, "#F47230", "#00B894", "#F2A600", "#6A4CE2", "#EE7FAC", "#008A17"],
    "foreground": INK, "foregroundNeutralSecondary": INK2, "background": "#FFFFFF",
    "backgroundLight": "#F3F4F6", "tableAccent": BLUE,
    "good": "#107C10", "bad": "#D13438", "neutral": INK2,
    "textClasses": {
        "callout": {"fontSize": 24, "fontFace": FONT_SB, "color": INK},
        "title": {"fontSize": 12, "fontFace": FONT_SB, "color": INK},
        "header": {"fontSize": 11, "fontFace": FONT_SB, "color": INK},
        "label": {"fontSize": 10, "fontFace": FONT, "color": INK},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": LINE}}, "radius": 8}],
            "dropShadow": [{"show": False}],
            "visualHeader": [{"show": False}],
            "padding": [{"top": 12, "bottom": 12, "left": 16, "right": 16}],
            "title": [{"show": True, "fontSize": 12, "fontFamily": FONT_SB, "fontColor": {"solid": {"color": INK}},
                       "alignment": "left"}],
            "categoryAxis": [{"gridlineShow": False, "labelColor": {"solid": {"color": INK2}}, "fontSize": 9,
                              "showAxisTitle": False}],
            "valueAxis": [{"gridlineStyle": "solid", "gridlineColor": {"solid": {"color": "#F0F1F3"}},
                           "labelColor": {"solid": {"color": INK2}}, "fontSize": 9, "showAxisTitle": False}],
            "legend": [{"show": True, "position": "TopLeft", "fontSize": 9, "labelColor": {"solid": {"color": INK2}}}],
        }},
        "page": {"*": {
            "background": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}],
            "outspace": [{"color": {"solid": {"color": PAGE_BG}}, "transparency": 0}],
        }},
        "textbox": {"*": {"background": [{"show": False}], "border": [{"show": False}],
                          "padding": [{"top": 0, "bottom": 0, "left": 0, "right": 0}], "title": [{"show": False}]}},
        "pageNavigator": {"*": {"background": [{"show": False}], "border": [{"show": False}],
                                "padding": [{"top": 0, "bottom": 0, "left": 0, "right": 0}]}},
        "slicer": {"*": {
            "header": [{"fontFamily": FONT_SB, "textSize": 9, "fontColor": {"solid": {"color": INK2}}, "outlineStyle": 0}],
            "items": [{"fontFamily": FONT, "textSize": 10, "fontColor": {"solid": {"color": INK}}}],
            "title": [{"show": False}], "padding": [{"top": 4, "bottom": 4, "left": 8, "right": 8}],
        }},
        "lineChart": {"*": {
            "lineStyles": [{"strokeWidth": 2, "showMarker": False}],
            "categoryAxis": [{"axisType": "Categorical"}],
            "labels": [{"show": False}],
            "valueAxis": [{"show": True}],
        }},
        "clusteredBarChart": {"*": {
            "labels": [{"show": True, "fontSize": 9, "color": {"solid": {"color": INK}}, "labelDisplayUnits": 1000000,
                        "labelPrecision": 2}],
            "valueAxis": [{"show": False, "gridlineShow": False}],
            "categoryAxis": [{"show": True, "fontSize": 10, "labelColor": {"solid": {"color": INK}}}],
            "legend": [{"show": False}],
        }},
        "clusteredColumnChart": {"*": {
            "labels": [{"show": False}],
            "valueAxis": [{"show": True}],
        }},
        "tableEx": {"*": {
            "columnHeaders": [{"autoSizeColumnWidth": True, "columnAdjustment": "growToFit",
                               "backColor": {"solid": {"color": "#FFFFFF"}}, "fontColor": {"solid": {"color": INK2}},
                               "fontSize": 9, "bold": True}],
            "values": [{"fontSize": 10, "backColorPrimary": {"solid": {"color": "#FFFFFF"}},
                        "backColorSecondary": {"solid": {"color": "#FFFFFF"}},
                        "fontColorPrimary": {"solid": {"color": INK}}, "fontColorSecondary": {"solid": {"color": INK}}}],
            "grid": [{"gridHorizontal": True, "gridHorizontalColor": {"solid": {"color": "#EEF0F2"}},
                      "gridVertical": False, "rowPadding": 3}],
        }},
    },
}


# ---------- 欄位與常值 ----------
def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def mea(entity, prop):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def F(p):
    return mea("FactFinance", p)


def S(p):
    return mea("FactSales", p)


def Q(p):
    return mea("FactSalesQuota", p)


def ref(field):
    kind = "Measure" if "Measure" in field else "Column"
    e, p = field[kind]["Expression"]["SourceRef"]["Entity"], field[kind]["Property"]
    return f"{e}.{p}", p


def named(field, display):
    """視覺效果裡顯示的欄位名稱。"""
    return {**field, "displayName": display}


def proj(field):
    f = {k: v for k, v in field.items() if k != "displayName"}
    q, n = ref(f)
    out = {"field": f, "queryRef": q, "nativeQueryRef": n}
    if "displayName" in field:
        out["displayName"] = field["displayName"]
    return out


def lit(v):
    if isinstance(v, bool):
        return {"Literal": {"Value": "true" if v else "false"}}
    if isinstance(v, int):
        return {"Literal": {"Value": f"{v}L"}}
    if isinstance(v, float):
        return {"Literal": {"Value": f"{v:g}D"}}
    return {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}


def P(v):
    return {"expr": lit(v)}


def D(n):
    return {"expr": {"Literal": {"Value": f"{n}D"}}}


def color(c):
    """固定顏色，或量值回傳的顏色（依欄位值設定格式）。"""
    return {"solid": {"color": {"expr": c if isinstance(c, dict) else lit(c)}}}


# ---------- 篩選 ----------
def filter_def(entity, prop_, values):
    return {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": prop_}}],
                "Values": [[lit(v)] for v in values]}}}]}


def in_filter(name, entity, prop_, values):
    return {"name": name, "field": col(entity, prop_), "type": "Categorical",
            "filter": filter_def(entity, prop_, values)}


def row_filter(name, keys):
    return [in_filter(name, "報表列", "科目鍵", keys)]


# ---------- 視覺效果 ----------
_z = [0]


def container(name, x, y, w, h, visual, filters=None):
    _z[0] += 1
    out = {"name": name, "position": {"x": x, "y": y, "z": _z[0] * 1000, "width": w, "height": h,
                                      "tabOrder": _z[0] * 1000}, "visual": visual}
    if filters:
        out["filterConfig"] = {"filters": filters}
    return out


def visual(name, vtype, x, y, w, h, roles, title=None, filters=None, objects=None, sort=None, vco=None):
    v = {"visualType": vtype,
         "query": {"queryState": {r: {"projections": [proj(f) for f in fs]} for r, fs in roles.items()}},
         "drillFilterOtherVisuals": True}
    if sort:
        field, direction = sort
        v["query"]["sortDefinition"] = {"sort": [{"field": {k: x for k, x in field.items() if k != "displayName"},
                                                  "direction": direction}], "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    vco = dict(vco or {})
    if title:
        vco["title"] = [{"properties": {"show": P(True), "text": P(title)}}]
    if vco:
        v["visualContainerObjects"] = vco
    return container(name, x, y, w, h, v, filters)


def text_runs(lines):
    """lines：[(文字, 字級 px, 粗體, 顏色)]"""
    return [{"textRuns": [{"value": t, "textStyle": {"fontFamily": FONT_SB if b else FONT, "fontSize": f"{s}px",
                                                       "color": c}}], "horizontalTextAlignment": "left"}
            for t, s, b, c in lines]


def textbox(name, x, y, w, h, lines, boxed=False):
    v = {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": text_runs(lines)}}]}}
    if boxed:  # 放在白色圓角卡片裡
        v["visualContainerObjects"] = {
            "background": [{"properties": {"show": P(True), "color": color("#FFFFFF"), "transparency": D(0)}}],
            "border": [{"properties": {"show": P(True), "color": color(LINE), "radius": D(8)}}],
            "padding": [{"properties": {"top": D(16), "bottom": D(16), "left": D(20), "right": D(20)}}]}
    return container(name, x, y, w, h, v)


def slicer(name, x, y, w, entity, prop_, label, default=None, single=False, only=None):
    objects = {"data": [{"properties": {"mode": P("Dropdown")}}]}
    if single:
        objects["selection"] = [{"properties": {"strictSingleSelect": P(True)}}]
    if default:
        objects["general"] = [{"properties": {"filter": {"filter": filter_def(entity, prop_, default)}}}]
    filters = [in_filter(f"{name}_only", entity, prop_, only)] if only else None
    return visual(name, "slicer", x, y, w, 64, {"Values": [named(col(entity, prop_), label)]}, None, filters, objects)


def kpi(name, x, y, w, h, value, title, note=None, note_color=None, filters=None, millions=True):
    """KPI 卡片：指標名稱、比較（較去年 +26.6%，字色依有利、不利）、大數字（金額顯示成 $39.96M）。"""
    units = {"displayUnits": D(1000000), "labelPrecision": {"expr": {"Literal": {"Value": "2L"}}}} if millions else {}
    objects = {
        "value": [{"properties": {"fontSize": D(24), "fontColor": color(INK), **units}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": P(False)}, "selector": {"id": "default"}}],
        "layout": [{"properties": {"paddingUniform": D(0)}, "selector": {"id": "default"}}],
        "padding": [{"properties": {"paddingUniform": D(0)}, "selector": {"id": "default"}}],
    }
    if note:
        objects["label"] = [{"properties": {"show": P(True), "text": {"expr": note}, "fontSize": D(11),
                                            "fontColor": color(note_color or INK2)},
                             "selector": {"id": "default"}}]
    else:
        objects["label"] = [{"properties": {"show": P(False)}, "selector": {"id": "default"}}]
    vco = {"title": [{"properties": {"show": P(True), "text": P(title), "fontSize": D(11),
                                     "fontFamily": P(FONT), "fontColor": color(INK2)}}],
           "padding": [{"properties": {"top": D(12), "bottom": D(12), "left": D(16), "right": D(16)}}]}
    return visual(name, "cardVisual", x, y, w, h, {"Data": [value]}, None, filters, objects, vco=vco)


def variance_colors(c):
    """長條圖每一根依量值回傳的顏色上色（有利綠、不利紅）。"""
    return {"dataPoint": [{"properties": {"fill": color(c)},
                           "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]}


def table(name, x, y, w, h, columns, title, sort=None, filters=None, cell_colors=(), font_colors=()):
    """表格。cell_colors／font_colors：[(欄位, 顏色量值)]，依欄位值設定底色／字色。"""
    values = []
    for f, c in cell_colors:
        values.append({"properties": {"backColor": color(c)},
                       "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": ref(f)[0]}})
    for f, c in font_colors:
        values.append({"properties": {"fontColor": color(c)},
                       "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": ref(f)[0]}})
    objects = {"total": [{"properties": {"totals": P(False)}}],
               "columnHeaders": [{"properties": {"autoSizeColumnWidth": P(True), "columnAdjustment": P("growToFit"),
                                                 "fontSize": D(10)}}],
               "values": []}
    objects["values"] = [{"properties": {"fontSize": D(11)}}]
    if values:
        objects["values"] += values
    return visual(name, "tableEx", x, y, w, h, {"Values": columns}, title, filters, objects, sort)


# ---------- 頁首 ----------
PAGES = [("pnl", "損益表"), ("budget", "預算達成"), ("sales", "銷售分析"), ("quota", "業務配額"), ("model", "資料說明")]


def header(page, title, subtitle):
    def states(prop, default, selected):
        return [{"properties": {"show": P(True)}},
                {"properties": {prop: color(default)}, "selector": {"id": "default"}},
                {"properties": {prop: color(selected)}, "selector": {"id": "selected"}}]
    nav = container(f"{page}_nav", 600, 12, W - 600 - M, 36, {
        "visualType": "pageNavigator",
        "objects": {"fill": states("fillColor", "#FFFFFF", BLUE),
                    "outline": states("lineColor", LINE, BLUE),
                    "text": states("fontColor", INK2, "#FFFFFF")}})
    return [textbox(f"{page}_brand", M, 16, 560, 28, [("AdventureWorks 財務與銷售儀表板", 13, True, INK2)]),
            nav,
            textbox(f"{page}_title", M, 60, 600, 64, [(title, 24, True, INK), (subtitle, 12, False, INK2)])]


def slicer_x(i, n, w=184):
    """標題列右側由右往左排的交叉分析篩選器。"""
    return W - M - (n - i) * w - (n - i - 1) * G


ROW_KPI, KPI_H = 140, 120
ROW_CHART = ROW_KPI + KPI_H + G   # 260
OPEX_CHILDREN = [59, 63, 64, 70, 73, 74, 75, 78, 79, 87]
UP_TO_OPERATING_PROFIT = [48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69,
                          70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 87, 101]


def cols(n, i, span=1):
    """把內容寬度切成 n 等分，回傳第 i 格的 (x, 寬)。"""
    w = (CONTENT - (n - 1) * G) / n
    return round(M + i * (w + G)), round(w * span + G * (span - 1))


# ---------- 頁面 ----------
def pnl():
    v = header("pnl", "損益表", "所選會計年度和前一年比較　金額單位：美元")
    v += [slicer("pnl_fy", slicer_x(0, 3), 60, 184, "財務期間", "會計年度", "會計年度", default=["FY2013"], single=True),
          slicer("pnl_region", slicer_x(1, 3), 60, 184, "DimOrganization", "區域", "區域"),
          slicer("pnl_country", slicer_x(2, 3), 60, 184, "DimOrganization", "國家", "國家")]
    kpis = [("營業收入淨額", "營業收入淨額"), ("毛利率", "毛利率"), ("營業費用", "營業費用"),
            ("營業利益", "營業利益"), ("營業利益率", "營業利益率"), ("本期淨利", "本期淨利")]
    for i, (m, t) in enumerate(kpis):
        x, w = cols(6, i)
        v.append(kpi(f"pnl_kpi{i}", x, ROW_KPI, w, KPI_H, F(m), t, F(f"{m} 較去年"), F(f"{m} 較去年 顏色"),
                     millions=not m.endswith("率")))
    x0, w0 = cols(2, 0)
    x1, w1 = cols(2, 1)
    v.append(visual("pnl_trend", "lineChart", x0, ROW_CHART, w0, 300,
                    {"Category": [named(col("財務期間", "期間"), "期間")],
                     "Y": [named(F("營業收入淨額"), "本年"), named(F("營業收入淨額 去年"), "去年")]},
                    "各期間營業收入淨額"))
    v.append(visual("pnl_opex", "clusteredBarChart", x1, ROW_CHART, w1, 300,
                    {"Category": [named(col("報表列", "科目"), "科目")], "Y": [named(F("損益金額"), "金額")]},
                    "營業費用結構", row_filter("pnl_opex_rows", OPEX_CHILDREN), sort=(F("損益金額"), "Descending")))
    y = ROW_CHART + 300 + G
    v.append(table("pnl_table", M, y, CONTENT, 1120,
                   [named(col("報表列", "科目顯示"), "科目"), named(F("損益金額"), "本年"),
                    named(F("損益金額 去年"), "去年"), named(F("損益金額 差異"), "差異"),
                    named(F("損益金額 差異率"), "差異率"), named(F("占營收"), "占營收")],
                   "損益表", sort=(col("報表列", "科目顯示"), "Ascending"),
                   cell_colors=[(f, F("報表列 底色")) for f in [col("報表列", "科目顯示"), F("損益金額"),
                                                              F("損益金額 去年"), F("損益金額 差異"),
                                                              F("損益金額 差異率"), F("占營收")]],
                   font_colors=[(F("損益金額 差異"), F("損益差異 顏色")), (F("損益金額 差異率"), F("損益差異 顏色"))]))
    y += 1120 + G
    v.append(textbox("pnl_note", M, y, CONTENT, 24,
                     [("差異的顏色依對淨利的影響：綠色有利（收入增加、費用減少），紅色不利。FY2011 沒有前一年。", 11, False, INK2)]))
    return {"name": "pnl", "displayName": "損益表", "visuals": v, "height": y + 24 + M,
            "displayOption": "FitToWidth", "filters": [in_filter("pnl_actual", "DimScenario", "情境", ["實際"])]}


def budget():
    v = header("budget", "預算達成", "FY2011　美國五區與加拿大（只有這 6 個組織編了預算，比到營業利益）")
    for i, (key, t) in enumerate([(50, "營業收入淨額 實際"), (58, "營業費用 實際"), (48, "營業利益 實際")]):
        x, w = cols(3, i)
        v.append(kpi(f"bud_kpi{i}", x, ROW_KPI, w, KPI_H, F("實際（預算範圍）"), t, F("預算達成"),
                     F("預算達成 顏色"), row_filter(f"bud_kpi{i}_row", [key])))
    x0, w0 = cols(2, 0)
    x1, w1 = cols(2, 1)
    v.append(visual("bud_cum", "lineChart", x0, ROW_CHART, w0, 300,
                    {"Category": [named(col("財務期間", "期間"), "期間")],
                     "Y": [named(F("累計 實際（預算範圍）"), "實際累計"), named(F("累計 預算"), "預算累計")]},
                    "累計營業收入淨額：實際 vs 預算", row_filter("bud_cum_row", [50])))
    v.append(visual("bud_org", "clusteredBarChart", x1, ROW_CHART, w1, 300,
                    {"Category": [named(col("DimOrganization", "組織"), "組織")], "Y": [named(F("預算差異"), "差異")]},
                    "各組織營業利益差異（實際 − 預算）", row_filter("bud_org_row", [48]),
                    objects=variance_colors(F("預算差異 顏色")), sort=(F("預算差異"), "Ascending")))
    y = ROW_CHART + 300 + G
    xt, wt = cols(3, 0, span=2)
    xd, wd = cols(3, 2)
    v.append(table("bud_table", xt, y, wt, 960,
                   [named(col("報表列", "科目顯示"), "科目"), named(F("實際（預算範圍）"), "實際"),
                    named(F("預算"), "預算"), named(F("預算差異"), "差異"), named(F("預算差異率"), "差異率")],
                   "預算差異表", sort=(col("報表列", "科目顯示"), "Ascending"),
                   filters=row_filter("bud_table_rows", UP_TO_OPERATING_PROFIT),
                   cell_colors=[(f, F("報表列 底色")) for f in [col("報表列", "科目顯示"), F("實際（預算範圍）"),
                                                              F("預算"), F("預算差異"), F("預算差異率")]],
                   font_colors=[(F("預算差異"), F("預算差異 顏色")), (F("預算差異率"), F("預算差異 顏色"))]))
    v.append(visual("bud_dept", "clusteredBarChart", xd, y, wd, 360,
                    {"Category": [named(col("DimDepartmentGroup", "部門"), "部門")], "Y": [named(F("預算差異"), "差異")]},
                    "各部門營業費用差異（實際 − 預算）", row_filter("bud_dept_row", [58]),
                    objects=variance_colors(F("預算差異 顏色")), sort=(F("預算差異"), "Descending")))
    v.append(textbox("bud_note", xd, y + 360 + G, wd, 120, [
        ("怎麼讀", 12, True, INK),
        ("差異是實際減預算。收入高於預算、費用低於預算是有利（綠色），反之不利（紅色）。", 11, False, INK2),
        ("FY2011 只有美國五區和加拿大有實際數，所以實際和預算的範圍一致。", 11, False, INK2)], boxed=True))
    y += 960 + G
    return {"name": "budget", "displayName": "預算達成", "visuals": v, "height": y + M,
            "displayOption": "FitToWidth", "filters": [in_filter("bud_fy", "財務期間", "會計年度", ["FY2011"])]}


def sales():
    v = header("sales", "銷售分析", "所選年度和前一年比較　經銷銷售只到 2013 年 11 月")
    v += [slicer("s_year", slicer_x(0, 3), 60, 184, "DimDate", "CalendarYear", "年度", default=[2013], single=True,
                 only=[2011, 2012, 2013]),
          slicer("s_channel", slicer_x(1, 3), 60, 184, "FactSales", "通路", "通路"),
          slicer("s_region", slicer_x(2, 3), 60, 184, "DimSalesTerritory", "區域", "區域")]
    for i, (m, t) in enumerate([("銷售額", "銷售額"), ("銷售毛利率", "銷售毛利率"), ("銷售數量", "銷售數量")]):
        x, w = cols(3, i)
        v.append(kpi(f"s_kpi{i}", x, ROW_KPI, w, KPI_H, S(m), t, S(f"{m} 較去年"), S(f"{m} 較去年 顏色"),
                     millions=m == "銷售額"))
    x0, w0 = cols(2, 0)
    v.append(visual("s_trend", "lineChart", x0, ROW_CHART, w0, 280,
                    {"Category": [named(col("DimDate", "MonthNumberOfYear"), "月")],
                     "Y": [named(S("銷售額"), "本年"), named(S("銷售額 去年"), "去年")]}, "每月銷售額"))
    for i, (e, p, t) in enumerate([("DimProduct", "產品類別", "各產品類別"), ("DimSalesTerritory", "區域", "各區域")]):
        x, w = cols(4, 2 + i)
        v.append(visual(f"s_bar{i}", "clusteredBarChart", x, ROW_CHART, w, 280,
                        {"Category": [named(col(e, p), p)], "Y": [named(S("銷售額"), "銷售額")]}, t,
                        sort=(S("銷售額"), "Descending")))
    y = ROW_CHART + 280 + G
    xc, wc = cols(4, 0)
    xt, wt = cols(4, 1, span=3)
    v.append(visual("s_channel_bar", "clusteredBarChart", xc, y, wc, 320,
                    {"Category": [named(col("FactSales", "通路"), "通路")], "Y": [named(S("銷售額"), "銷售額")]},
                    "各通路", sort=(S("銷售額"), "Descending")))
    v.append(table("s_top", xt, y, wt, 320,
                   [named(col("DimProduct", "子類別"), "子類別"), named(S("銷售額"), "銷售額"),
                    named(S("銷售毛利率"), "銷售毛利率"), named(S("銷售額 年增率"), "年增率")],
                   "子類別銷售額（依銷售額排序）", sort=(S("銷售額"), "Descending")))
    return {"name": "sales", "displayName": "銷售分析", "visuals": v, "height": y + 320 + M,
            "displayOption": "FitToWidth"}


def quota():
    v = header("quota", "業務配額", "配額達成率 = 有配額那幾季的經銷銷售額 ÷ 配額　2013 年的配額只到 Q3")
    v.append(slicer("q_year", slicer_x(0, 1), 60, 184, "DimDate", "CalendarYear", "年度", default=[2013], single=True,
                    only=[2010, 2011, 2012, 2013]))
    x, w = cols(3, 0)
    v.append(kpi("q_kpi0", x, ROW_KPI, w, KPI_H, Q("配額達成率"), "整體配額達成率", Q("配額達成率 文字"),
                 Q("配額達成率 顏色"), millions=False))
    x, w = cols(3, 1)
    v.append(kpi("q_kpi1", x, ROW_KPI, w, KPI_H, Q("達成人數"), "達成配額的業務員", Q("達成人數 文字"), millions=False))
    x, w = cols(3, 2)
    v.append(textbox("q_note", x, ROW_KPI, w, KPI_H, [
        ("口徑", 12, True, INK),
        ("只算有配額的季。直接用全年經銷銷售額，2013 年會多算 Q4，17 位業務員全部「達成」。", 11, False, INK2)],
        boxed=True))
    v.append(visual("q_combo", "clusteredColumnChart", M, ROW_CHART, CONTENT, 260,
                    {"Category": [named(col("DimDate", "年季"), "季")],
                     "Y": [named(Q("配額期間實際"), "實際"), named(Q("配額"), "配額")]},
                    "每季配額與實際（所有年度）"))
    y = ROW_CHART + 260 + G
    v.append(table("q_reps", M, y, CONTENT, 420,
                   [named(col("DimEmployee", "業務員"), "業務員"), named(col("DimEmployee", "Title"), "職稱"),
                    named(Q("配額"), "配額"), named(Q("配額期間實際"), "實際"), named(Q("配額達成率"), "達成率")],
                   "業務員達成率（所選年度）", sort=(Q("配額達成率"), "Descending"),
                   font_colors=[(Q("配額達成率"), Q("配額達成率 顏色"))]))
    return {"name": "quota", "displayName": "業務配額", "visuals": v, "height": y + 420 + M,
            "displayOption": "FitToWidth",
            "interactions": [("q_year", "q_combo")]}


def model_page():
    v = header("model", "資料說明", "資料來源、口徑和已知限制")
    x0, w0 = cols(2, 0)
    x1, w1 = cols(2, 1)
    v.append(textbox("m_data", x0, ROW_KPI, w0, 180, [
        ("資料", 14, True, INK),
        ("微軟官方範例資料倉儲 AdventureWorksDW（MIT 授權）", 12, False, INK),
        ("財務事實表 39,409 筆，其中損益科目 29,846 筆", 12, False, INK2),
        ("網路銷售 60,398 筆、經銷銷售 60,855 筆、業務配額 163 筆", 12, False, INK2),
        ("業務員姓名是範例資料庫裡的虛構人物", 12, False, INK2)], boxed=True))
    v.append(textbox("m_rule", x1, ROW_KPI, w1, 180, [
        ("口徑", 14, True, INK),
        ("會計期間：依財務日期先後編成 FY2011–FY2013、P01–P12，年底的結帳調整併入 P12", 12, False, INK2),
        ("匯率：外幣以當天的平均匯率換成美元；不依持股比例調整", 12, False, INK2),
        ("損益：只取本期淨利底下的 48 個科目，正負號依對淨利的方向", 12, False, INK2),
        ("配額達成率：只算有配額那幾季的經銷銷售額", 12, False, INK2)], boxed=True))
    v.append(textbox("m_limit", M, ROW_KPI + 180 + G, CONTENT, 150, [
        ("已知限制", 14, True, INK),
        ("組織陸續加入：法國、德國從 FY2012 才有資料，澳洲從 FY2013。FY2013 營收成長 26.6%，扣掉澳洲是 20.9%。", 12, False, INK2),
        ("經銷銷售只到 2013 年 11 月：2013 年經銷成長 19.1% 是 11 個月比 12 個月，兩年都比 1–11 月是 31.5%。", 12, False, INK2),
        ("預算只有 FY2011、6 個組織、到營業利益；配額沒有 2011 Q2，2013 年只到 Q3。", 12, False, INK2)],
        boxed=True))
    return {"name": "model", "displayName": "資料說明", "visuals": v}


def pages():
    return [pnl(), budget(), sales(), quota(), model_page()]


if __name__ == "__main__":
    print(json.dumps(pages()[0]["visuals"][6], ensure_ascii=False, indent=1)[:2500])
