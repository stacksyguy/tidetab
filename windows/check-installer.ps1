$ErrorActionPreference = 'Stop'
$Tokens = $null
$ParseErrors = $null
$Path = Join-Path $PSScriptRoot 'install-windows.ps1'
[System.Management.Automation.Language.Parser]::ParseFile($Path, [ref]$Tokens, [ref]$ParseErrors) | Out-Null
if ($ParseErrors.Count -gt 0) {
    $ParseErrors | Format-List Message, Extent
    exit 1
}
Write-Host 'Installer PowerShell syntax check passed.'
exit 0
