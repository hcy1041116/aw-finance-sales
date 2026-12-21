# LESSONS

踩過的坑。每條寫：現象、原因、做法。

第一版的建置過程沒有留下踩坑紀錄。下面是 2026-12-22 在 Power BI Desktop 實測時碰到的。

## 2026-12-22 DAX 的中文表名沒加單引號，語法錯誤

- 現象：`docs/powerbi.md` 的量值寫成 `MAX ( 財務期間[年度序] )`。放進 Power BI 後所有用到「財務期間」「損益科目」「報表列」的量值都壞掉，報表顯示「Something's wrong with one or more fields」；直接執行 DAX 查詢得到 `Invalid token, Line 9, Offset 42, 財`。
- 原因：DAX 的表名只有英文字母、數字、底線時可以不加引號，中文要寫成 `'財務期間'[年度序]`。pandas 版的比對（`check_pbi_model.py`）只驗邏輯、不跑真的 DAX，所以抓不到。Power Query（M）裡的查詢名稱用中文不加引號沒問題，兩種語言規則不同。
- 做法：DAX 裡的中文表名一律加單引號，`docs/powerbi.md` 已改正，`scripts/build_pbip.py` 的 `daxq()` 自動加。用 `scripts/check_powerbi.py` 直接問 Power BI 裡真正的量值，116 項一致。

## 2026-12-22 第一次重新整理卡住：在等隱私等級

- 現象：從外部觸發重新整理，30 分鐘後逾時。Power BI 視窗裡跳出「Privacy levels」對話框，三列 `\\wsl.localhost\ubuntu`。
- 原因：Power BI 合併不同查詢的資料前，要知道資料來源的隱私等級。沒設過就問，問完才會繼續。這個設定存在每台電腦自己的 Power BI 裡，不在專案檔裡。
- 做法：資料夾選「組織」（Organizational），之後同一台電腦不會再問。重新整理只要 5 秒；跑很久沒結束，先看 Power BI 有沒有跳對話框。

## 2026-12-22 PowerShell 腳本有中文註解，參數全部變成空的

- 現象：`scripts/pbi_dax.ps1` 開頭加了兩行中文註解後，`$file` 變成空字串（`Empty path name is not legal`）。
- 原因：Windows PowerShell 5.1 把沒有 BOM 的檔案當成系統預設編碼（繁中 Windows 是 Big5）讀，UTF-8 的中文被解錯，吃掉了換行，`param(...)` 那一行變成註解的一部分（推論：加上 BOM 之後就正常了）。
- 做法：給 PowerShell 5.1 執行的 `.ps1` 存成「UTF-8 with BOM」，或註解只用英文。

