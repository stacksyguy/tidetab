[Setup]
AppId=TideTab.Dev.SourceKit
AppName=TideTab
AppVersion=0.51.1-dev.1
DefaultDirName={localappdata}\Programs\TideTab
DisableDirPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=TideTab-Setup
SetupIconFile=assets\tidetab.ico
Compression=lzma2
SolidCompression=yes
Uninstallable=no
[Files]
Source: "*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs
Source: "requirements-windows.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "install-windows.ps1"; DestDir: "{app}"; Flags: ignoreversion
[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\install-windows.ps1"""; Flags: waituntilterminated; StatusMsg: "Installing Python dependencies and Start menu shortcut..."
