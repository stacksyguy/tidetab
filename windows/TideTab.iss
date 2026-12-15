[Setup]
AppId=TideTab.Dev.SourceKit
AppName=TideTab
AppVersion=0.52.0-dev.12
DefaultDirName={localappdata}\Programs\TideTab
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupLogging=yes
OutputBaseFilename=TideTab-Setup
SetupIconFile=assets\tidetab.ico
Compression=lzma2
SolidCompression=yes
Uninstallable=no
[Files]
Source: "*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "requirements-windows.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "install-windows.ps1"; DestDir: "{app}"; Flags: ignoreversion
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional options:"
Name: "optionalfonts"; Description: "Install optional interface and accessibility fonts (internet required)"; GroupDescription: "Additional options:"; Flags: unchecked
[Code]
procedure FailInstall(MessageText: String);
begin
  Log('TideTab ERROR: ' + MessageText);
  SuppressibleMsgBox(MessageText, mbError, MB_OK, IDOK);
  Abort;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  AppDir, ScriptPath, Marker, Params, LogPath, PowerShellPath: String;
begin
  if CurStep <> ssPostInstall then Exit;
  AppDir := ExpandConstant('{app}');
  ScriptPath := AppDir + '\install-windows.ps1';
  Marker := ExpandConstant('{tmp}\tidetab-verified.txt');
  LogPath := ExpandConstant('{localappdata}\TideTab\logs\install.log');
  PowerShellPath := ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe');
  Log('TideTab: starting dependency installation');
  if not FileExists(ScriptPath) then FailInstall('Missing installation script: ' + ScriptPath);
  if not FileExists(PowerShellPath) then FailInstall('Windows PowerShell not found: ' + PowerShellPath);
  Params := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + ScriptPath + '" -SuccessMarker "' + Marker + '"';
  if WizardIsTaskSelected('desktopicon') then Params := Params + ' -DesktopShortcut';
  if WizardIsTaskSelected('optionalfonts') then Params := Params + ' -OptionalFonts';
  WizardForm.StatusLabel.Caption := 'Installing Python and dependencies...';
  Log('TideTab: executing ' + PowerShellPath + ' ' + Params);
  if not Exec(PowerShellPath, Params, AppDir, SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) then
    FailInstall('Could not start PowerShell: ' + SysErrorMessage(ResultCode));
  Log('TideTab: PowerShell exit code ' + IntToStr(ResultCode));
  if ResultCode <> 0 then FailInstall('TideTab setup failed (exit ' + IntToStr(ResultCode) + '). Log: ' + LogPath);
  if not FileExists(Marker) then FailInstall('PowerShell did not confirm installation. Log: ' + LogPath);
  if not FileExists(AppDir + '\.venv\Scripts\pythonw.exe') then FailInstall('TideTab Python launcher is missing.');
  if not FileExists(AppDir + '\launch-windows.py') then FailInstall('TideTab application launcher is missing.');
  Log('TideTab: installation verified');
  if FileExists(AppDir + '\font-warning.txt') then
    SuppressibleMsgBox('Some optional fonts could not be installed. See ' + LogPath, mbInformation, MB_OK, IDOK);
end;
