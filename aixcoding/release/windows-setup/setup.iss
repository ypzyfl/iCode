[Setup]
AppName=AIxCoding
AppVersion={#Version}
PrivilegesRequired=lowest
ArchitecturesAllowed={#SystemArch}
CreateAppDir=no
Uninstallable=no
ChangesEnvironment=yes
OutputBaseFilename=aixcoding-cli-windows-{#Arch}-v{#Version}-setup
Compression=none
SetupMutex=AIxCodingWindowsSetup

[Files]
Source: "{#Payload}"; DestName: "aixcoding-cli.exe"; Flags: dontcopy
Source: "verify-install.ps1"; Flags: dontcopy

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Payload, Verifier, Params, MessageFile: String;
  Code: Integer;
  Detail: AnsiString;
begin
  ExtractTemporaryFile('aixcoding-cli.exe');
  Payload := ExpandConstant('{tmp}\aixcoding-cli.exe');
  if not Exec(Payload, 'install', ExpandConstant('{tmp}'), SW_SHOW, ewWaitUntilTerminated, Code) or (Code <> 0) then
  begin
    Result := Format('AIxCoding install failed (%d). Close running AIxCoding sessions and retry.', [Code]);
    Exit;
  end;
  ExtractTemporaryFile('verify-install.ps1');
  Verifier := ExpandConstant('{tmp}\verify-install.ps1');
  MessageFile := ExpandConstant('{tmp}\setup-error.txt');
  DeleteFile(MessageFile);
  Params := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + Verifier + '" -Payload "' + Payload + '" -ExpectedVersion "{#Version}" -ErrorFile "' + MessageFile + '"';
  if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Params, ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
  begin
    Result := Format('Could not verify installation or register the Start menu shortcut (%d).', [Code]);
    if LoadStringFromFile(MessageFile, Detail) then Result := Result + #13#10 + UTF8Decode(Detail);
  end;
end;
