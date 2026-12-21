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
# 差異的顏色照微軟官方 Corporate Spend 範例：藍＝有利（例如花費低於計畫）、橘＝不利，中間近白。
# 藍橘色盲也分得清楚；數字本身一律黑色，顏色只畫在長條上
FAV, UNFAV, MID = "#118DFF", "#E66C37", "#FAFAFA"
FAV_LIGHT, UNFAV_LIGHT = "#A0D1FF", "#F5C4AF"   # 表格儲存格裡的淺色長條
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
        # 卡片參考標籤的灰底要在主題關掉（寫在個別視覺效果上沒有生效；寫法照官方 Fluent 2 主題）
        "cardVisual": {"*": {"referenceLabel": [{"$id": "default", "backgroundShow": False}]}},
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
    alt = title or (vco.get("title", [{}])[0].get("properties", {}).get("text", {}).get("expr", {})
                    .get("Literal", {}).get("Value", "").strip("'"))
    if alt:
        vco["general"] = [{"properties": {"altText": P(alt)}}]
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


def kpi(name, x, y, w, h, value, title, refs=(), filters=None, millions=True):
    """KPI 卡片：指標名稱、大數字（金額顯示成 $39.96M），下面是參考標籤（例如「去年 $31,562,689」）。
    不上紅綠色：照微軟官方 Corporate Spend 範例，卡片只放數字和比較基準。"""
    import uuid
    units = {"displayUnits": D(1000000), "labelPrecision": {"expr": {"Literal": {"Value": "2L"}}}} if millions else {}
    qref = ref(value)[0]
    objects = {
        "value": [{"properties": {"fontSize": D(24), "fontColor": color(INK), **units}, "selector": {"id": "default"}}],
        "label": [{"properties": {"show": P(False)}, "selector": {"id": "default"}}],
        "outline": [{"properties": {"show": P(False)}, "selector": {"id": "default"}}],
        "layout": [{"properties": {"paddingUniform": D(0)}, "selector": {"id": "default"}}],
        "padding": [{"properties": {"paddingUniform": D(0)}, "selector": {"id": "default"}}],
    }
    if refs:
        ids = [f"field-{uuid.uuid5(uuid.NAMESPACE_URL, name + str(i))}" for i in range(len(refs))]
        objects["referenceLabel"] = [
            {"properties": {"value": {"expr": m}, "backgroundShow": P(False)},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 0}}], "metadata": qref, "id": i, "order": n}}
            for n, ((_, m), i) in enumerate(zip(refs, ids))]
        # 屬性名稱照官方範例的主題：title*／value* 前綴（titleFontSize、valueFontColor…）
        objects["referenceLabelTitle"] = [
            {"properties": {"titleContentType": P("custom"), "titleText": P(label), "titleFontColor": color(INK2),
                            "titleFontSize": D(10)},
             "selector": {"metadata": qref, "id": i}} for (label, _), i in zip(refs, ids)]
        objects["referenceLabelValue"] = [
            {"properties": {"valueDisplayUnits": D(1), "valueFontColor": color(INK), "valueFontSize": D(10)},
             "selector": {"metadata": qref, "id": i}} for i in ids]
        objects["divider"] = [{"properties": {"show": P(False)}, "selector": {"id": "default"}}]
        # 屬性名稱和可用值查自 Power BI 的主題 schema（reportThemeSchema 2.160 的 visual-cardVisual）：
        # 自訂標題要 titleContentType=custom；sentence＝標題和數值排同一行；關掉參考標籤的灰底
        objects["referenceLabel"].append({"properties": {"backgroundShow": P(False)}})
        objects["referenceLabelLayout"] = [{"properties": {"style": P("sentence"), "arrangement": P("rows")}}]
    vco = {"title": [{"properties": {"show": P(True), "text": P(title), "fontSize": D(11),
                                     "fontFamily": P(FONT), "fontColor": color(INK2)}}],
           "padding": [{"properties": {"top": D(12), "bottom": D(12), "left": D(16), "right": D(16)}}]}
    return visual(name, "cardVisual", x, y, w, h, {"Data": [value]}, None, filters, objects, vco=vco)


