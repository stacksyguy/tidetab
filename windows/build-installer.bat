@echo off
setlocal EnableExtensions
cd /d "%~dp0"
rem Optional explicit compiler path as first argument.
set "ISCC=%~1"
if defined ISCC goto check
for %%V in (7 6) do (
 for %%D in ("%ProgramFiles%" "%ProgramFiles(x86)%" "%LocalAppData%\Programs") do (
  if exist "%%~D\Inno Setup %%V\ISCC.exe" (
   set "ISCC=%%~D\Inno Setup %%V\ISCC.exe"
   goto check
  )
 )
)
for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do (
 set "ISCC=%%I"
 goto check
)
:check
if not exist "%ISCC%" (
 echo Inno Setup compiler not found. Install Inno Setup 7.
 echo Alternatively open TideTab.iss in the Inno Setup IDE and press F9.
 echo Or run this script with the full path to ISCC.exe as its argument.
 pause
 exit /b 1
)
echo Using "%ISCC%"
"%ISCC%" "TideTab.iss"
if errorlevel 1 (
 echo Compilation failed. See compiler output above.
 pause
 exit /b 1
)
echo Installer: output\TideTab-Setup.exe
pause
exit /b 0
