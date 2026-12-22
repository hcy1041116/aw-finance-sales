"""讀 AdventureWorksDW 官方範例的 CSV（以 | 分隔、沒有表頭、UTF-8），欄名取自 data/instawdbdw.sql。"""
import re
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"
if not (DATA_DIR / "instawdbdw.sql").exists():
    raise SystemExit("找不到 data/instawdbdw.sql，請先執行 uv run fetch_data.py 下載官方資料")
SQL = (DATA_DIR / "instawdbdw.sql").read_text(encoding="utf-8-sig")
# 名稱以這些字結尾的欄位是數字（鍵值、金額、數量、年、季），其他欄位維持文字
NUMERIC_SUFFIXES = ("Key", "Amount", "Quantity", "Cost", "Price", "Quota", "Year", "Quarter", "Pct", "Amt", "Freight",
                    "Number")


def columns(table: str) -> list[str]:
    """從建表 SQL 的 CREATE TABLE [dbo].[表名](...) 取出欄名，順序和 CSV 的欄位順序一樣。"""
    m = re.search(r"CREATE TABLE \[dbo\]\.\[" + table + r"\]\((.*?)\n\) ON", SQL, re.S)
    return re.findall(r"\n\s*\[(\w+)\]", m.group(1))


def to_number(s: pd.Series) -> pd.Series:
    """名稱是數字欄位、而且每個非空的值都轉得成數字，才轉成數字；有一個轉不過就整欄維持文字。空字串變成 NaN。"""
    if not s.name.endswith(NUMERIC_SUFFIXES):
        return s
    converted = pd.to_numeric(s, errors="coerce")       # 轉不過的變成 NaN
    if converted.notna().sum() != s.ne("").sum():         # NaN 比原本的空字串多：有值轉不過
        return s
    return converted


def load(table: str, usecols: list[str] | None = None) -> pd.DataFrame:
    cols = columns(table)
    text = (DATA_DIR / f"{table}.csv").read_bytes().decode("utf-8-sig")
    # DimProduct.csv 每行是 \r\n 結尾，只用 \n 切的話，最後一欄會多一個 \r（"Current\r"）
    lines = text.replace("\r\n", "\n").split("\n")
    rows = [line.split("|") for line in lines if line.strip()]
    bad = [r for r in rows if len(r) != len(cols)]
    if bad:
        raise ValueError(f"{table}: {len(bad)} 列欄位數不是 {len(cols)}")
    df = pd.DataFrame(rows, columns=cols)
    if usecols:
        df = df[usecols]
    return df.apply(to_number)
