"""PBIR 報表頁面和主題的定義（build_pbip.py 用）：4 頁，內容照 docs/powerbi.md 第 5 節。

設計依據（決定和理由見 docs/adr/0011、0012、0013）：
- 微軟的 Power BI 報表設計指引（microsoft/skills-for-fabric 的 powerbi-report-cli design 參考）：
  8px 網格、頁面邊界 24、間距 16；交叉分析篩選器放在標題列右側；KPI 要有比較基準；卡片用 cardVisual。
- 微軟官方範例報表 Corporate Spend（2026 版 powerbi-desktop-samples）：頁面標題後面接一句用途、
  圖表有主標和副標、說明放在「?」說明鈕；負數加括號；差異用藍（有利）、橘（不利）。
- Tableau 官方的損益表範本（Tableau Exchange「Income Statement (+Budget)」）：金額黑字、差異的數字直接上藍橘色、
  年增率加 ▲▼ 表示漲跌方向；長條依有利或不利上色，不畫整片深色的長條（2026-12-24 改版，ADR-0011）。
- 顏色：本年的折線用深灰 #3A4250；去年、預算這類對照用灰 #8A93A0（對白底 3:1 以上）；藍 #0F6CBD、橘 #B84A12 只表示有利、不利。
"""
import json

INK, INK2, LINE, PAGE_BG = "#252423", "#605E5C", "#E6E8EB", "#F4F5F7"
BLUE, GRAY = "#257DE0", "#8A93A0"   # BLUE 只用在頁籤、表頭底線（介面元素），不用在資料上
# 本年的折線用深灰，去年、預算這類對照用中灰：彩色只留給差異（藍有利、橘不利），
# 否則藍色的線會被讀成「有利」（ADR-0011）
ACT = "#3A4250"
# 差異的顏色照微軟 Corporate Spend 和 Tableau 損益表範本：藍＝有利、橘＝不利，藍橘色盲也分得清楚。
# 哪些數字、長條上色由模型裡的「… 字色」「… 長條顏色」量值決定（build_pbip.py 的 tone()）
FAV, UNFAV = "#118DFF", "#E66C37"   # 長條用；小字用深一點的同色系（build_pbip.py 的 TEXT）
FONT, FONT_SB = "Segoe UI", "Segoe UI Semibold"
W, M, G = 1280, 24, 16           # 頁寬、邊界、間距
CONTENT = W - 2 * M              # 1232

THEME = {
    "name": "AWFinance",
    "dataColors": [ACT, GRAY, "#F47230", "#00B894", "#F2A600", "#6A4CE2", "#EE7FAC", "#008A17"],
    "foreground": INK, "foregroundNeutralSecondary": INK2, "background": "#FFFFFF",
    "backgroundLight": "#F3F4F6", "tableAccent": BLUE,
    "good": FAV, "bad": UNFAV, "neutral": INK2,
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
            "subTitle": [{"fontSize": 10, "fontFamily": FONT, "fontColor": {"solid": {"color": INK2}}, "alignment": "left"}],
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
                        "labelPrecision": 2, "labelPosition": "OutsideEnd"}],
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


def not_blank(name, entity, prop_):
    """視覺效果層級篩選：這一欄不是空白。"""
    return {"name": name, "field": col(entity, prop_), "type": "Advanced",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"Not": {"Expression": {"In": {
                           "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": prop_}}],
                           "Values": [[{"Literal": {"Value": "null"}}]]}}}}}]}}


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


def visual(name, vtype, x, y, w, h, roles, title=None, filters=None, objects=None, sort=None, vco=None,
           subtitle=None, info=None):
    """subtitle：標題下的副標（例如「依科目」）。info：右上角「?」說明鈕的文字，照 Corporate Spend 範例把顏色和口徑寫在這裡。"""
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
    if subtitle:
        vco["subTitle"] = [{"properties": {"show": P(True), "text": P(subtitle)}}]
    if info:
        vco["visualHeader"] = [{"properties": {"show": P(True), "showTooltipButton": P(True)}}]
        vco["visualHeaderTooltip"] = [{"properties": {"text": P(info)}}]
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
    # 維度表有對不到事實表的列（例如區域空白的上層組織），篩選器會多出「(空白)」：一律排除空白
    filters = [in_filter(f"{name}_only", entity, prop_, only)] if only else [not_blank(f"{name}_nb", entity, prop_)]
    return visual(name, "slicer", x, y, w, 56, {"Values": [named(col(entity, prop_), label)]}, None, filters, objects)


