[Setup]
AppId=TideTab.Browser
AppName=TideTab
AppVersion=0.51.0-dev.2
VersionInfoVersion=0.51.0.2
DefaultDirName={localappdata}\Programs\TideTab
DefaultGroupName=TideTab
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=assets\tidetab.ico
UninstallDisplayIcon={app}\assets\tidetab.ico
OutputDir=output
OutputBaseFilename=TideTab-Setup
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked
Name: fonts; Description: "Download optional interface and accessibility fonts"; Flags: unchecked
[Files]
Source: "setup-windows.bat"; Flags: dontcopy
Source: "*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "install-fonts-windows.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "requirements-windows.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "setup-windows.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs
[Icons]
Name: "{group}\TideTab"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\tidetab.ico"
Name: "{autodesktop}\TideTab"; Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\tidetab.ico"; Tasks: desktopicon
[Run]
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; Description: "Launch TideTab"; Flags: postinstall nowait skipifsilent; Check: DependenciesReady
[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv"
[Code]
var Ready: Boolean;
function DependenciesReady: Boolean;
begin Result := Ready; end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
var Code: Integer;
begin
  Result := '';
  ExtractTemporaryFile('setup-windows.bat');
  if not Exec(ExpandConstant('{cmd}'), '/D /C ""' + ExpandConstant('{tmp}\setup-windows.bat') + '" --detect"', ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
  begin
    if MsgBox('64-bit Python 3.12 is required. Install it using WinGet? Internet access is required.', mbConfirmation, MB_YESNO) <> IDYES then
      Result := 'Python installation declined. Install Python 3.12 x64 and retry.'
    else if not Exec(ExpandConstant('{cmd}'), '/D /C winget install --id Python.Python.3.12 --exact --source winget --architecture x64 --scope user --accept-package-agreements --accept-source-agreements', '', SW_SHOW, ewWaitUntilTerminated, Code) or (Code <> 0) then
      Result := 'Python installation failed. Install Python 3.12 x64 and retry.';
  end;
end;
procedure CurStepChanged(CurStep: TSetupStep);
var Code: Integer;
begin
  if CurStep = ssPostInstall then begin
    WizardForm.StatusLabel.Caption := 'Installing Python and browser dependencies. Please wait...';
    Ready := Exec(ExpandConstant('{cmd}'), '/D /C ""' + ExpandConstant('{app}\setup-windows.bat') + '" --wizard"', ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, Code) and (Code = 0);
    if not Ready then begin
      MsgBox('Dependency setup failed. Run setup-windows.bat in the installation folder to retry, or uninstall TideTab.', mbError, MB_OK);
      RaiseException('TideTab dependencies were not installed successfully.');
    end;
    if Ready and WizardIsTaskSelected('fonts') then begin
      WizardForm.StatusLabel.Caption := 'Downloading optional fonts...';
      if not Exec(ExpandConstant('{app}\.venv\Scripts\python.exe'), '-u "' + ExpandConstant('{app}\install-fonts.py') + '"', ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, Code) or (Code <> 0) then
        MsgBox('Some fonts could not be installed. See LocalAppData\TideTab\font-install.log. You can retry using install-fonts-windows.bat in the installation folder.', mbInformation, MB_OK);
    end;
  end;
end;
