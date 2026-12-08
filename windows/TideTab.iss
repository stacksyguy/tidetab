[Setup]
AppId=TideTab.Dev.SourceKit
AppName=TideTab
AppVersion=0.51.1-dev.4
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
Source: "*.py"; Flags: dontcopy noencryption
Source: "assets\*"; Flags: dontcopy noencryption
Source: "requirements-windows.txt"; Flags: dontcopy noencryption
Source: "install-windows.ps1"; Flags: dontcopy noencryption
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional options:"
Name: "optionalfonts"; Description: "Install optional interface and accessibility fonts (internet required)"; GroupDescription: "Additional options:"; Flags: unchecked
[Code]
var
  PayloadReady: Boolean;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
  LogPath, TempDir, Params: String;
begin
  Result := '';
  TempDir := ExpandConstant('{tmp}');
  LogPath := ExpandConstant('{localappdata}\TideTab\logs\install.log');
  try
    if not PayloadReady then
    begin
      ExtractTemporaryFiles('{tmp}\*');
      if not ForceDirectories(TempDir + '\assets') then
        RaiseException('Could not create temporary asset directory.');
      if not RenameFile(TempDir + '\tidetab-app.png', TempDir + '\assets\tidetab-app.png') then
        RaiseException('Could not prepare tidetab-app.png.');
      if not RenameFile(TempDir + '\tidetab-menu.png', TempDir + '\assets\tidetab-menu.png') then
        RaiseException('Could not prepare tidetab-menu.png.');
      if not RenameFile(TempDir + '\tidetab-original.png', TempDir + '\assets\tidetab-original.png') then
        RaiseException('Could not prepare tidetab-original.png.');
      if not RenameFile(TempDir + '\tidetab.ico', TempDir + '\assets\tidetab.ico') then
        RaiseException('Could not prepare tidetab.ico.');
      PayloadReady := True;
    end;
    WizardForm.PreparingLabel.Caption := 'Installing Python and dependencies. Internet required...';
    Params := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + TempDir + '\install-windows.ps1"';
    if WizardIsTaskSelected('desktopicon') then Params := Params + ' -DesktopShortcut';
    if WizardIsTaskSelected('optionalfonts') then Params := Params + ' -OptionalFonts';
    if not ExecAndLogOutput(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      Params,
      TempDir, SW_HIDE, ewWaitUntilTerminated, ResultCode, nil) then
      Result := 'Could not start TideTab installation. ' + SysErrorMessage(ResultCode)
    else if ResultCode <> 0 then
      Result := 'TideTab installation failed (exit ' + IntToStr(ResultCode) + '). See ' + LogPath
    else if FileExists(TempDir + '\font-warning.txt') then
    begin
      Log('Some optional fonts failed; see ' + LogPath);
      if not WizardSilent then
        MsgBox('TideTab is installed, but some optional fonts could not be installed. See ' + LogPath, mbInformation, MB_OK);
    end;
  except
    Result := GetExceptionMessage;
  end;
end;