def kpi(name, x, y, w, h, value, title, refs=(), filters=None, millions=True, info=None):
    """KPI 卡片：指標名稱、大數字（金額顯示成 $39.96M），下面是參考標籤（例如「預算 $22.11M　達成 90.4%」）。
    refs：[(標籤, 量值)]、[(標籤, 量值, 顯示單位)] 或 [(標籤, 量值, 顯示單位, 顏色量值)]；
    金額的參考標籤用和大數字一樣的單位（百萬、小數 2 位）。大數字黑色；有顏色量值的參考標籤（年增率、有利(不利)）
    照 Tableau 損益表範本上藍橘色。"""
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
            for n, ((_, m, *_u), i) in enumerate(zip(refs, ids))]
        # 屬性名稱照官方範例的主題：title*／value* 前綴（titleFontSize、valueFontColor…）
        objects["referenceLabelTitle"] = [
            {"properties": {"titleContentType": P("custom"), "titleText": P(label), "titleFontColor": color(INK2),
                            "titleFontSize": D(10)},
             "selector": {"metadata": qref, "id": i}} for (label, *_r), i in zip(refs, ids)]
        def ref_units(r):
            u = r[2] if len(r) > 2 else 1
            out = {"valueDisplayUnits": D(u)}
            if u > 1:
                out["valuePrecision"] = {"expr": {"Literal": {"Value": "2L" if u >= 1000000 else "1L"}}}
            return out
        objects["referenceLabelValue"] = [
            {"properties": {**ref_units(r), "valueFontColor": color(r[3] if len(r) > 3 else INK), "valueFontSize": D(10)},
             "selector": {"metadata": qref, "id": i}} for r, i in zip(refs, ids)]
        objects["divider"] = [{"properties": {"show": P(False)}, "selector": {"id": "default"}}]
        # 屬性名稱和可用值查自 Power BI 的主題 schema（reportThemeSchema 2.160 的 visual-cardVisual）：
        # 自訂標題要 titleContentType=custom；sentence＝標題和數值排同一行；關掉參考標籤的灰底
        objects["referenceLabel"].append({"properties": {"backgroundShow": P(False)}})
        # 一個參考標籤放在大數字下面；兩個的話放在大數字右邊、上下排（卡片高度只放得下一行）。
        # position 的寫法照官方範例；橫排（arrangement=columns）會把標題和數值拆成兩行，實測放不下
        layout = {"style": P("sentence"), "arrangement": P("rows")}
        if len(refs) > 1:
            layout.update(position=P("right"), verticalAlignment=P("bottom"), horizontalAlignment=P("left"))
            objects["referenceLabelLayout"] = [{"properties": layout, "selector": {"id": "default"}}]
        else:
            objects["referenceLabelLayout"] = [{"properties": layout}]
    vco = {"title": [{"properties": {"show": P(True), "text": P(title), "fontSize": D(11),
                                     "fontFamily": P(FONT), "fontColor": color(INK2)}}],
           "padding": [{"properties": {"top": D(12), "bottom": D(12), "left": D(16), "right": D(16)}}]}
    return visual(name, "cardVisual", x, y, w, h, {"Data": [value]}, None, filters, objects, vco=vco, info=info)


