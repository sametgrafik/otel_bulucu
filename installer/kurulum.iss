; Inno Setup betiği: tek tıkla kurulan Windows yükleyicisi
#define AppAdi "Otel Bulucu AI"
#define AppSurum "1.0.0"

[Setup]
AppId={{B6E2D0F4-6C61-4F6E-9D41-0A7E6C1F2B11}
AppName={#AppAdi}
AppVersion={#AppSurum}
DefaultDirName={autopf}\OtelBuluciAI
DefaultGroupName={#AppAdi}
OutputDir=..\cikti
OutputBaseFilename=OtelBuluciAI_Kurulum
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "masaustu"; Description: "Masaüstüne kısayol oluştur"; Flags: checkedonce

[Files]
Source: "..\dist\OtelBuluciAI\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs
Source: "..\docs\KULLANIM_KILAVUZU.md"; DestDir: "{app}"; Flags: isreadme

[Icons]
Name: "{group}\{#AppAdi}"; Filename: "{app}\OtelBuluciAI.exe"
Name: "{autodesktop}\{#AppAdi}"; Filename: "{app}\OtelBuluciAI.exe"; Tasks: masaustu

[Run]
Filename: "{app}\OtelBuluciAI.exe"; Description: "{#AppAdi} programını başlat"; Flags: nowait postinstall skipifsilent
