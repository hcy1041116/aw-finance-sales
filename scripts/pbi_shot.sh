#!/usr/bin/env bash
# 開發用：在 pbi_preview.sh 開的那個 Power BI 切到指定頁籤（頁面顯示名稱，例如 業務配額），擷取視窗，裁出報表頁面
# 用法：scripts/pbi_shot.sh <頁面顯示名稱> <輸出 png>
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); P=$(cat "$ROOT/.pbi_preview.pid")
WT=$(powershell.exe -NoProfile -Command '$env:TEMP' | tr -d '\r'); W=$(wslpath "$WT")/awpbi
printf '%s' "$1" > "$W/tabname.txt"
timeout 200 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$ROOT/scripts/pbi_tab.ps1")" "$P" "$WT\\awpbi\\tabname.txt" | tr -d '\r'
sleep 8
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$ROOT/scripts/pbi_winshot.ps1")" "$WT\\awpbi\\shot.png" "$P" | tr -d '\r'
cp "$W/shot.png" "$2"
