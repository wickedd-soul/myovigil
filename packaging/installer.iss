; Inno Setup 6 script for SleepWatch Windows Installer
; Packages the PyInstaller --onedir output (dist\SleepWatch\*) into a single Setup .exe
; Copyright (c) 2026 Amrendra Kumar (wickedd-soul). Licensed under GNU AGPLv3.

#define MyAppBaseName "SleepWatch"
#define MyAppVersion "0.2.0"
#define MyAppDisplayVersion "0.2.0-alpha"
#define MyAppName "SleepWatch v0.2.0-alpha"
#define MyAppPublisher "Amrendra Kumar (wickedd-soul)"
#define MyAppURL "https://github.com/wickedd-soul/sleepwatch"
#define MyAppExeName "SleepWatch.exe"

[Setup]
AppId={{8E9B7F5E-3D89-4F9A-B2E0-9B5147E6A101}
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
OutputBaseFilename=SleepWatch-Setup-{#MyAppDisplayVersion}
SetupIconFile=sleepwatch.ico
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
Source: "..\dist\SleepWatch\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
