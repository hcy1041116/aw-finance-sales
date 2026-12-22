# 開發用：用 UI Automation 選取指定名稱的頁籤，切換報表頁面
# 用法：powershell -File pbi_tab.ps1 <PID> <放頁籤名稱的 UTF-8 檔案>
param([int]$procId, [string]$nameFile)
# 依頁籤名稱切換頁面；名稱放在 UTF-8 檔案裡，避開命令列的中文編碼問題
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$want = (Get-Content -Encoding UTF8 $nameFile -Raw).Trim()
$p = Get-Process -Id $procId
$root = [Windows.Automation.AutomationElement]::FromHandle($p.MainWindowHandle)
$c = New-Object Windows.Automation.AndCondition(
  (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ControlTypeProperty, [Windows.Automation.ControlType]::TabItem)),
  (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::NameProperty, $want)))
for ($try = 0; $try -lt 5; $try++) {
  $t = $root.FindFirst([Windows.Automation.TreeScope]::Descendants, $c)
  if ($t) { try { $t.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Select() } catch { $t.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke() }; "ok"; exit 0 }
  Start-Sleep 2
}
"not found"; exit 1