def variance_colors(measure):
    """差異長條依「對淨利的影響」上色：負（不利）橘、零近白、正（有利）藍。照 Corporate Spend 範例的雙色漸層。"""
    return {"dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": {"FillRule": {
        "Input": measure,
        "FillRule": {"linearGradient3": {"min": {"color": {"Literal": {"Value": f"'{UNFAV}'"}}},
                                         "mid": {"color": {"Literal": {"Value": f"'{MID}'"}}, "value": {"Literal": {"Value": "0D"}}},
                                         "max": {"color": {"Literal": {"Value": f"'{FAV}'"}}},
                                         "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
                           "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]}


def table(name, x, y, w, h, columns, title, sort=None, filters=None, cell_colors=(), font_colors=(), bars=()):
    """表格。cell_colors／font_colors：[(欄位, 顏色量值)]，依欄位值設定底色／字色。
    bars：要畫儲存格長條的欄位，正數淺藍（有利）、負數淺橘（不利），長條欄不顯示數字。"""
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
    if bars:
        objects["columnFormatting"] = [{"properties": {"dataBars": {
            "positiveColor": color(FAV_LIGHT), "negativeColor": color(UNFAV_LIGHT), "axisColor": color("#E6E6E6"),
            "reverseDirection": P(False), "hideText": P(True)}}, "selector": {"metadata": ref(f)[0]}} for f in bars]
    return visual(name, "tableEx", x, y, w, h, {"Values": columns}, title, filters, objects, sort)


# ---------- 頁首 ----------
PAGES = [("pnl", "損益表"), ("budget", "預算達成"), ("sales", "銷售分析"), ("quota", "業務配額"), ("model", "資料說明")]


def headline(name, x, y, w, h, measure):
    """一句話的結論，綁量值，跟著篩選器變。形狀的文字可以綁量值；顯示開關要放在沒有 selector 的那一筆。"""
    return container(name, x, y, w, h, {
        "visualType": "shape",
        "objects": {
            "shape": [{"properties": {"tileShape": P("rectangle")}}],
            "fill": [{"properties": {"show": P(True), "fillColor": color(PAGE_BG), "transparency": D(100)},
                      "selector": {"id": "default"}}],
            "outline": [{"properties": {"show": P(False)}},
                        {"properties": {"show": P(False), "transparency": D(100)}, "selector": {"id": "default"}}],
            "text": [{"properties": {"show": P(True)}},
                     {"properties": {"text": {"expr": measure}, "fontSize": D(12), "fontColor": color(INK),
                                     "horizontalAlignment": P("left"), "verticalAlignment": P("middle"),
                                     "leftMargin": {"expr": {"Literal": {"Value": "0L"}}}},
                      "selector": {"id": "default"}}]},
        "visualContainerObjects": {
            "background": [{"properties": {"show": P(False)}}],
            "border": [{"properties": {"show": P(False)}}],
            "padding": [{"properties": {"top": D(0), "bottom": D(0), "left": D(0), "right": D(0)}}],
            "general": [{"properties": {"altText": P("本頁重點")}}]}})


def header(page, title, subtitle, point=None):
    def states(prop, default, selected):
        return [{"properties": {"show": P(True)}},
                {"properties": {prop: color(default)}, "selector": {"id": "default"}},
                {"properties": {prop: color(selected)}, "selector": {"id": "selected"}}]
    nav = container(f"{page}_nav", 600, 16, W - 600 - M, 32, {
        "visualType": "pageNavigator",
        "objects": {"fill": states("fillColor", "#FFFFFF", BLUE),
                    "outline": states("lineColor", LINE, BLUE),
                    "text": states("fontColor", INK2, "#FFFFFF")}})
    return [textbox(f"{page}_brand", M, 16, 560, 24, [("AdventureWorks 財務與銷售儀表板", 13, True, INK2)]),
            nav,
            textbox(f"{page}_title", M, 56, 600, 40, [(title, 24, True, INK)]),
            headline(f"{page}_point", M, 96, 624, 32, point) if point else
            textbox(f"{page}_sub", M, 96, 600, 24, [(subtitle, 12, False, INK2)])]


def slicer_x(i, n, w=184):
    """標題列右側由右往左排的交叉分析篩選器。"""
    return W - M - (n - i) * w - (n - i - 1) * G


# 每一頁都是 1280×720（16:9），一個畫面看完；長的表格在表格裡捲動（Microsoft 指引：每頁一個畫面、各頁尺寸一致）
ROW_KPI, KPI_H = 136, 112
ROW2 = ROW_KPI + KPI_H + G        # 264
HALF = 208                        # 兩層各 208：264–472、488–696（下緣留 24）
ROW3 = ROW2 + HALF + G            # 488
FULL = HALF * 2 + G               # 432：一路到 696
OPEX_CHILDREN = [59, 63, 64, 70, 73, 74, 75, 78, 79, 87]
UP_TO_OPERATING_PROFIT = [48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69,
                          70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 87, 101]
COL = (CONTENT - 11 * G) / 12     # 12 欄網格，每欄 88


def grid(start, span):
    """12 欄網格：從第 start 欄起占 span 欄，回傳 (x, 寬)。"""
    return round(M + start * (COL + G)), round(span * COL + (span - 1) * G)


def cols(n, i, span=1):
    """把內容寬度切成 n 等分，回傳第 i 格的 (x, 寬)。"""
    w = (CONTENT - (n - 1) * G) / n
    return round(M + i * (w + G)), round(w * span + G * (span - 1))


# ---------- 頁面 ----------
def pnl():
    v = header("pnl", "損益表", "", F("損益表 重點"))
    v += [slicer("pnl_fy", slicer_x(0, 3), 56, 184, "財務期間", "會計年度", "會計年度", default=["FY2013"], single=True),
          slicer("pnl_region", slicer_x(1, 3), 56, 184, "DimOrganization", "區域", "區域"),
          slicer("pnl_country", slicer_x(2, 3), 56, 184, "DimOrganization", "國家", "國家")]
    kpis = [("營業收入淨額", True), ("毛利率", False), ("營業費用", True), ("營業利益", True), ("營業利益率", False),
            ("本期淨利", True)]
    for i, (m, money) in enumerate(kpis):
        x, w = cols(6, i)
        refs = [("年增率", F(f"{m} 年增率"))] if money else [("去年", F(f"{m} 去年"))]
        v.append(kpi(f"pnl_kpi{i}", x, ROW_KPI, w, KPI_H, F(m), m, refs, millions=money))
    xt, wt = grid(0, 7)
    xr, wr = grid(7, 5)
    cols_ = [named(col("報表列", "科目顯示"), "科目"), named(F("損益金額 去年"), "去年"), named(F("損益金額"), "本年"),
             named(F("損益金額 差異"), "差異"), named(F("損益金額 差異率"), "差異率"),
             named(F("損益差異 影響"), "影響"), named(F("占營收"), "占營收")]
    v.append(table("pnl_table", xt, ROW2, wt, FULL, cols_,
                   "損益表　金額單位：美元　影響：藍色對淨利有利，橘色不利", sort=(col("報表列", "科目顯示"), "Ascending"),
                   cell_colors=[(f, F("報表列 底色")) for f in cols_], bars=[F("損益差異 影響")]))
    v.append(visual("pnl_trend", "lineChart", xr, ROW2, wr, HALF,
                    {"Category": [named(col("財務期間", "期間"), "期間")],
                     "Y": [named(F("營業收入淨額"), "本年"), named(F("營業收入淨額 去年"), "去年")]},
                    "各期間營業收入淨額"))
    v.append(visual("pnl_opex", "clusteredBarChart", xr, ROW3, wr, HALF,
                    {"Category": [named(col("報表列", "科目"), "科目")], "Y": [named(F("損益金額"), "金額")]},
                    "營業費用結構", row_filter("pnl_opex_rows", OPEX_CHILDREN), sort=(F("損益金額"), "Descending")))
    return {"name": "pnl", "displayName": "損益表", "visuals": v,
            "filters": [in_filter("pnl_actual", "DimScenario", "情境", ["實際"])]}


def budget():
    v = header("budget", "預算達成：FY2011 美國五區與加拿大", "", F("預算 重點"))
    for i, (key, t_) in enumerate([(50, "營業收入淨額"), (58, "營業費用"), (48, "營業利益")]):
        x, w = cols(3, i)
        v.append(kpi(f"bud_kpi{i}", x, ROW_KPI, w, KPI_H, named(F("實際（預算範圍）"), "實際"), f"{t_}（實際）",
                     [("預算", F("預算"))], row_filter(f"bud_kpi{i}_row", [key])))
    xt, wt = grid(0, 6)
    xa, wa = grid(6, 6)
    xb, wb = grid(6, 3)
    xc, wc = grid(9, 3)
    cols_ = [named(col("報表列", "科目顯示"), "科目"), named(F("實際（預算範圍）"), "實際"), named(F("預算"), "預算"),
             named(F("預算差異"), "差異"), named(F("預算差異率"), "差異率"), named(F("預算差異 影響"), "影響")]
    v.append(table("bud_table", xt, ROW2, wt, FULL, cols_,
                   "預算差異表（實際 − 預算）　影響：藍色有利，橘色不利", sort=(col("報表列", "科目顯示"), "Ascending"),
                   filters=row_filter("bud_table_rows", UP_TO_OPERATING_PROFIT),
                   cell_colors=[(f, F("報表列 底色")) for f in cols_], bars=[F("預算差異 影響")]))
    # 預算橋：堆疊柱狀圖。最底下一段白色、不顯示標籤，只負責把差異的柱子抬到對的高度
    series = [("橋 基底", "#FFFFFF", False), ("橋 預算或實際", GRAY, True), ("橋 有利", FAV, True), ("橋 不利", UNFAV, True)]
    bridge = {
        "dataPoint": [{"properties": {"fill": color(c)}, "selector": {"metadata": f"FactFinance.{m}"}} for m, c, _ in series],
        "labels": [{"properties": {"show": P(True), "labelDisplayUnits": D(1000000),
                                   "labelPrecision": {"expr": {"Literal": {"Value": "2L"}}}}}]
                  + [{"properties": {"show": P(show)}, "selector": {"metadata": f"FactFinance.{m}"}} for m, _, show in series],
        "legend": [{"properties": {"show": P(False)}}],
        "valueAxis": [{"properties": {"show": P(False), "gridlineShow": P(False)}}]}
    v.append(visual("bud_bridge", "columnChart", xa, ROW2, wa, HALF,
                    {"Category": [named(col("預算橋", "項目"), "項目")],
                     "Y": [named(F(m), m.replace("橋 ", "")) for m, _, _ in series]},
                    "營業利益：從預算到實際（藍色有利，橘色不利）", objects=bridge,
                    sort=(col("預算橋", "項目"), "Ascending")))
    v.append(visual("bud_org", "clusteredBarChart", xb, ROW3, wb, HALF,
                    {"Category": [named(col("DimOrganization", "組織簡稱"), "組織")],
                     "Y": [named(F("預算差異 影響"), "對營業利益的影響")]},
                    "各組織：對營業利益的影響", row_filter("bud_org_row", [48]),
                    objects=variance_colors(F("預算差異 影響")), sort=(F("預算差異 影響"), "Ascending")))
    v.append(visual("bud_dept", "clusteredBarChart", xc, ROW3, wc, HALF,
                    {"Category": [named(col("DimDepartmentGroup", "部門"), "部門")],
                     "Y": [named(F("預算差異 影響"), "對營業利益的影響")]},
                    "各部門費用：對營業利益的影響", row_filter("bud_dept_row", [58]),
                    objects=variance_colors(F("預算差異 影響")), sort=(F("預算差異 影響"), "Ascending")))
    return {"name": "budget", "displayName": "預算達成", "visuals": v,
            "filters": [in_filter("bud_fy", "財務期間", "會計年度", ["FY2011"])]}


def sales():
    v = header("sales", "銷售分析", "", S("銷售 重點"))
    v += [slicer("s_year", slicer_x(0, 3), 56, 184, "DimDate", "CalendarYear", "年度", default=[2013], single=True,
                 only=[2011, 2012, 2013]),
          slicer("s_channel", slicer_x(1, 3), 56, 184, "FactSales", "通路", "通路"),
          slicer("s_region", slicer_x(2, 3), 56, 184, "DimSalesTerritory", "區域", "區域")]
    for i, (m, money, growth) in enumerate([("銷售額", True, "銷售額 年增率"), ("銷售毛利率", False, None),
                                            ("銷售數量", False, None)]):
        x, w = cols(3, i)
        refs = [("年增率", S(growth))] if growth else [("去年", S(f"{m} 去年"))]
        v.append(kpi(f"s_kpi{i}", x, ROW_KPI, w, KPI_H, S(m), m, refs, millions=money))
    x0, w0 = grid(0, 6)
    v.append(visual("s_trend", "lineChart", x0, ROW2, w0, HALF,
                    {"Category": [named(col("DimDate", "MonthNumberOfYear"), "月")],
                     "Y": [named(S("銷售額"), "本年"), named(S("銷售額 去年"), "去年")]}, "每月銷售額"))
    for i, (e_, p_, t_) in enumerate([("DimProduct", "產品類別", "各產品類別"), ("DimSalesTerritory", "區域", "各區域")]):
        x, w = grid(6 + 3 * i, 3)
        v.append(visual(f"s_bar{i}", "clusteredBarChart", x, ROW2, w, HALF,
                        {"Category": [named(col(e_, p_), p_)], "Y": [named(S("銷售額"), "銷售額")]}, t_,
                        sort=(S("銷售額"), "Descending")))
    xc, wc = grid(0, 3)
    xt, wt = grid(3, 9)
    v.append(visual("s_channel_bar", "clusteredBarChart", xc, ROW3, wc, HALF,
                    {"Category": [named(col("FactSales", "通路"), "通路")], "Y": [named(S("銷售額"), "銷售額")]},
                    "各通路", sort=(S("銷售額"), "Descending")))
    v.append(table("s_top", xt, ROW3, wt, HALF,
                   [named(col("DimProduct", "子類別"), "子類別"), named(S("銷售額"), "銷售額"),
                    named(S("銷售毛利率"), "銷售毛利率"), named(S("銷售額 年增率"), "年增率")],
                   "子類別銷售額（依銷售額排序）", sort=(S("銷售額"), "Descending")))
    return {"name": "sales", "displayName": "銷售分析", "visuals": v}


def quota():
    v = header("quota", "業務配額", "", Q("配額 重點"))
    v.append(slicer("q_year", slicer_x(0, 1), 56, 184, "DimDate", "CalendarYear", "年度", default=[2013], single=True,
                    only=[2010, 2011, 2012, 2013]))
    x, w = cols(3, 0)
    v.append(kpi("q_kpi0", x, ROW_KPI, w, KPI_H, Q("配額達成率"), "整體配額達成率",
                 [("配額", Q("配額"))], millions=False))
    x, w = cols(3, 1)
    v.append(kpi("q_kpi1", x, ROW_KPI, w, KPI_H, Q("達成人數"), "達成配額的業務員",
                 [("業務員", Q("業務員數"))], millions=False))
    x, w = cols(3, 2)
    v.append(textbox("q_note", x, ROW_KPI, w, KPI_H, [
        ("口徑", 12, True, INK),
        ("只算有配額的季。直接用全年經銷銷售額，2013 年會多算 Q4，17 位業務員全部「達成」。", 11, False, INK2)],
        boxed=True))
    xl, wl = grid(0, 5)
    xt, wt = grid(5, 7)
    v.append(visual("q_combo", "clusteredColumnChart", xl, ROW2, wl, FULL,
                    {"Category": [named(col("DimDate", "年季"), "季")],
                     "Y": [named(Q("配額期間實際"), "實際"), named(Q("配額"), "配額")]},
                    "每季配額與實際（所有年度）"))
    v.append(table("q_reps", xt, ROW2, wt, FULL,
                   [named(col("DimEmployee", "業務員"), "業務員"), named(col("DimEmployee", "職稱"), "職稱"),
                    named(Q("配額"), "配額"), named(Q("配額期間實際"), "實際"), named(Q("配額達成率"), "達成率"),
                    named(Q("配額差額"), "差額")],
                   "業務員達成率（所選年度）　差額：藍色超過配額，橘色未達", sort=(Q("配額達成率"), "Descending"),
                   bars=[Q("配額差額")]))
    return {"name": "quota", "displayName": "業務配額", "visuals": v, "interactions": [("q_year", "q_combo")]}


def model_page():
    v = header("model", "資料說明", "資料來源、口徑和已知限制")
    x0, w0 = cols(2, 0)
    x1, w1 = cols(2, 1)
    v.append(textbox("m_data", x0, ROW_KPI, w0, 200, [
        ("資料", 16, True, INK),
        ("微軟官方範例資料倉儲 AdventureWorksDW（MIT 授權）", 14, False, INK),
        ("財務事實表 39,409 筆，其中損益科目 29,846 筆", 14, False, INK2),
        ("網路銷售 60,398 筆、經銷銷售 60,855 筆、業務配額 163 筆", 14, False, INK2),
        ("業務員姓名是範例資料庫裡的虛構人物", 14, False, INK2)], boxed=True))
    v.append(textbox("m_rule", x1, ROW_KPI, w1, 200, [
        ("口徑", 16, True, INK),
        ("會計期間：依財務日期先後編成 FY2011–FY2013、P01–P12，年底的結帳調整併入 P12", 14, False, INK2),
        ("匯率：外幣以當天的平均匯率換成美元；不依持股比例調整", 14, False, INK2),
        ("損益：只取本期淨利底下的 48 個科目，正負號依對淨利的方向", 14, False, INK2),
        ("配額達成率：只算有配額那幾季的經銷銷售額", 14, False, INK2)], boxed=True))
    v.append(textbox("m_limit", M, ROW_KPI + 200 + G, CONTENT, 160, [
        ("已知限制", 16, True, INK),
        ("組織陸續加入：法國、德國從 FY2012 才有資料，澳洲從 FY2013。FY2013 營收成長 26.6%，扣掉澳洲是 20.9%。", 14, False, INK2),
        ("經銷銷售只到 2013 年 11 月：2013 年經銷成長 19.1% 是 11 個月比 12 個月，兩年都比 1–11 月是 31.5%。", 14, False, INK2),
        ("預算只有 FY2011、6 個組織、到營業利益；配額沒有 2011 Q2，2013 年只到 Q3。", 14, False, INK2)],
        boxed=True))
    return {"name": "model", "displayName": "資料說明", "visuals": v}


def pages():
    return [pnl(), budget(), sales(), quota(), model_page()]


if __name__ == "__main__":
    print(json.dumps(pages()[0]["visuals"][6], ensure_ascii=False, indent=1)[:2500])
