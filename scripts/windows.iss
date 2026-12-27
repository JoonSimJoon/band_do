[Setup]
AppId=org.banddo.desktop
AppName=band_do
AppVersion=0.1.5
DefaultDirName={localappdata}\Programs\band_do
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\artifacts
OutputBaseFilename=band_do-0.1.5-Windows-x64
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\band_do.exe

[Files]
Source: "..\artifacts\band_do\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"

[Icons]
Name: "{userprograms}\band_do"; Filename: "{app}\band_do.exe"
