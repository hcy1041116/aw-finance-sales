"""文件裡手寫的 DAX 也要能照抄：中文表名要加單引號（'財務期間'[年度序]），沒加在 Power BI 是語法錯誤 Invalid token。

程式產生的 DAX 由 scripts/build_pbip.py 的 daxq() 加引號；docs/ 裡手寫的範例沒有經過它，所以在這裡檢查（2026-12-23 第二次出現同一類錯誤後加的）。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CN_TABLES = ["損益科目", "財務期間", "配額期間", "報表列", "預算橋", "使用者區域"]
# 中文表名前面不是單引號、後面接 [ 或 ) 或 ,：就是沒加引號的表名參照
UNQUOTED = re.compile(r"(?<!['\w\u4e00-\u9fff])(" + "|".join(CN_TABLES) + r")(?=\s*[\[\),])")


def dax_blocks(text: str):
    for m in re.finditer(r"```DAX\n(.*?)```", text, re.S):
        for line in m.group(1).splitlines():
            code = line.split("--")[0]                      # 去掉註解
            code = re.sub(r'"[^"]*"', '""', code)           # 去掉字串常值
            yield line, code


def test_doc_dax_quotes_chinese_tables():
    bad = []
    for path in [ROOT / "docs" / "powerbi.md", *sorted((ROOT / "docs" / "adr").glob("*.md"))]:
        for line, code in dax_blocks(path.read_text(encoding="utf-8")):
            if UNQUOTED.search(code):
                bad.append(f"{path.name}: {line.strip()}")
    assert not bad, "中文表名沒加單引號：\n" + "\n".join(bad)
