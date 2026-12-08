param([switch]$DesktopShortcut, [switch]$OptionalFonts, [string]$SuccessMarker)
$ErrorActionPreference = 'Stop'
$App = Join-Path $env:LOCALAPPDATA 'Programs\TideTab'
$Data = Join-Path $env:LOCALAPPDATA 'TideTab'
$LogDir = Join-Path $Data 'logs'
New-Item -ItemType Directory -Force $LogDir | Out-Null
$Log = Join-Path $LogDir 'install.log'
$Started = $false
$Result = 1
function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed with exit code $LASTEXITCODE" }
}
function Test-Python([string]$Exe) {
    if (!(Test-Path -LiteralPath $Exe -PathType Leaf)) { return $false }
    try {
        & $Exe -c 'import sys,struct; sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize(chr(80))==8 else 1)' 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}
try {
    Start-Transcript -Path $Log -Force | Out-Null
    $Started = $true
    if (![Environment]::Is64BitOperatingSystem) { throw 'TideTab requires 64-bit Windows.' }
    Write-Host 'Preparing TideTab application files...'
    New-Item -ItemType Directory -Force $App | Out-Null
    if ([IO.Path]::GetFullPath($PSScriptRoot).TrimEnd('\') -ne [IO.Path]::GetFullPath($App).TrimEnd('\')) {
        Copy-Item "$PSScriptRoot\*.py", "$PSScriptRoot\requirements-windows.txt", "$PSScriptRoot\install-windows.ps1" -Destination $App -Force
        Copy-Item "$PSScriptRoot\assets" -Destination $App -Recurse -Force
    }
    Set-Location $App
    $Venv = Join-Path $App '.venv'
    $Python = Join-Path $Venv 'Scripts\python.exe'
    if (!(Test-Python $Python)) {
        $Runtime = Join-Path $App 'runtime\Python312'
        $Base = Join-Path $Runtime 'python.exe'
        if (!(Test-Python $Base)) {
            $Launcher = Get-Command py.exe -ErrorAction SilentlyContinue
            if ($Launcher) {
                try {
                    $Candidate = & $Launcher.Source -3.12 -c 'import sys; print(sys.executable)' 2>$null
                    if ($LASTEXITCODE -eq 0 -and $Candidate -and (Test-Python ([string]$Candidate))) { $Base = [string]$Candidate }
                } catch { Write-Host 'No usable Python launcher installation found.' }
            }
        }
        if (!(Test-Python $Base)) {
            foreach ($Key in @('HKCU:\Software\Python\PythonCore\3.12\InstallPath','HKLM:\Software\Python\PythonCore\3.12\InstallPath')) {
                $Entry = Get-ItemProperty -LiteralPath $Key -ErrorAction SilentlyContinue
                if ($Entry -and $Entry.ExecutablePath -and (Test-Python $Entry.ExecutablePath)) { $Base = $Entry.ExecutablePath; break }
            }
        }
        if (!(Test-Python $Base)) {
            Write-Host 'Downloading official Python 3.12.10 (64-bit)...'
            $Temp = Join-Path ([IO.Path]::GetTempPath()) ('TideTab-Python-' + [Guid]::NewGuid().ToString() + '.exe')
            try {
                [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
                Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile $Temp
                $Signature = Get-AuthenticodeSignature -FilePath $Temp
                if ($Signature.Status -ne 'Valid' -or $Signature.SignerCertificate.Subject -notmatch 'Python Software Foundation') { throw 'Python installer signature is not trusted. Installation stopped.' }
                $InstallerArgs = '/quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0 Include_pip=1 Include_doc=0 Include_tcltk=0 Shortcuts=0 AssociateFiles=0 TargetDir="' + $Runtime + '"'
                $Process = Start-Process -FilePath $Temp -ArgumentList $InstallerArgs -Wait -PassThru
                if ($Process.ExitCode -ne 0) { throw "Python setup failed (exit $($Process.ExitCode))." }
            } finally { Remove-Item -LiteralPath $Temp -Force -ErrorAction SilentlyContinue }
            $Base = Join-Path $Runtime 'python.exe'
            if (!(Test-Python $Base)) {
                foreach ($Key in @('HKCU:\Software\Python\PythonCore\3.12\InstallPath','HKLM:\Software\Python\PythonCore\3.12\InstallPath')) {
                    $Entry = Get-ItemProperty -LiteralPath $Key -ErrorAction SilentlyContinue
                    if ($Entry -and $Entry.ExecutablePath -and (Test-Python $Entry.ExecutablePath)) { $Base = $Entry.ExecutablePath; break }
                }
            }
            if (!(Test-Python $Base)) { throw 'Python installation finished but a usable 64-bit Python 3.12 was not found.' }
        }
        Write-Host 'Creating TideTab virtual environment...'
        if (Test-Path $Venv) { Remove-Item -LiteralPath $Venv -Recurse -Force }
        Invoke-Checked $Base @('-m','venv',$Venv)
    }
    if (!(Test-Python $Python)) { throw 'Virtual environment verification failed.' }
    Write-Host 'Installing browser dependencies...'
    Invoke-Checked $Python @('-m','pip','install','--disable-pip-version-check','-r',(Join-Path $App 'requirements-windows.txt'))
    Invoke-Checked $Python @('-m','pip','check')
    Invoke-Checked $Python @('-c','import PyQt6.QtCore, PyQt6.QtWidgets, PyQt6.QtWebEngineWidgets, keyring, cryptography')
    $FontWarning = Join-Path $PSScriptRoot 'font-warning.txt'
    Remove-Item -LiteralPath $FontWarning -Force -ErrorAction SilentlyContinue
    if ($OptionalFonts) {
        Write-Host 'Installing optional TideTab fonts...'
        $FontErrors = @()
        foreach ($Script in @('install-fonts.py','verify-fonts.py')) {
            try { Invoke-Checked $Python @((Join-Path $App $Script)) }
            catch { $FontErrors += $_.Exception.Message; Write-Warning $_.Exception.Message }
        }
        if ($FontErrors.Count -gt 0) {
            Write-Warning 'Some optional fonts could not be installed. TideTab can still run.'
            Set-Content -LiteralPath $FontWarning -Value ($FontErrors -join [Environment]::NewLine) -Encoding UTF8
        }
    } else { Write-Host 'Optional fonts skipped.' }
    $PythonW = Join-Path $Venv 'Scripts\pythonw.exe'
    $Launch = Join-Path $App 'launch-windows.py'
    foreach ($File in @($PythonW,$Launch,(Join-Path $App 'main.py'),(Join-Path $App 'assets\tidetab.ico'))) {
        if (!(Test-Path -LiteralPath $File -PathType Leaf)) { throw "Missing application file: $File" }
    }
    Write-Host 'Creating selected shortcuts...'
    $Shell = New-Object -ComObject WScript.Shell
    $Folders = @([Environment]::GetFolderPath('Programs'))
    if ($DesktopShortcut) { $Folders += [Environment]::GetFolderPath('DesktopDirectory') }
    foreach ($Folder in $Folders) {
        if (!$Folder) { throw 'Windows shortcut folder not found.' }
        New-Item -ItemType Directory -Force $Folder | Out-Null
        $Link = Join-Path $Folder 'TideTab.lnk'
        $Shortcut = $Shell.CreateShortcut($Link)
        $Shortcut.TargetPath = $PythonW
        $Shortcut.Arguments = '"' + $Launch + '"'
        $Shortcut.WorkingDirectory = $App
        $Shortcut.IconLocation = (Join-Path $App 'assets\tidetab.ico') + ',0'
        $Shortcut.Save()
        if (!(Test-Path -LiteralPath $Link -PathType Leaf)) { throw "Shortcut not created: $Link" }
        if ($Shell.CreateShortcut($Link).TargetPath -ne $PythonW) { throw "Shortcut verification failed: $Link" }
    }
    Write-Host "TideTab installation verified at $App"
    if ($SuccessMarker) { Set-Content -LiteralPath $SuccessMarker -Value "verified" -Encoding ASCII -ErrorAction Stop }
    $Result = 0
} catch {
    Write-Host ('INSTALLATION FAILED: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host ($_ | Out-String)
    Write-Host $_.ScriptStackTrace
    Write-Host "Log: $Log"
} finally {
    if ($Started) { Stop-Transcript | Out-Null }
}
exit $Result
