# Exercise both installs on the disposable native Windows build runner.
param([Parameter(Mandatory)][string]$Setup, [Parameter(Mandatory)][string]$Payload)
$ErrorActionPreference = 'Stop'
$expectedHash = (Get-FileHash -LiteralPath $Payload).Hash
$installed = Join-Path $env:LOCALAPPDATA 'chrys\bin\aixcoding-cli.exe'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'aixcoding-cli.lnk'
$env:HTTP_PROXY = $env:HTTPS_PROXY = $env:ALL_PROXY = 'http://127.0.0.1:1'
foreach ($attempt in 1..2) {
    $log = Join-Path $env:RUNNER_TEMP "setup-$attempt.log"
    $process = Start-Process $Setup -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /LOG=`"$log`"" -WindowStyle Hidden -PassThru -Wait
    if ($process.ExitCode -ne 0) {
        Get-Content -LiteralPath $log
        throw "Setup failed ($($process.ExitCode))."
    }
    if ((Get-FileHash -LiteralPath $installed).Hash -ne $expectedHash) { throw 'Installed payload differs.' }
    if (!(Test-Path -LiteralPath $menu)) { throw 'Missing Start menu shortcut.' }
    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($menu)
    if ($shortcut.TargetPath -ne $installed) { throw 'Unexpected shortcut target.' }
}
$userPath = [Environment]::GetEnvironmentVariable('Path','User')
$bin = Split-Path $installed
if (@($userPath.Split(';') | Where-Object { $_.TrimEnd('\') -eq $bin }).Count -ne 1) { throw 'Expected one user PATH entry.' }
$env:Path = [Environment]::ExpandEnvironmentVariables(([Environment]::GetEnvironmentVariable('Path','Machine') + ';' + $userPath))
Push-Location $env:RUNNER_TEMP
try {
    if ((Get-Command aixcoding-cli).Source -ne $installed) { throw 'Unexpected command resolution.' }
    & cmd.exe /d /c 'aixcoding-cli --version'
    if ($LASTEXITCODE -ne 0) { throw 'CMD launch failed.' }
} finally { Pop-Location }
