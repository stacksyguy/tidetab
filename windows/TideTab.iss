[Setup]
AppId=TideTab.Dev.SourceKit
AppName=TideTab
AppVersion=0.51.1-dev.2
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
[Code]
var
  PayloadReady: Boolean;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
  LogPath, TempDir: String;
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
    WizardForm.PreparingLabel.Caption := 'Installing Python, dependencies and fonts. Internet required...';
    if not ExecAndLogOutput(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + TempDir + '\install-windows.ps1"',
      TempDir, SW_HIDE, ewWaitUntilTerminated, ResultCode, nil) then
      Result := 'Could not start TideTab installation. ' + SysErrorMessage(ResultCode)
    else if ResultCode <> 0 then
      Result := 'TideTab installation failed (exit ' + IntToStr(ResultCode) + '). See ' + LogPath;
  except
    Result := GetExceptionMessage;
  end;
end;
