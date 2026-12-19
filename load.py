"""讀 AdventureWorksDW 官方範例的 CSV（以 | 分隔、沒有表頭、UTF-8），欄名取自 data/instawdbdw.sql。"""
import io
import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent / "data"
if not (HERE / "instawdbdw.sql").exists():
    raise SystemExit("找不到 data/instawdbdw.sql，請先執行 uv run fetch_data.py 下載官方資料")
SQL = (HERE / "instawdbdw.sql").read_text(encoding="utf-8-sig")


def columns(table: str) -> list[str]:
    m = re.search(r"CREATE TABLE \[dbo\]\.\[" + table + r"\]\((.*?)\n\) ON", SQL, re.S)
    return re.findall(r"\n\s*\[(\w+)\]", m.group(1))


def load(table: str, usecols: list[str] | None = None) -> pd.DataFrame:
    cols = columns(table)
    text = (HERE / f"{table}.csv").read_bytes().decode("utf-8-sig")
    rows = [line.split("|") for line in text.split("\n") if line.strip()]
    bad = [r for r in rows if len(r) != len(cols)]
    if bad:
        raise ValueError(f"{table}: {len(bad)} 列欄位數不是 {len(cols)}")
    df = pd.DataFrame(rows, columns=cols)
    if usecols:
        df = df[usecols]
    return df.apply(lambda s: (pd.to_numeric(s) if pd.to_numeric(s, errors="coerce").notna().sum() == s.ne("").sum() else s) if s.name.endswith(("Key", "Amount", "Quantity", "Cost", "Price", "Quota", "Year", "Quarter", "Pct", "Amt", "Freight", "Number")) else s)
