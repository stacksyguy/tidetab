$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$App = Join-Path $env:LOCALAPPDATA 'Programs\TideTab'
if ($PSScriptRoot -ne $App) {
  New-Item -ItemType Directory -Force $App | Out-Null
  Copy-Item "$PSScriptRoot\*.py", "$PSScriptRoot\requirements-windows.txt" -Destination $App -Force
  Copy-Item "$PSScriptRoot\assets" -Destination $App -Recurse -Force
}
Set-Location $App
if (!(Test-Path '.venv\Scripts\python.exe')) {
  & py -3.12 -m venv .venv
  if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12 with the Windows Python launcher first.' }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements-windows.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
$Shell = New-Object -ComObject WScript.Shell
$Menu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\TideTab.lnk'
$Shortcut = $Shell.CreateShortcut($Menu)
$Shortcut.TargetPath = Join-Path $App '.venv\Scripts\pythonw.exe'
$Shortcut.Arguments = '"' + (Join-Path $App 'main.py') + '"'
$Shortcut.WorkingDirectory = $App
$Shortcut.IconLocation = Join-Path $App 'assets\tidetab.ico'
$Shortcut.Save()
Write-Host "Installed TideTab at $App. Launch from Start."
