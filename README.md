# AdventureWorks 財務與銷售儀表板

## 專案概覽

| | |
|---|---|
| **目標** | 以財務與銷售資料建立管理報表：損益表、預算達成、銷售分析、業務配額達成率 |
| **資料** | 微軟官方範例資料倉儲 [AdventureWorksDW](https://github.com/microsoft/sql-server-samples/tree/master/samples/databases/adventure-works)（MIT 授權）：財務事實表 39,409 筆、網路與經銷銷售 121,253 筆、業務配額 163 筆 |
| **方法** | Python 整理資料並與原始資料對帳；星型模型；在 Power BI 以 Power Query 換算匯率、合併事實表，以 DAX 計算父子科目樹、會計年度年增率、預算比較與配額達成率 |
| **成果** | 4 頁 Power BI 報表（[`AWFinanceSales.pbix`](powerbi/AWFinanceSales.pbix) 下載後用 Power BI Desktop 打開就能看）：損益表、預算達成、銷售分析、業務配額。報表裡的 DAX 量值和另一份程式算出來的答案比對，加上圖表加總和列層級安全性的檢查，129 項全部一致（答案的來源見〈驗證〉） |

![損益表](docs/screenshots/powerbi-pnl.png)

---

## 主要發現

### 損益（FY2013 對比 FY2012）

- 營業收入淨額 $39.96M，成長 26.6%；營業費用 $17.43M，成長 32.8%，費用成長快於營收。
- 澳洲從 FY2013 才有財務資料。扣掉澳洲，營業收入淨額成長 20.9%、營業費用成長 25.8%，費用仍然成長得比較快。
- 營業利益率由 28.3% 降至 25.0%，毛利率由 69.9% 降至 68.6%。
- 營業費用中人事費用占 $13.84M，約為營業費用的八成。

### 預算（FY2011，美國五區與加拿大）

- 營業收入淨額達成預算的 90.4%，營業費用則為預算的 108.8%，營業利益僅達成 74.1%。
- 6 個組織的營業利益都低於預算，加拿大的差距最大，少了 $625K。

### 銷售（2013 年對比 2012 年）

- 銷售額 $49.93M，成長 46.7%。網路通路成長 179.9%，經銷通路成長 19.1%。
- 經銷訂單一個月一批，日期被整批往前位移過，日曆年 2013 只有 11 批（2012 年 12 批），所以 19.1% 是 11 批比 12 批。兩年都只比 1–11 月的話，經銷通路成長 31.5%，全部通路成長 56.3%。
- 網路通路的銷售毛利率為 41.4%，經銷通路為 -1.5%。銷售毛利是銷售額減產品成本（TotalProductCost），計算口徑和損益表的毛利不同。經銷的低毛利是範例資料本身的樣子：經銷有 35.9% 的明細列售價低於產品成本（標準成本對上折扣後的售價），毛利率 2011 年 0.2%、2012 年 3.2%、2013 年 -1.5%。

### 業務配額（2013 配額年度）

- 整體達成率 83.8%，17 位業務員都沒有達成配額；最高 David Campbell 95.9%，最低 Rachel Valdez 78.3%。
- 2011 Q1 到 2013 Q4 共 12 期，每一期的整體達成率都在 79.6%–89.1%：配額一直訂得比實際高。

![預算達成](docs/screenshots/powerbi-budget.png)

---

## Power BI 報表

**只想看報表**：下載 [`powerbi/AWFinanceSales.pbix`](powerbi/AWFinanceSales.pbix)，用 Power BI Desktop 打開。資料已經在檔案裡，不用跑程式，也不用重新整理（按「重新整理」會找不到資料檔，要先照下面的步驟產生 CSV、改 `DataFolder`）。

**想看或修改模型和版面**：`powerbi/AWFinanceSales.pbip` 是同一份報表的 Power BI 專案（PBIP）：語意模型用 TMDL、報表用 PBIR，都是文字檔，可以在 Git 裡看每次改了什麼。專案不含資料，打開方式：

1. `uv run fetch_data.py`、`uv run pbi_export.py`，產生 `pbi/` 的 17 個 CSV。
2. 用 Power BI Desktop 打開 `powerbi/AWFinanceSales.pbip`。
3. 常用 → 轉換資料 → 編輯參數，把 `DataFolder` 從範例路徑 `C:\path\to\aw-finance-sales\pbi\` 改成自己電腦上 `pbi/` 資料夾的完整路徑（結尾加 `\`）。
4. 按「重新整理」。第一次會問隱私等級，選「組織」（Organizational）。

報表的設計參考 Tableau Exchange 的損益表範本和微軟官方範例報表 Corporate Spend：金額用黑字；差異照財務報表的慣例換算成對利潤的影響，正數有利、括號不利；差異的數字和長條用藍色表示有利、橘色表示不利（[ADR-0011](docs/adr/0011-variance-colors-blue-orange.md)）。預算達成頁用預算橋說明營業利益少在哪裡（[ADR-0012](docs/adr/0012-budget-bridge-stacked-column.md)）。

| 銷售分析 | 業務配額 |
|---|---|
| ![銷售分析](docs/screenshots/powerbi-sales.png) | ![業務配額](docs/screenshots/powerbi-quota.png) |

---

## 專案架構

```
fetch_data.py ─► data/（官方 CSV，以 SHA-256 確認版本）
                   │
                   ├─► aw_export.py ─► out/*.json ─► 對照用的儀表板（Claude 製作）
                   │
                   └─► pbi_export.py ─► pbi/*.csv ─► Power BI（Power Query + 星型模型 + DAX）
                                                     │
check_pbi_model.py：以 pandas 照 DAX 公式重算 ◄───────┤，和答案（checks/）比對
scripts/check_powerbi.py：問開著的 Power BI Desktop ◄──┘，和答案（checks/）比對
```

| 檔案 | 說明 |
|---|---|
| `fetch_data.py` | 下載官方 16 張表與建表 SQL，並檢查 SHA-256 |
| `load.py` | 讀取官方 CSV（`\|` 分隔、無表頭），欄名取自建表 SQL |
| `aw_export.py` | 產生儀表板用的彙總檔：科目樹、財務（美元）、銷售、配額、資料檢核 |
| `pbi_export.py` | 產生 Power BI 用的 CSV：補表頭、加中文標籤，並產生「財務期間」「損益科目」「配額期間」三張維度表 |
| `check_pbi_model.py` | 照 `docs/powerbi.md` 的 Power Query 步驟與 DAX 量值，以 pandas 重算 57 個數字並和答案比對（23 個來自儀表板頁面，34 個配額數字來自 `aw_export.quota()`） |
| `checks/page_values_*.json` | 比對的答案：從儀表板頁面讀出的數字（預設篩選、FY2012 北美）；業務配額的數字改由 `aw_export.quota()` 重算（ADR-0014） |
| `docs/powerbi.md` | Power BI 建置文件：Power Query、模型、DAX、頁面、RLS、發布 |
| `powerbi/` | Power BI 專案（`.pbip`）：語意模型（TMDL）和 4 頁報表（PBIR）。資料快取不進 repo，打開後按「重新整理」。`AWFinanceSales.pbix` 是從這個專案另存的，含資料；專案改了要重新另存 |
| `scripts/build_pbip.py`、`scripts/pbip_pages.py` | 照 `docs/powerbi.md` 產生 `powerbi/`：模型、DAX、主題和 4 頁的版面 |
| `scripts/check_powerbi.py` | 連到開著的 Power BI Desktop，用模型裡的 DAX 量值和答案比對，並檢查加總和列層級安全性，共 129 項。要在 WSL 執行，Windows 端用 Microsoft Store 版的 Power BI Desktop |
| `tests/` | 對帳測試：筆數、金額合計、損益恆等式、預算範圍、維度鍵完整性 |

---

## 本機執行

```bash
uv sync
uv run fetch_data.py         # 下載官方資料到 data/（約 50 MB）
uv run aw_export.py          # 產生 out/*.json
uv run pbi_export.py         # 產生 pbi/*.csv，給 Power BI 讀
uv run check_pbi_model.py    # 用 pandas 重算 Power BI 的量值邏輯，和答案比對
uv run pytest -q             # 對帳測試
```

---

## 資料處理決策

- **會計期間**：這個版本的資料日期被整批位移過，財務事實表的日期不在月底（例如 2010-12-29、2011-01-29）。依日期先後把每個月編成期間 P01–P12，每 12 期為一個會計年度（FY2011–FY2013）。每年最後幾筆數量很少的結帳調整，併入當年度的 P12。
- **匯率**：加拿大、法國、德國、澳洲的金額，依 FactCurrencyRate 當天的 AverageRate 換算成美元。AverageRate 代表 1 單位外幣兌換多少美元，例如英鎊約 1.4–1.7、澳幣約 0.5–0.7。所有外幣列都找得到匯率。
- **持股比例**：部分組織的持股比例不到 100%（加拿大 75%、法國 50%、德國 25%、澳洲 50%），本專案未依持股比例調整，各組織都以全額計入。
- **損益科目**：只取「本期淨利」底下的 48 個科目；資產負債表與統計科目（9,563 筆）不納入。每個科目的正負號，是沿著科目樹往上到本期淨利，把每一層的加減號相乘而得。
- **預算比較**：預算只有 FY2011，範圍是美國五區與加拿大，且沒有編列營業外收支與所得稅。因此實際數只取這 6 個組織，並且只比到營業利益。
- **銷售年度**：2010 年只有 12/29–31、2014 年只有 1 月，年度篩選只保留 2011–2013 年。經銷訂單一個月一批，第一批落在 2010-12-29、最後一批是 2013-11-29，日曆年 2013 只有 11 批。
- **配額期間**：配額日期和經銷訂單日期也被整批位移過，配額落在季初的前幾天（例如 20110701、20110929）。用日曆季歸類的話，2011 Q3 會有兩筆配額。因此每一期從這筆配額日期起，到下一筆配額日期的前一天，共 12 期，每期剛好 3 批經銷訂單。配額達成率的分子只計算業務員有配額的那幾期的經銷銷售額。
- **不在列層級四捨五入**：彙總檔保留完整精度，避免加總時累積誤差。

---

## 驗證

- `tests/`：財務事實表的損益與非損益筆數加總等於 39,409；美國組織換匯後的金額等於原始金額；銷售額合計等於兩張銷售事實表的原始合計；每個會計年度都符合「毛利 = 營收 − 成本」「營業利益 = 毛利 − 費用」「淨利 = 營業利益 + 營業外收支 − 所得稅」；所有事實表的日期鍵與產品鍵都對得到維度表。
- Power BI：`powerbi/` 的專案在 Power BI Desktop 重新整理後，用模型裡實際的 DAX 量值和 116 個答案比對，再加上 3 項加總檢查（營業費用圖 6 列合計等於營業費用、預算橋的預算加差異等於實際、各部門的預算差異合計等於營業費用差異），1 項「去年虧損時年增率空白」（德國 FY2013 營業利益由虧轉盈），以及 3 個區域角色的列層級安全性 9 項，129 項全部一致（`scripts/check_powerbi.py`，2026-12-23；`AWFinanceSales.pbix` 於 2026-12-27 直接打開、不重新整理，同樣 129 項一致）。
- `check_pbi_model.py`：Power BI 文件中的量值邏輯（父子科目加總、會計年度去年、預算範圍、SAMEPERIODLASTYEAR、配額期間實際）以 pandas 重算 57 個數字，和答案一致（23 個來自儀表板頁面，34 個配額數字來自 `aw_export.quota()`）。這一層只驗證公式邏輯；DAX 語法由上一條在 Power BI 裡驗證。
- 答案從哪裡來：check_powerbi 的 116 個答案裡，65 個是從對照用的儀表板（Claude 製作，讀 `out/*.json`）頁面讀出來的；業務配額的 51 個在 2026-12-23 改口徑（ADR-0014）時改由 `aw_export.quota()` 重算，因為儀表板還是舊口徑。check_pbi_model 的 57 個裡也有 34 個是這樣。所以配額這部分比的是 Python 和 DAX（或 Python 和 pandas 重算）兩份實作，兩邊共用同一張配額期間表。三份實作一致不代表口徑一定對：配額用日曆季歸類的錯誤，就是三份都一致時，由獨立審查找到的。

---

## 設計決定和紀錄

- [docs/design.md](docs/design.md)：設計文件，架構和資料流的圖、資料模型、指標口徑、驗證方式、已知限制
- [docs/powerbi.md](docs/powerbi.md)：Power BI 建置文件
- [ADR-0001](docs/adr/0001-adventureworksdw-official-csv.md)：資料來源用 AdventureWorksDW 官方 CSV，用 SHA-256 鎖住版本
- [ADR-0002](docs/adr/0002-fiscal-periods-by-date-order.md)：會計期間依財務日期的先後編號，結帳調整併入 P12
- [ADR-0003](docs/adr/0003-convert-to-usd-at-daily-average-rate.md)：外幣金額用當天的平均匯率換成美元
- [ADR-0004](docs/adr/0004-pnl-accounts-and-direction.md)：損益只取本期淨利底下的科目，正負號用「對淨利方向」
- [ADR-0005](docs/adr/0005-no-ownership-adjustment.md)：不依持股比例調整，每個組織都以全額計入
- [ADR-0006](docs/adr/0006-budget-comparison-scope.md)：預算比較只在有預算的範圍裡比
- [ADR-0007](docs/adr/0007-quota-actual-only-in-quota-quarters.md)：配額達成率的分子只算有配額的那幾季（已被 ADR-0014 取代）
- [ADR-0008](docs/adr/0008-sales-years-2011-2013.md)：銷售頁的年度只保留 2011–2013
- [ADR-0009](docs/adr/0009-python-prepares-powerbi-computes.md)：Python 只準備檔案，換算、模型和指標都在 Power BI 做
- [ADR-0010](docs/adr/0010-verify-dax-logic-with-pandas.md)：用 pandas 照 DAX 公式重算，和答案比對
- [ADR-0011](docs/adr/0011-variance-colors-blue-orange.md)：差異用藍色（有利）、橘色（不利）表示，數字和長條直接上色
- [ADR-0012](docs/adr/0012-budget-bridge-stacked-column.md)：預算達成頁用預算橋說明營業利益差在哪裡
- [ADR-0013](docs/adr/0013-opex-top5-and-other.md)：營業費用圖列前 5 大科目，其餘合併成「其他 5 項」
- [ADR-0014](docs/adr/0014-quota-periods-by-date-order.md)：配額期間依配額日期的先後劃分，不用日曆季
- [GLOSSARY.md](GLOSSARY.md)：專案裡的名詞，例如「毛利」和「銷售毛利」、財務和銷售的兩個「區域」
- [LESSONS.md](LESSONS.md)：踩過的坑

---

## 資料授權

資料來自 Microsoft SQL Server Samples（MIT 授權，見 `data/LICENSE-sql-server-samples`）。業務員姓名為範例資料庫中的虛構人物。
