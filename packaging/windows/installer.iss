; 像素朋友 (Pixel Friends) Windows 安装器 —— Inno Setup 6
; 编译: ISCC.exe packaging\windows\installer.iss  （先 PyInstaller 出 dist\PixelFriends）
#define MyAppName "Pixel Friends"
#define MyAppNameCN "像素朋友"
#define MyAppVersion "0.1.2.1"
#define MyAppPublisher "guohaodong27"
#define MyAppURL "https://github.com/guohaodong27/pixel_friends"

[Setup]
AppId={{7C9E4B2A-3D51-4F8E-9A6B-2F8D5C1E0A47}
AppName={#MyAppName} ({#MyAppNameCN})
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppSupportURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\PixelFriends
DefaultGroupName=Pixel Friends
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=PixelFriends-{#MyAppVersion}-Setup
SetupIconFile=pixel_friends.ico
UninstallDisplayIcon={app}\pf-desktop.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional tasks:"
Name: "autostart"; Description: "Start desktop pet automatically at logon"; GroupDescription: "Additional tasks:"
Name: "addpath"; Description: "Add pf / pf-chat commands to PATH (for terminal use)"; GroupDescription: "Additional tasks:"

[Files]
Source: "..\..\dist\PixelFriends\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppNameCN}"; Filename: "{app}\pf-desktop.exe"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppNameCN}"; Filename: "{app}\pf-desktop.exe"; Tasks: desktopicon
Name: "{userstartup}\PixelFriends"; Filename: "{app}\pf-desktop.exe"; Tasks: autostart

[Registry]
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Tasks: addpath; Check: NeedsAddPath(ExpandConstant('{app}'))

[Run]
Filename: "{app}\pf.exe"; Parameters: "setup"; Description: "Configure LLM now (pf setup wizard)"; Flags: postinstall skipifsilent
Filename: "{app}\pf-desktop.exe"; Description: "Launch desktop pet now"; Flags: nowait postinstall skipifsilent

[Code]
function SendMessage(hWnd: LongInt; Msg: LongInt; wParam: LongInt; lParam: string): LongInt;
  external 'SendMessageW@user32.dll stdcall';

function NeedsAddPath(Param: string): boolean;
var
  OrigPath: string;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', OrigPath) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + Uppercase(Param) + ';', ';' + Uppercase(OrigPath) + ';') = 0;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    { 广播环境变量变化，新开的终端即可识别 PATH }
    SendMessage($FFFF, $001A, 0, 'Environment');
  end;
end;

function StrReplace(S, FromStr, ToStr: string): string;
var
  I: Integer;
begin
  Result := S;
  I := Pos(FromStr, Result);
  while I > 0 do
  begin
    Delete(Result, I, Length(FromStr));
    Insert(ToStr, Result, I);
    I := Pos(FromStr, Result);
  end;
end;

procedure RemoveFromPath();
var
  P: string;
begin
  if RegQueryStringValue(HKCU, 'Environment', 'Path', P) then
  begin
    P := StrReplace(P, ';' + ExpandConstant('{app}'), '');
    P := StrReplace(P, ExpandConstant('{app}') + ';', '');
    P := StrReplace(P, ExpandConstant('{app}'), '');
    RegWriteExpandStringValue(HKCU, 'Environment', 'Path', P);
    SendMessage($FFFF, $001A, 0, 'Environment');
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  R: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    RemoveFromPath();
    { 卸载前先退出宠物与守护进程（单实例互斥体会挡住文件删除） }
    Exec('taskkill.exe', '/IM pf-desktop.exe /F', '', SW_HIDE, ewWaitUntilTerminated, R);
    Exec('taskkill.exe', '/IM pf-chat.exe /F', '', SW_HIDE, ewWaitUntilTerminated, R);
    Exec('taskkill.exe', '/IM pf_chat.exe /F', '', SW_HIDE, ewWaitUntilTerminated, R);
    Exec('taskkill.exe', '/IM pf.exe /F', '', SW_HIDE, ewWaitUntilTerminated, R);
    Sleep(500);
  end;
end;
