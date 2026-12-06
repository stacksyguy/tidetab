@echo off
setlocal
cd /d "%~dp0"
echo TideTab Windows Setup
call :detect
if /I "%~1"=="--detect" exit /b %errorlevel%
if not errorlevel 1 goto setup
echo Compatible 64-bit Python 3.12 was not found.
if /I "%~1"=="--wizard" goto approved
choice /C YN /N /M "Install Python 3.12 using WinGet? [Y/N] "
if errorlevel 2 goto cancelled
:approved
where winget.exe >nul 2>&1
if errorlevel 1 goto manual
winget install --id Python.Python.3.12 --exact --source winget --architecture x64 --scope user --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto manual
call :detect
if errorlevel 1 goto manual
:setup
%PY% -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements-windows.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -c "from PyQt6.QtWebEngineWidgets import QWebEngineView; from keyring.backends.Windows import WinVaultKeyring"
if errorlevel 1 goto fail
echo Setup complete. Run start-windows.bat.
if /I not "%~1"=="--wizard" pause
exit /b 0
:detect
set "PY=py -3.12"
%PY% -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 exit /b 0
set PY="%LocalAppData%\Programs\Python\Python312\python.exe"
%PY% -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 exit /b 0
set "PY="
for /f "delims=" %%P in ('where python.exe 2^>nul ^| findstr /I /V /L "\WindowsApps\"') do if not defined PY set PY="%%P"
if not defined PY exit /b 1
%PY% -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" >nul 2>&1
exit /b %errorlevel%
:manual
echo Automatic installation or detection failed.
echo Install 64-bit Python 3.12 from https://www.python.org/downloads/ or reopen setup after installation.
if /I not "%~1"=="--wizard" pause
exit /b 1
:cancelled
echo Setup cancelled. No Python installation requested.
if /I not "%~1"=="--wizard" pause
exit /b 1
:fail
echo Dependency setup failed. Review the error above and retry.
if /I not "%~1"=="--wizard" pause
exit /b 1
