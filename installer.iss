; NeoHub for NeonMidi: the Windows installer (Inno Setup, free). Built by GitHub Actions.
; Installs for this user only (no admin prompt), into %LOCALAPPDATA%\Programs\NeoHub.

#ifndef Build
  #define Build "0"
#endif

[Setup]
AppId={{764A747D-AE41-4CE8-8511-789E30E542F9}
AppName=NeoHub
AppVersion=1.{#Build}
AppPublisher=Felix
DefaultDirName={localappdata}\Programs\NeoHub
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=NeoHub-Setup
SetupIconFile=neohub.ico
UninstallDisplayIcon={app}\NeoHub.exe
UninstallDisplayName=NeoHub
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Put NeoHub on the desktop"

[Files]
Source: "dist\NeoHub\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\NeoHub"; Filename: "{app}\NeoHub.exe"
Name: "{autodesktop}\NeoHub"; Filename: "{app}\NeoHub.exe"; Tasks: desktopicon

[Registry]
; "Start with Windows" (the app turns it on or off from Settings); removed with the app
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "NeoHub"; Flags: uninsdeletevalue dontcreatekey

[Run]
; also after a quiet update from inside the app, so it comes back by itself
Filename: "{app}\NeoHub.exe"; Description: "Open NeoHub"; Flags: nowait postinstall