def fill_by(measure):
    """長條依量值回傳的顏色上色（例如有利藍、不利橘）。只有一個直條數列時才有作用。"""
    return [{"properties": {"fill": color(measure)},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]


def table(name, x, y, w, h, columns, title, sort=None, filters=None, cell_colors=(), font_colors=(),
          subtitle=None, info=None):
    """表格。cell_colors／font_colors：[(欄位, 顏色量值)]，依欄位值設定底色／字色（差異的數字直接上藍橘色）。"""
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
    return visual(name, "tableEx", x, y, w, h, {"Values": columns}, title, filters, objects, sort,
                  subtitle=subtitle, info=info)


# ---------- 頁首、頁尾 ----------
# 照微軟官方範例（Corporate Spend）：左上角是頁面標題，同一行接一句很短的用途；右上角是篩選器。
# 圖表是「主標＋副標」（例如「營業費用／依科目」）；顏色和口徑的說明放在圖表右上角的「?」說明鈕。
PAGES = [("pnl", "損益表"), ("budget", "預算達成"), ("sales", "銷售分析"), ("quota", "業務配額")]
SOURCE = "資料來源：微軟 AdventureWorksDW 範例資料倉儲（MIT 授權）　金額單位：美元"


def header(page, title, purpose):
    def states(prop, default, selected):
        return [{"properties": {"show": P(True)}},
                {"properties": {prop: color(default)}, "selector": {"id": "default"}},
                {"properties": {prop: color(selected)}, "selector": {"id": "selected"}}]
    nav = container(f"{page}_nav", 600, 16, W - 600 - M, 32, {
        "visualType": "pageNavigator",
        "objects": {"fill": states("fillColor", "#FFFFFF", BLUE),
                    "outline": states("lineColor", LINE, BLUE),
                    "text": states("fontColor", INK2, "#FFFFFF")}})
    title_box = container(f"{page}_title", M, 56, 600, 40, {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [
            {"value": title + "　", "textStyle": {"fontFamily": FONT_SB, "fontSize": "24px", "color": INK}},
            {"value": purpose, "textStyle": {"fontFamily": FONT, "fontSize": "13px", "color": INK2}}],
            "horizontalTextAlignment": "left"}]}}]}})
    return [textbox(f"{page}_brand", M, 16, 560, 24, [("AdventureWorks 財務與銷售報表", 13, True, INK2)]), nav, title_box]


def footer(page, note=""):
    """頁尾：資料來源，加上這一頁最重要的資料說明（靜態截圖、PDF 也看得到，不只放在「?」說明鈕）。"""
    text = SOURCE + ("　｜　" + note if note else "")
    return textbox(f"{page}_source", M, 692, CONTENT, 24, [(text, 10, False, INK2)])  # 太矮會出現捲軸


def slicer_x(i, n, w=184):
    """標題列右側由右往左排的交叉分析篩選器。"""
    return W - M - (n - i) * w - (n - i - 1) * G


# 每一頁都是 1280×720（16:9），一個畫面看完；長的表格在表格裡捲動
ROW_KPI, KPI_H = 120, 112        # 篩選器 56–112，KPI 120–232（再矮，大數字會被參考標籤蓋住）
ROW2 = ROW_KPI + KPI_H + G        # 248
BOTTOM = 680                      # 內容到 680，頁尾在 692
FULL = BOTTOM - ROW2              # 432
HALF = (FULL - G) // 2            # 兩層各 208：248–456、472–680
ROW3 = ROW2 + HALF + G            # 472
OPEX_CHILDREN = [59, 63, 64, 70, 73, 74, 75, 78, 79, 87]
UP_TO_OPERATING_PROFIT = [48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69,
                          70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 87, 101]
COL = (CONTENT - 11 * G) / 12     # 12 欄網格，每欄 88


def grid(start, span):
    return round(M + start * (COL + G)), round(span * COL + (span - 1) * G)


def cols(n, i, span=1):
    w = (CONTENT - (n - 1) * G) / n
    return round(M + i * (w + G)), round(w * span + G * (span - 1))


IMPACT_INFO = ("「有利(不利)」照財務報表的慣例，把差異換算成對{target}的影響：收入增加、費用減少是正數（有利），反過來加括號（不利）。"
               "數字藍色是有利，橘色是不利。")
GROWTH_INFO = "法國、德國從 FY2012 才有財務資料，澳洲從 FY2013。年增率包含新加入組織的金額。"


def impact_bars(name, x, y, w, h, category, title, subtitle, row_keys, info, units=1000):
    """依某個維度排的「對營業利益的影響」長條：往左、橘色不利，往右、藍色有利（顏色說明在「?」說明鈕）。"""
    objects = {"dataPoint": fill_by(F("預算差異 長條顏色"))}
    objects["labels"] = [{"properties": {"labelDisplayUnits": D(units),
                                         "labelPrecision": {"expr": {"Literal": {"Value": "0L"}}}}}]
    return visual(name, "clusteredBarChart", x, y, w, h,
                  {"Category": [category], "Y": [named(F("預算差異 影響"), "對營業利益的影響")]}, title,
                  row_filter(f"{name}_row", row_keys), objects, sort=(F("預算差異 影響"), "Ascending"),
                  subtitle=subtitle, info=info)


