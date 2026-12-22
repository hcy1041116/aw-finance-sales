#!/usr/bin/env bash
# 開發用：關掉 pbi_preview.sh 開的那個 Power BI Desktop（只關 .pbi_preview.pid 記的 PID）
ROOT=$(cd "$(dirname "$0")/.." && pwd); PIDFILE="$ROOT/.pbi_preview.pid"
[ -f "$PIDFILE" ] || exit 0
powershell.exe -NoProfile -Command "Get-Process -Id $(cat "$PIDFILE") -ErrorAction SilentlyContinue | ? ProcessName -eq 'PBIDesktop' | Stop-Process -Force" >/dev/null 2>&1 || true
rm -f "$PIDFILE"; sleep 4
