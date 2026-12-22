"""用 Power BI Desktop 裡真正的 DAX 量值，和答案比對（checks/page_values_*.json：儀表板頁面的數字；配額改口徑後由 aw_export.quota() 重算，ADR-0014）。

check_pbi_model.py 是用 pandas 照 DAX 的邏輯重算；這支是直接問 Power BI，驗的是模型裡實際的 DAX。

需要：Windows 上的 Power BI Desktop 開著 powerbi/AWFinanceSales.pbip，而且已經重新整理過資料。
  uv run scripts/check_powerbi.py            # 比對
  uv run scripts/check_powerbi.py --refresh  # 先重新整理再比對
第一次執行會從 NuGet 下載 ADOMD 用戶端到 Windows 的 %TEMP%\\awpbi\\adomd。
"""
import argparse
import io
import json
import subprocess
import urllib.request
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Windows 的 PowerShell 要用 Windows 路徑讀這個 repo 裡的 pbi_dax.ps1（\\wsl.localhost\...）
SCRIPT = subprocess.run(["wslpath", "-w", str(ROOT / "scripts" / "pbi_dax.ps1")], capture_output=True,
                        text=True).stdout.strip()
ADOMD = "https://www.nuget.org/api/v2/package/Microsoft.AnalysisServices.AdomdClient.retail.amd64"


def win_temp() -> tuple[str, Path]:
    t = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "$env:TEMP"], capture_output=True,
                       text=True).stdout.strip()
    linux = subprocess.run(["wslpath", t], capture_output=True, text=True).stdout.strip()
    return t, Path(linux) / "awpbi"


def ensure_adomd(work: Path):
    if (work / "adomd" / "lib" / "net45" / "Microsoft.AnalysisServices.AdomdClient.dll").exists():
        return
    work.mkdir(parents=True, exist_ok=True)
    print("下載 ADOMD 用戶端")
    zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(ADOMD).read())).extractall(work / "adomd")


def run(mode: str, text: str, role: str = "") -> str:
    """role：用這個 RLS 角色的身分查詢（例如 "北美"）；空字串是不套角色。
    查詢文字寫到暫存檔再交給 PowerShell；檔名每次不同，同時跑兩個查詢才不會互相蓋掉。"""
    wt, work = win_temp()
    ensure_adomd(work)
    tag = uuid.uuid4().hex[:8]
    files = [work / f"query_{tag}.txt"]
    files[0].write_text(text, encoding="utf-8")
    args = [mode, wt + rf"\awpbi\query_{tag}.txt"]
    if role:
        files.append(work / f"role_{tag}.txt")
        files[1].write_text(role, encoding="utf-8")
        args.append(wt + rf"\awpbi\role_{tag}.txt")
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SCRIPT, *args],
                           capture_output=True)
    finally:
        for f in files:
            f.unlink(missing_ok=True)
    out = r.stdout.decode("utf-8", "replace").replace("\r", "")
    if r.returncode or "Exception" in out:
        raise SystemExit(out + r.stderr.decode("utf-8", "replace"))
    return out


# ---------- 要比對的數字 ----------
PNL = {"營收": "[營業收入淨額]", "營收去年": "[營業收入淨額 去年]", "營收成長": "[營業收入淨額 年增率]",
       "毛利率": "[毛利率]", "毛利率去年": "[毛利率 去年]", "營業費用": "[營業費用]", "營業費用去年": "[營業費用 去年]",
       "營業費用成長": "[營業費用 年增率]", "營業利益": "[營業利益]", "營業利益成長": "[營業利益 年增率]",
       "營業利益率": "[營業利益率]", "營業利益率去年": "[營業利益率 去年]", "淨利": "[本期淨利]",
       "淨利成長": "[本期淨利 年增率]"}
