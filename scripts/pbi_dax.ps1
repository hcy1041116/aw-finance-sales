# 連到開著的 Power BI Desktop 背後的模型引擎：tmsl 模式執行 TMSL（例如重新整理），dax 模式執行 DAX 查詢、輸出 TSV。
# ADOMD 用戶端從 NuGet 下載到 %TEMP%\awpbi\adomd（Microsoft.AnalysisServices.AdomdClient.retail.amd64），見 scripts/check_powerbi.py。
param([string]$mode, [string]$file, [string]$roleFile = "")
# roleFile：檔案裡是角色名稱（例如 北美）時，用這個角色的身分查詢，驗證列層級安全性（RLS）
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -Path "$env:TEMP\awpbi\adomd\lib\net45\Microsoft.AnalysisServices.AdomdClient.dll"
$ws = Get-ChildItem "$env:USERPROFILE\Microsoft\Power BI Desktop Store App\AnalysisServicesWorkspaces" | Sort LastWriteTime -Desc | Select -First 1
$port = (Get-Content "$($ws.FullName)\Data\msmdsrv.port.txt" -Encoding Unicode).Trim()
$cs = "Data Source=localhost:$port"
if ($roleFile) { $cs += ";Roles=" + [IO.File]::ReadAllText($roleFile, [Text.Encoding]::UTF8).Trim() }
$c = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection $cs
$c.Open()
$db = $c.GetSchemaDataSet("DBSCHEMA_CATALOGS", $null).Tables[0].Rows[0][0]
$c.ChangeDatabase($db)
$text = [IO.File]::ReadAllText($file, [Text.Encoding]::UTF8)
if ($mode -eq "tmsl") { $text = $text.Replace("__DB__", $db) }
$cmd = $c.CreateCommand(); $cmd.CommandTimeout = 1800; $cmd.CommandText = $text
if ($mode -eq "tmsl") { $cmd.ExecuteNonQuery() | Out-Null; "ok db=$db port=$port" }
else {
  $r = $cmd.ExecuteReader()
  $names = 0..($r.FieldCount-1) | % { $r.GetName($_) }; ($names -join "`t")
  while ($r.Read()) { (0..($r.FieldCount-1) | % { $r.GetValue($_) }) -join "`t" }
}
$c.Close()
