; Inno Setup script for scriptorio-qt.
; Input:  dist\scriptorio-qt\   (the directory that PyInstaller makes)
; Output: dist\scriptorio-qt-<version>-setup.exe
; The workflow gives the version: ISCC /DMyAppVersion=1.2.3 scriptorio-qt.iss

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#define MyAppName "scriptorio-qt"
#define MyAppExe "scriptorio-qt.exe"
#define MyAppUrl "https://github.com/kk1000kk/scriptorio-qt"

[Setup]
; Do not change AppId. Windows uses it to find the installed version for an update.
AppId={{76A3D04E-504E-4532-A0FE-E22D5DF6ED5F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisherURL={#MyAppUrl}
AppSupportURL={#MyAppUrl}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=..\..\LICENSE
; The default is an installation for the current user, which needs no administrator password.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename={#MyAppName}-{#MyAppVersion}-setup
; The icon of setup.exe. The path is relative to this script.
SetupIconFile=scriptorio-qt.ico
UninstallDisplayIcon={app}\{#MyAppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\{#MyAppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; Flags: nowait postinstall skipifsilent