# ---------- 頁面 ----------
def pnl():
    v = header("pnl", "損益表", "所選會計年度與前一年比較")
    v += [slicer("pnl_fy", slicer_x(0, 3), 56, 184, "財務期間", "會計年度", "會計年度", default=["FY2013"], single=True),
          slicer("pnl_region", slicer_x(1, 3), 56, 184, "DimOrganization", "區域", "區域"),
          slicer("pnl_country", slicer_x(2, 3), 56, 184, "DimOrganization", "國家", "國家")]
    kpis = [("營業收入淨額", True), ("毛利率", False), ("營業費用", True), ("營業利益", True), ("營業利益率", False),
            ("本期淨利", True)]
    for i, (m, money) in enumerate(kpis):
        x, w = cols(6, i)
        refs = [("年增率", F(f"{m} 年增率"), 1, F(f"{m} 年增率 字色"))] if money else [("去年", F(f"{m} 去年"))]
        v.append(kpi(f"pnl_kpi{i}", x, ROW_KPI, w, KPI_H, F(m), m, refs, millions=money, info=GROWTH_INFO))
    xt, wt = grid(0, 7)
    xr, wr = grid(7, 5)
    cols_ = [named(col("報表列", "科目顯示"), "科目"), named(F("損益金額 去年"), "去年"), named(F("損益金額"), "本年"),
             named(F("損益差異 影響"), "有利(不利)"), named(F("損益差異率 影響"), "有利(不利)%"),
             named(F("占營收"), "占營收")]
    v.append(table("pnl_table", xt, ROW2, wt, FULL, cols_, "損益表", sort=(col("報表列", "科目顯示"), "Ascending"),
                   cell_colors=[(f, F("報表列 底色")) for f in cols_],
                   font_colors=[(F("損益差異 影響"), F("損益差異 字色")), (F("損益差異率 影響"), F("損益差異 字色"))],
                   subtitle="本年和去年的差異，換算成對淨利的影響：正數有利，(括號) 不利", info=IMPACT_INFO.format(target="本期淨利")))
    TREND_H = 176   # 趨勢圖矮一點，營業費用圖才放得下 6 列
    v.append(visual("pnl_trend", "lineChart", xr, ROW2, wr, TREND_H,
                    {"Category": [named(col("財務期間", "期間"), "期間")],
                     "Y": [named(F("營業收入淨額"), "本年"), named(F("營業收入淨額 去年"), "去年")]},
                    "營業收入淨額", subtitle="依期間，本年與去年"))
    # 10 個費用科目放不下（長條圖每個類別至少 20px），照財報慣例列前 5 大，其餘合併成「其他 5 項」放最後
    v.append(visual("pnl_opex", "clusteredBarChart", xr, ROW2 + TREND_H + G, wr, FULL - TREND_H - G,
                    {"Category": [named(col("報表列", "費用分組"), "科目")], "Y": [named(F("損益金額 合計"), "金額")],
                     "Tooltips": [named(F("損益差異 影響 合計"), "有利(不利)")]},
                    "營業費用", row_filter("pnl_opex_rows", OPEX_CHILDREN), sort=(col("報表列", "費用分組"), "Ascending"),
                    objects={"dataPoint": fill_by(F("損益差異 合計 長條顏色"))},
                    subtitle="本年；藍色比去年省，橘色比去年多花",
                    info="營業費用有 10 個科目，金額最大的 5 個（依全部年度合計）各列一行，其餘 5 個（租金、辦公用品、專業服務費、行銷費用、其他費用）合併成「其他 5 項」。"
                         "長條長度是本年金額，顏色是和去年比：藍色費用減少（有利），橘色費用增加（不利），去年沒有資料時灰色。"))
    v.append(footer("pnl", "法國、德國 FY2012、澳洲 FY2013 起才有財務資料，年增率包含新加入的組織"))
    return {"name": "pnl", "displayName": "損益表", "visuals": v,
            "filters": [in_filter("pnl_actual", "DimScenario", "情境", ["實際"])]}