BUD = {"實際": "[實際（預算範圍）]", "預算": "[預算]", "達成率": "DIVIDE ( [實際（預算範圍）], [預算] )"}
SALES = {"銷售額": "[銷售額]", "毛利": "[銷售毛利]", "毛利率": "[銷售毛利率]", "數量": "[銷售數量]",
         "銷售額去年": "[銷售額 去年]", "銷售額成長": "[銷售額 年增率]",
         "毛利率去年": "[銷售毛利率 去年]", "數量去年": "[銷售數量 去年]"}   # 用卡片上實際的量值


def s(v):
    return '"' + v.replace('"', '""') + '"'


def checks() -> list[tuple[str, str, float]]:
    base = json.loads((ROOT / "checks" / "page_values_base.json").read_text(encoding="utf-8"))
    na12 = json.loads((ROOT / "checks" / "page_values_fy2012_na.json").read_text(encoding="utf-8"))
    out = []

    def fin(fy, extra=""):
        return f"'財務期間'[會計年度] = {s(fy)}, DimScenario[情境] = \"實際\"" + extra

    for label, values, flt in [("FY2013", base["pnl_kpi"], fin("FY2013")),
                               ("FY2013 歐洲", base["pnl_kpi_eu"], fin("FY2013", ', DimOrganization[區域] = "歐洲"')),
                               ("FY2012 北美", na12["pnl_kpi"], fin("FY2012", ', DimOrganization[區域] = "北美"'))]:
        for k, expr in PNL.items():
            if k in values:
                out.append((f"{label} {k}", f"CALCULATE ( {expr}, {flt} )", values[k]))
    for prefix, key in [("營收", 50), ("費用", 58), ("利益", 48)]:
        for k, expr in BUD.items():
            out.append((f"FY2011 {prefix}{k}",
                        f"CALCULATE ( {expr}, '財務期間'[會計年度] = \"FY2011\", '報表列'[科目鍵] = {key} )",
                        base["bud_kpi"][prefix + k]))
    # 報表上的加總關係（儀表板沒有這兩張圖，用同一頁的 KPI 數字驗）：
    # 營業費用圖的 6 列（前 5 大＋其他 5 項）加起來等於營業費用；預算橋的預算加 3 個差異等於實際營業利益
    out.append(("FY2013 營業費用圖 6 列合計",
                f"CALCULATE ( SUMX ( FILTER ( VALUES ( '報表列'[費用分組] ), NOT ISBLANK ( '報表列'[費用分組] ) ),"
                f" [損益金額 合計] ), {fin('FY2013')} )", base["pnl_kpi"]["營業費用"]))
    out.append(("FY2011 預算橋 預算＋差異",
                "CALCULATE ( CALCULATE ( [預算], '報表列'[科目鍵] = 48 ) + SUMX ( VALUES ( '預算橋'[順序] ), [橋 影響] ),"
                " '財務期間'[會計年度] = \"FY2011\" )", base["bud_kpi"]["利益實際"]))
    # 預算範圍要在部門篩選之外決定：各部門的差異加起來要等於營業費用的差異（審查時發現少 $7,608）
    out.append(("FY2011 營業費用差異 各部門合計",
                "CALCULATE ( SUMX ( VALUES ( DimDepartmentGroup[部門] ), [預算差異 影響] ),"
                " '財務期間'[會計年度] = \"FY2011\", '報表列'[科目鍵] = 58 )",
                -(base["bud_kpi"]["費用實際"] - base["bud_kpi"]["費用預算"])))
    # 去年虧損時年增率不算：德國 FY2013 營業利益由虧損 $51,035 轉為獲利，年增率要是空白（第三輪審查）
    out.append(("FY2013 德國 營業利益年增率是空白（去年虧損）",
                "IF ( ISBLANK ( CALCULATE ( [營業利益 年增率], " + fin("FY2013", ', DimOrganization[國家] = "德國"') + " ) ), 1, 0 )", 1))
    for k, expr in SALES.items():
        out.append((f"2013 {k}", f"CALCULATE ( {expr}, DimDate[CalendarYear] = 2013 )", base["s_kpi"][k]))
    for ch in base["s_channel"]:
        f = f"DimDate[CalendarYear] = 2013, FactSales[通路] = {s(ch['通路'])}"
        out += [(f"2013 {ch['通路']}銷售額", f"CALCULATE ( [銷售額], {f} )", ch["銷售額"]),
                (f"2013 {ch['通路']}毛利率", f"CALCULATE ( [銷售毛利率], {f} )", ch["毛利率"]),
                (f"2013 {ch['通路']}成長率", f"CALCULATE ( [銷售額 年增率], {f} )", ch["成長率"])]
    for r in base["q_rep"]:
        f = f"'配額期間'[配額年度] = 2013, DimEmployee[業務員] = {s(r['業務員'])}"
        out += [(f"2013 {r['業務員']} 配額", f"CALCULATE ( [配額], {f} )", r["配額"]),
                (f"2013 {r['業務員']} 配額期間實際", f"CALCULATE ( [配額期間實際], {f} )", r["實際銷售額"]),
                (f"2013 {r['業務員']} 達成率", f"CALCULATE ( [配額達成率], {f} )", r["達成率"])]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    if args.refresh:
        print(run("tmsl", '{"refresh":{"type":"full","objects":[{"database":"__DB__"}]}}').strip())
    cs = checks()
    rows = ",\n".join(f'ROW ( "i", {i}, "v", 0.0 + ( {expr} ) )' for i, (_, expr, _) in enumerate(cs))
    got = {}
    for line in run("dax", f"EVALUATE UNION (\n{rows}\n)").strip().splitlines()[1:]:
        i, v = line.split("\t")
        got[int(i)] = float(v) if v else None
    bad = 0
    for i, (name, _, want) in enumerate(cs):
        v = got.get(i)
        tol = 0.01 if abs(want) > 10 else 1e-9
        ok = v is not None and abs(v - want) <= tol
        bad += not ok
        print(f"{'OK ' if ok else 'NG '} {name}: Power BI {v}  答案 {want}")
    # 列層級安全性：用角色的身分查，要等於不套角色、只篩那個區域的數字
    q = ("EVALUATE ROW ( \"f\", CALCULATE ( [營業收入淨額], '財務期間'[會計年度] = \"FY2013\", DimScenario[情境] = \"實際\" {f} ),"
         " \"s\", CALCULATE ( [銷售額], DimDate[CalendarYear] = 2013 {s} ) )")
    n_rls = 0
    for role in ["北美", "歐洲", "亞太"]:
        want = run("dax", q.format(f=f', DimOrganization[區域] = "{role}"', s=f', DimSalesTerritory[區域] = "{role}"'))
        got_r = run("dax", q.format(f="", s=""), role)
        for label, w, g in zip(["FY2013 營業收入淨額", "2013 銷售額"], want.strip().splitlines()[1].split("\t"),
                               got_r.strip().splitlines()[1].split("\t")):
            ok = abs(float(w) - float(g)) <= 0.01
            bad += not ok
            n_rls += 1
            print(f"{'OK ' if ok else 'NG '} 角色「{role}」{label}: 套角色 {g}  只篩區域 {w}")
    # 區域角色看不到配額（業務員常跨區接單，套區域篩選算出來的達成率是錯的）：配額加總要是 0
    for role in ["北美", "歐洲", "亞太"]:
        got_q = run("dax", "EVALUATE ROW ( \"q\", [配額] + 0 )", role).strip().splitlines()[1]
        ok = float(got_q) == 0
        bad += not ok
        n_rls += 1
        print(f"{'OK ' if ok else 'NG '} 角色「{role}」看不到配額: 配額合計 {got_q}")
    total = len(cs) + n_rls
    print(f"\n{total} 項，{total - bad} 項一致，{bad} 項不一致")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
