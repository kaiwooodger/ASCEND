[Setup]
AppId={{AE9B2CEF-7F7B-4634-83D9-25C4940A6812}
AppName=ASCEND
AppVersion={#AppVersion}
AppPublisher=ASCEND
AppPublisherURL=https://github.com/kaiwooodger/ASCEND
DefaultDirName={localappdata}\Programs\ASCEND
DefaultGroupName=ASCEND
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
UninstallDisplayIcon={app}\ASCEND.exe
OutputDir={#OutputDirectory}
OutputBaseFilename=ASCEND-{#AppVersion}-Windows-x64-Setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "{#BundleDirectory}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ASCEND"; Filename: "{app}\ASCEND.exe"; WorkingDir: "{userdocs}"

[Run]
Filename: "{app}\ASCEND.exe"; WorkingDir: "{userdocs}"; Description: "Launch ASCEND"; Flags: nowait postinstall skipifsilent
