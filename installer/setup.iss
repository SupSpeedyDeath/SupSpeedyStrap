#define MyAppName "SupSpeedyStrap"
#define MyAppVersion "3.0.0"
#define MyAppPublisher "SupSpeedy"
#define MyAppExeName "SupSpeedyStrap.exe"

[Setup]
AppId={{8E9A71B4-4F2C-4A8D-9C61-5B9E24F83D10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\release_out
OutputBaseFilename=SupSpeedyStrap_Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "protocolhook"; Description: "Перехватывать запуск с сайта Roblox (roblox-player:)"; GroupDescription: "Интеграция Roblox:"

[Files]
Source: "..\dist\SupSpeedyStrap\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Classes\roblox-player"; ValueType: string; ValueName: ""; ValueData: "URL: Roblox Protocol (SupSpeedyStrap)"; Tasks: protocolhook; Flags: uninsdeletekeyifempty
Root: HKCU; Subkey: "Software\Classes\roblox-player"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""; Tasks: protocolhook
Root: HKCU; Subkey: "Software\Classes\roblox-player\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: protocolhook

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
