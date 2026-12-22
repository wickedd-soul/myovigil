; Inno Setup 6 script for MyoVigil Windows Installer
; Packages the PyInstaller --onedir output (dist\MyoVigil\*) into a single Setup .exe
; Copyright (c) 2026 Amrendra Kumar (wickedd-soul). Licensed under GNU AGPLv3.

#define MyAppBaseName "MyoVigil"
#define MyAppVersion "0.2.0"
#define MyAppDisplayVersion "0.2.0-alpha"
#define MyAppName "MyoVigil v0.2.0-alpha"
#define MyAppPublisher "Amrendra Kumar (wickedd-soul)"
#define MyAppURL "https://github.com/wickedd-soul/myovigil"
#define MyAppExeName "MyoVigil.exe"

[Setup]
AppId={{B4E2D9A1-7C38-4F12-9E5A-2D84C19B7302}
AppName={#MyAppName}
AppVersion={#MyAppDisplayVersion}
AppVerName={#MyAppName}
VersionInfoVersion={#MyAppVersion}.0
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppBaseName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist\installer
OutputBaseFilename=MyoVigil-Setup-{#MyAppDisplayVersion}
SetupIconFile=myovigil.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\MyoVigil\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
