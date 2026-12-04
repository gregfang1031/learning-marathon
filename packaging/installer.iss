; Inno Setup script for the Windows installer. Run it through packaging/build.ps1, which
; passes the version from pyproject.toml as AppVersion.
;
; The installer is per user: it needs no administrator approval and installs to
; AppData\Local\Programs\Learning Marathon. The learner's data in
; AppData\Local\Learning Marathon is never touched, by install or uninstall.

#ifndef AppVersion
  #error Pass the version: ISCC /DAppVersion=0.1.0 installer.iss
#endif

#define AppName "Learning Marathon"
#define AppExe "Learning Marathon.exe"

[Setup]
; Identifies the app across versions, so a newer installer replaces the older copy.
; Never change it.
AppId={{162840C8-2A2B-4C45-80BB-E033074CBCE2}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Learning Marathon
AppPublisherURL=https://github.com/gregfang1031/learning-marathon
AppSupportURL=https://github.com/gregfang1031/learning-marathon/issues
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=LearningMarathon-Setup-{#AppVersion}
SetupIconFile=..\build\icon\learning-marathon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\build\pyinstaller-dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