def budget():
    v = header("budget", "預算達成", "FY2011　美國五區與加拿大　實際與預算比較")
    for i, (key, t_) in enumerate([(50, "營業收入淨額"), (58, "營業費用"), (48, "營業利益")]):
        x, w = cols(3, i)
        v.append(kpi(f"bud_kpi{i}", x, ROW_KPI, w, KPI_H, named(F("實際（預算範圍）"), "實際"), f"{t_}（實際）",
                     [("預算", F("預算"), 1000000), ("有利(不利)", F("預算差異 影響"), 1000000, F("預算差異 字色"))],
                     row_filter(f"bud_kpi{i}_row", [key]),
                     info="只有 FY2011、美國五區和加拿大編了預算，而且只編到營業利益；實際數取同樣的範圍。"))
    xt, wt = grid(0, 6)
    xa, wa = grid(6, 6)
    xb, wb = grid(6, 3)
    xc, wc = grid(9, 3)
    cols_ = [named(col("報表列", "科目顯示"), "科目"), named(F("實際（預算範圍）"), "實際"), named(F("預算"), "預算"),
             named(F("預算差異 影響"), "有利(不利)"), named(F("預算差異率 影響"), "有利(不利)%")]
    v.append(table("bud_table", xt, ROW2, wt, FULL, cols_, "預算差異表", sort=(col("報表列", "科目顯示"), "Ascending"),
                   filters=row_filter("bud_table_rows", UP_TO_OPERATING_PROFIT),
                   cell_colors=[(f, F("報表列 底色")) for f in cols_],
                   font_colors=[(F("預算差異 影響"), F("預算差異 字色")), (F("預算差異率 影響"), F("預算差異 字色"))],
                   subtitle="實際和預算的差異，換算成對營業利益的影響：正數有利，(括號) 不利", info=IMPACT_INFO.format(target="營業利益")))
    # 預算橋：疊加直條圖。白色「基底」把差異的柱子墊到前一步的高度。差異的柱子很細，數字放不進去，
    # 所以差異的數字改用「自訂標籤值」顯示在白色基底的頂端（緊貼在差異柱子下方），格式和表格一樣：負數加括號
    series = [("橋 基底", "#FFFFFF", False), ("橋 預算或實際", GRAY, True), ("橋 有利", FAV, False), ("橋 不利", UNFAV, False)]
    base_sel = {"metadata": "FactFinance.橋 基底"}
    bridge = {
        "dataPoint": [{"properties": {"fill": color(c)}, "selector": {"metadata": f"FactFinance.{m}"}} for m, c, _ in series],
        "labels": [{"properties": {"show": P(True), "labelDisplayUnits": D(1000000),
                                   "labelPrecision": {"expr": {"Literal": {"Value": "2L"}}}}}]
                  + [{"properties": {"show": P(show)}, "selector": {"metadata": f"FactFinance.{m}"}} for m, _, show in series[1:]]
                  + [{"properties": {"show": P(True), "labelPosition": P("InsideEnd"), "color": color(INK)}, "selector": base_sel},
                     # 自訂標籤值的寫法照微軟 BCApps 的 Power BI 報表：另外一筆、selector 帶 dataViewWildcard
                     {"properties": {"dynamicLabelValue": {"expr": F("橋 影響")}},
                      "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], **base_sel, "highlightMatching": 1}}],
        "legend": [{"properties": {"show": P(False)}}],
        "valueAxis": [{"properties": {"show": P(False), "gridlineShow": P(False)}}]}
    BRIDGE_H = 176   # 預算橋矮一點，下面兩張長條圖才放得下 6、7 個類別（每個類別至少 20px）
    v.append(visual("bud_bridge", "columnChart", xa, ROW2, wa, BRIDGE_H,
                    {"Category": [named(col("預算橋", "項目"), "項目")],
                     "Y": [named(F(m), m.replace("橋 ", "")) for m, _, _ in series],
                     "Tooltips": [named(F("橋 影響"), "差異")]},
                    "營業利益", objects=bridge, sort=(col("預算橋", "項目"), "Ascending"),
                    subtitle="從預算到實際；藍色有利，橘色不利",
                    info="灰色的第一根是預算營業利益，最後一根是實際營業利益；中間每一根是該項差異對營業利益的影響：藍色有利、橘色不利。"))
    v.append(impact_bars("bud_org", xb, ROW2 + BRIDGE_H + G, wb, FULL - BRIDGE_H - G, named(col("DimOrganization", "組織簡稱"), "組織"),
                         "營業利益差異", "依組織；藍色有利，橘色不利", [48],
                         "長條是營業利益的差異（實際減預算）：往左、橘色是低於預算。標籤單位是千元，中區只差 $3,641，所以很短。"))
    v.append(impact_bars("bud_dept", xc, ROW2 + BRIDGE_H + G, wc, FULL - BRIDGE_H - G, named(col("DimDepartmentGroup", "部門"), "部門"),
                         "營業費用差異", "依部門；藍色有利，橘色不利", [58],
                         "長條是費用差異對營業利益的影響：費用超支會讓營業利益變少，所以往左、橘色。標籤單位是千元。"))
    v.append(footer("budget", "預算只有 FY2011、美國五區和加拿大，只編到營業利益"))
    return {"name": "budget", "displayName": "預算達成", "visuals": v,
            "filters": [in_filter("bud_fy", "財務期間", "會計年度", ["FY2011"])]}


def sales():
    v = header("sales", "銷售分析", "所選年度與前一年比較")
    v += [slicer("s_year", slicer_x(0, 3), 56, 184, "DimDate", "CalendarYear", "年度", default=[2013], single=True,
                 only=[2011, 2012, 2013]),
          slicer("s_channel", slicer_x(1, 3), 56, 184, "FactSales", "通路", "通路"),
          slicer("s_region", slicer_x(2, 3), 56, 184, "DimSalesTerritory", "區域", "區域")]
    reseller_note = ("經銷訂單一個月一批，日期被整批往前位移過：第一批落在 2010-12-29，最後一批是 2013-11-29。"
                     "所以日曆年 2013 只有 11 批（2012 年 12 批），年增率會偏低；2011 年 2、4、6 月沒有批次，3、5、8 月各有兩批。")
    for i, (m, money, growth) in enumerate([("銷售額", True, "銷售額 年增率"), ("銷售毛利率", False, None),
                                            ("銷售數量", False, None)]):
        x, w = cols(3, i)
        refs = ([("年增率", S(growth), 1, S("銷售額 年增率 字色"))] if growth else
                [("去年", S(f"{m} 去年"), 1000)] if m == "銷售數量" else [("去年", S(f"{m} 去年"))])
        v.append(kpi(f"s_kpi{i}", x, ROW_KPI, w, KPI_H, S(m), m, refs, millions=money, info=reseller_note))
    x0, w0 = grid(0, 6)
    v.append(visual("s_trend", "lineChart", x0, ROW2, w0, HALF,
                    {"Category": [named(col("DimDate", "MonthNumberOfYear"), "月")],
                     "Y": [named(S("銷售額"), "本年"), named(S("銷售額 去年"), "去年")]}, "銷售額",
                    subtitle="依月份，本年與去年（2013 年經銷只有 11 批）", info=reseller_note))
    YOY_FILL = {"dataPoint": fill_by(S("銷售額 年增率 長條顏色"))}
    YOY_INFO = "長條長度是所選年度的銷售額，顏色是和去年比：藍色成長，橘色衰退，去年沒有資料（2011 年）時灰色。" + reseller_note
    for i, (e_, p_, sub) in enumerate([("DimProduct", "產品類別", "依產品類別；藍色比去年多，橘色比去年少"),
                                       ("DimSalesTerritory", "區域", "依區域；藍色比去年多，橘色比去年少")]):
        x, w = grid(6 + 3 * i, 3)
        v.append(visual(f"s_bar{i}", "clusteredBarChart", x, ROW2, w, HALF,
                        {"Category": [named(col(e_, p_), p_)], "Y": [named(S("銷售額"), "銷售額")],
                         "Tooltips": [named(S("銷售額 年增率"), "年增率")]}, "銷售額",
                        sort=(S("銷售額"), "Descending"), subtitle=sub, objects=YOY_FILL, info=YOY_INFO))
    xc, wc = grid(0, 3)
    xt, wt = grid(3, 9)
    v.append(visual("s_channel_bar", "clusteredBarChart", xc, ROW3, wc, HALF,
                    {"Category": [named(col("FactSales", "通路"), "通路")], "Y": [named(S("銷售額"), "銷售額")],
                     "Tooltips": [named(S("銷售額 年增率"), "年增率")]},
                    "銷售額", sort=(S("銷售額"), "Descending"), subtitle="依通路；藍色比去年多，橘色比去年少",
                    objects=YOY_FILL, info=YOY_INFO))
    v.append(table("s_top", xt, ROW3, wt, HALF,
                   [named(col("DimProduct", "子類別"), "子類別"), named(S("銷售額"), "銷售額"),
                    named(S("銷售毛利率"), "銷售毛利率"), named(S("銷售額 年增率"), "年增率")],
                   "銷售額", sort=(S("銷售額"), "Descending"), subtitle="依子類別",
                   font_colors=[(S("銷售額 年增率"), S("銷售額 年增率 字色"))],
                   info="只列所選年度有銷售的子類別。Wheels、Forks 等 7 個子類別 2012 年 11 月之後停賣，2013 年不會出現。"))
    v.append(footer("sales", "經銷訂單日期被位移，日曆年 2013 只有 11 批；銷售和財務是範例資料庫裡各自獨立的資料，金額不能互相對帳"))
    return {"name": "sales", "displayName": "銷售分析", "visuals": v}


def quota():
    v = header("quota", "業務配額", "業務員每一期的配額與經銷銷售額")
    v.append(slicer("q_year", slicer_x(0, 1), 56, 184, "配額期間", "配額年度", "配額年度", default=[2013], single=True))
    rule = ("配額達成率＝有配額那幾期的經銷銷售額 ÷ 配額。每一期從這筆配額的日期起，到下一筆配額日期的前一天，"
            "不用日曆季：資料的日期整批往前位移了幾天，用日曆季的話 2011 Q3 會有兩筆配額。")
    for i, (m, title, ref_, money) in enumerate([
            ("配額達成率", "整體配額達成率", ("配額", Q("配額"), 1000000), False),
            ("配額期間實際", "配額期間的經銷銷售額", ("差額", Q("配額差額"), 1000000, Q("配額差額 字色")), True),
            ("達成人數", "達成配額的業務員", ("業務員", Q("業務員數")), False)]):
        x, w = cols(3, i)
        v.append(kpi(f"q_kpi{i}", x, ROW_KPI, w, KPI_H, Q(m), title, [ref_], millions=money, info=rule))
    xl, wl = grid(0, 5)
    xt, wt = grid(5, 7)
    # 兩個直條數列時，依量值上色沒有作用（2026-12-24 實測，長條維持數列的顏色），所以配額畫成線，直條只留實際一個數列
    v.append(visual("q_combo", "lineClusteredColumnComboChart", xl, ROW2, wl, FULL,
                    {"Category": [named(col("配額期間", "季別"), "季")],
                     "Y": [named(Q("配額期間實際"), "實際")], "Y2": [named(Q("配額"), "配額")]},
                    "配額與實際", subtitle="依配額期間，所有年度；灰線是配額，長條是實際：藍色達成，橘色未達",
                    objects={"dataPoint": fill_by(Q("配額差額 長條顏色"))
                             + [{"properties": {"fill": color(GRAY)}, "selector": {"metadata": ref(Q("配額"))[0]}}],
                             "lineStyles": [{"properties": {"strokeWidth": D(2), "showMarker": P(True)}}],
                             # 不用第二座標軸：配額和實際是同一個單位，要用同一把尺比
                             "valueAxis": [{"properties": {"secShow": P(False), "start": D(0)}}],
                             "legend": [{"properties": {"show": P(False)}}]},
                    info="配額期間依配額日期的先後編號，2011 Q1 到 2013 Q4 共 12 期，每一期都有配額和經銷銷售。"))
    v.append(table("q_reps", xt, ROW2, wt, FULL,
                   [named(col("DimEmployee", "業務員"), "業務員"), named(col("DimEmployee", "職稱"), "職稱"),
                    named(Q("配額"), "配額"), named(Q("配額期間實際"), "實際"), named(Q("配額達成率"), "達成率"),
                    named(Q("配額差額"), "差額")],
                   "配額達成率", sort=(Q("配額達成率"), "Descending"),
                   font_colors=[(Q("配額達成率"), Q("配額差額 字色")), (Q("配額差額"), Q("配額差額 字色"))],
                   subtitle="依業務員，所選年度",
                   info="「差額」是實際減配額。達成率和差額的數字藍色是達成，橘色是未達。" + rule))
    v.append(footer("quota", "配額期間：從一筆配額日期起，到下一筆的前一天。2013 配額年度從 2012-12-28 起算，所以比銷售分析頁的 2013 年經銷多一批訂單"))
    return {"name": "quota", "displayName": "業務配額", "visuals": v, "interactions": [("q_year", "q_combo")]}


def pages():
    return [pnl(), budget(), sales(), quota()]


if __name__ == "__main__":
    print(json.dumps(pages()[0]["visuals"][6], ensure_ascii=False, indent=1)[:2500])
