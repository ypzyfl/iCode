param(
    [Parameter(Mandatory)][string]$Payload,
    [Parameter(Mandatory)][string]$ExpectedVersion,
    [Parameter(Mandatory)][string]$ErrorFile
)
$ErrorActionPreference = 'Stop'
try {
    $bin = Join-Path $env:LOCALAPPDATA 'chrys\bin'
    $installed = Join-Path $bin 'aixcoding-cli.exe'
    if ((Get-FileHash -LiteralPath $Payload).Hash -ne (Get-FileHash -LiteralPath $installed).Hash) {
        throw "Installed command differs from the package: $installed"
    }
    $version = & $installed --version
    if ($LASTEXITCODE -ne 0 -or $version -ne ($ExpectedVersion -replace '-dev-[0-9a-f]+$','')) {
        throw "Unexpected installed version: $version"
    }
    $userPath = [Environment]::GetEnvironmentVariable('Path','User')
    $dirs = $userPath -split ';' | ForEach-Object { $_.Trim('"').TrimEnd('\') }
    if ($dirs -notcontains $bin) { throw "User PATH is missing $bin" }
    $env:Path = [Environment]::ExpandEnvironmentVariables(([Environment]::GetEnvironmentVariable('Path','Machine') + ';' + $userPath))
    $resolved = (Get-Command aixcoding-cli -CommandType Application | Select-Object -First 1).Source
    if ($resolved -ne $installed) { throw "Another command takes precedence: $resolved" }
    $programs = [Environment]::GetFolderPath('Programs')
    $path = Join-Path $programs 'aixcoding-cli.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $shortcut = $shell.CreateShortcut($path)
    if ((Test-Path -LiteralPath $path) -and $shortcut.TargetPath -ne $installed) {
        throw "Start menu shortcut already belongs to another application: $path"
    }
    $shortcut.TargetPath = $installed
    $shortcut.Arguments = ''
    $shortcut.WorkingDirectory = [Environment]::GetFolderPath('UserProfile')
    $shortcut.Save()
    if ($shell.CreateShortcut($path).TargetPath -ne $installed) { throw "Could not save shortcut: $path" }
} catch {
    [IO.File]::WriteAllText($ErrorFile, $_.Exception.Message)
    exit 1
}
