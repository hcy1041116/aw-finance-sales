#!/usr/bin/env bash
# 開發用：重開 Power BI Desktop 打開 powerbi/AWFinanceSales.pbip，停在指定的頁面，重新整理資料，擷取 Power BI 視窗。
# 用法：scripts/pbi_preview.sh <頁面名稱，例如 pnl> <輸出 png>
# 只會關掉這支腳本上一次開的 Power BI Desktop（PID 記在 .pbi_preview.pid），不碰使用者自己開的 Power BI。
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
page=$1; out=$2
WT=$(powershell.exe -NoProfile -Command '$env:TEMP' | tr -d '\r'); W=$(wslpath "$WT")/awpbi
python3 - "$ROOT" "$page" <<'PY'
import json, sys, pathlib
p = pathlib.Path(sys.argv[1]) / "powerbi/AWFinanceSales.Report/definition/pages/pages.json"
d = json.loads(p.read_text(encoding="utf-8")); d["activePageName"] = sys.argv[2]
p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY
# repo 裡的 DataFolder 是範例路徑（build_pbip.py），開之前暫時換成這台電腦 pbi/ 的路徑；腳本結束（包括出錯）就換回來
EXPR="$ROOT/powerbi/AWFinanceSales.SemanticModel/definition/expressions.tmdl"
swap() {  # swap <從> <換成>：只換 DataFolder 那一行的值
  python3 - "$EXPR" "$1" "$2" <<'PY'
import sys, pathlib
p, a, b = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
s = p.read_text(encoding="utf-8")
old = f'expression DataFolder = "{a}"'
assert s.count(old) == 1, f"expressions.tmdl 裡找不到 DataFolder = {a}"
p.write_text(s.replace(old, f'expression DataFolder = "{b}"'), encoding="utf-8")
PY
}
EXAMPLE='C:\path\to\aw-finance-sales\pbi\'
LOCAL="$(wslpath -w "$ROOT/pbi")\\"
swap "$EXAMPLE" "$LOCAL"
trap 'swap "$LOCAL" "$EXAMPLE"' EXIT
PIDFILE="$ROOT/.pbi_preview.pid"
if [ -f "$PIDFILE" ]; then
  old=$(cat "$PIDFILE")
  # 只關上一次自己開的那個 PID，而且確認它還是 PBIDesktop
  powershell.exe -NoProfile -Command "Get-Process -Id $old -ErrorAction SilentlyContinue | ? ProcessName -eq 'PBIDesktop' | Stop-Process -Force" >/dev/null 2>&1 || true
  sleep 4
fi
before=$(powershell.exe -NoProfile -Command "(Get-Process PBIDesktop -ErrorAction SilentlyContinue).Id -join ','" | tr -d '\r')
powershell.exe -NoProfile -Command "Start-Process '$(wslpath -w "$ROOT/powerbi/AWFinanceSales.pbip")'"
new=""
for i in $(seq 1 40); do
  sleep 5
  # 新出現、標題是這個專案的 PBIDesktop，就是這次開的
  new=$(powershell.exe -NoProfile -Command "\$b='$before'.Split(','); (Get-Process PBIDesktop -ErrorAction SilentlyContinue | ? { \$b -notcontains [string]\$_.Id -and \$_.MainWindowTitle -like 'AWFinanceSales*' } | Select -First 1).Id" | tr -d '\r')
  [ -n "$new" ] && break
done
[ -n "$new" ] || { echo "找不到這次開的 Power BI 視窗"; exit 1; }
echo "$new" > "$PIDFILE"
sleep 20
ROOT="$ROOT" uv run --project "$ROOT" python - <<'PY'
import os, sys; sys.path.insert(0, os.path.join(os.environ["ROOT"], "scripts"))
from check_powerbi import run
print(run("tmsl", '{"refresh":{"type":"full","objects":[{"database":"__DB__"}]}}').strip())
PY
sleep 8
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$ROOT/scripts/pbi_winshot.ps1")" "$WT\\awpbi\\shot.png" "$new" | tr -d '\r'
cp "$W/shot.png" "$out"
