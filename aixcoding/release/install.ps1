param([switch]$Force)

# Keep the script ASCII for both Windows PowerShell 5.1 and irm | iex.
# Decode only literal messages, before inserting any paths or user data.
function Get-SetupText([string]$Text) { return [regex]::Unescape($Text) }

$forceInstall = $Force.IsPresent -or ($env:AIXCODING_FORCE -eq '1')
Remove-Item -LiteralPath Env:AIXCODING_FORCE -ErrorAction SilentlyContinue

function Install-AIxCoding {
    param([switch]$Force)
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'Continue'
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
        throw (Get-SetupText '\u6b64\u5b89\u88c5\u7a0b\u5e8f\u4ec5\u652f\u6301 Windows\u3002')
    }
    if (-not [Environment]::Is64BitOperatingSystem) {
        throw (Get-SetupText '\u4ec5\u652f\u6301 64 \u4f4d Windows\u3002')
    }
    if (-not $env:LOCALAPPDATA) {
        throw (Get-SetupText '\u65e0\u6cd5\u901a\u8fc7 LOCALAPPDATA \u5b9a\u4f4d\u5b89\u88c5\u76ee\u5f55\u3002')
    }

    $root = 'http://aicoding.s.bocsys.cn/aixcoding/file/aixcoding'
    # Query the OS, even when cmd or PowerShell runs under emulation.
    $cpu = Get-CimInstance -ClassName Win32_Processor -Property Architecture | Select-Object -First 1
    switch ($cpu.Architecture) {
        12 { $arch = 'aarch64'; $packageArch = 'arm64'; $machine = 0xAA64 }
        9  { $arch = 'x86_64'; $packageArch = 'x64'; $machine = 0x8664 }
        default { throw (Get-SetupText '\u672a\u8bc6\u522b\u5230\u652f\u6301\u7684\u5904\u7406\u5668\uff08ARM64 \u6216 x64\uff09\u3002') }
    }
    function Test-NativeBinary([string]$Path) {
        if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
        $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($Path))
        try {
            if ($reader.ReadUInt16() -ne 0x5A4D) { return $false }
            $reader.BaseStream.Position = 0x3C
            $reader.BaseStream.Position = $reader.ReadUInt32()
            return ($reader.ReadUInt32() -eq 0x4550 -and $reader.ReadUInt16() -eq $machine)
        } catch [IO.EndOfStreamException] { return $false }
        finally { $reader.Dispose() }
    }
    # The legacy ZIP installer used a hard link or a copy of chrys.exe.
    function Test-SameBinary([string]$Left, [string]$Right) {
        $a = [IO.File]::OpenRead($Left)
        try {
            $b = [IO.File]::OpenRead($Right)
            try {
                if ($a.Length -ne $b.Length) { return $false }
                $x = [byte[]]::new(32768)
                $y = [byte[]]::new(32768)
                while (($n = $a.Read($x, 0, $x.Length)) -gt 0) {
                    if ($b.Read($y, 0, $n) -ne $n) { return $false }
                    if ([Convert]::ToBase64String($x, 0, $n) -cne [Convert]::ToBase64String($y, 0, $n)) {
                        return $false
                    }
                }
                return $true
            } finally { $b.Dispose() }
        } finally { $a.Dispose() }
    }
    function Install-ShortCommand {
        # Setup updates the user PATH, but the calling PowerShell still has its original copy.
        if (($env:Path -split ';' | ForEach-Object { $_.Trim('"').TrimEnd('\') }) -notcontains $binDir) {
            $env:Path = "$env:Path;$binDir"
        }
        $shim = Join-Path $binDir 'aixcoding.cmd'
        $content = '@"%~dp0aixcoding-cli.exe" %*' + "`r`n"
        $conflict = Get-Command aixcoding -All -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandType -ne 'Application' -or $_.Source -notin @($shim, $legacyExe) } |
            Select-Object -First 1
        if ($conflict -or (Test-Path -LiteralPath (Join-Path $binDir 'aixcoding.bat')) -or
            (Test-Path -LiteralPath (Join-Path $binDir 'aixcoding.ps1'))) {
            Write-Warning ((Get-SetupText '\u5df2\u4fdd\u7559\u5176\u4ed6\u540c\u540d\u547d\u4ee4\uff0c\u8bf7\u8fd0\u884c {0}') -f $aliasPath)
            return
        }
        $backup = $null
        if (Test-Path -LiteralPath $legacyExe) {
            if ((Get-Item -LiteralPath $legacyExe -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
                Write-Warning ((Get-SetupText '\u5df2\u4fdd\u7559\u6765\u6e90\u4e0d\u660e\u7684\u94fe\u63a5 {0} \uff0c\u8bf7\u8fd0\u884c {1}') -f $legacyExe, $aliasPath)
                return
            }
            if (Test-SameBinary $legacyExe $aliasPath) {
                return $legacyExe
            }
            if (!$legacySnapshot) {
                Write-Warning ((Get-SetupText '\u65e0\u6cd5\u786e\u8ba4 {0} \u7684\u6765\u6e90\uff0c\u5df2\u4fdd\u7559\u3002\u8bf7\u8fd0\u884c {1} \u3002\u82e5\u786e\u8ba4\u662f\u65e7\u7248\uff0c\u8bf7\u5c06\u65e7\u6587\u4ef6\u6539\u540d\u540e\u91cd\u65b0\u6267\u884c\u672c\u811a\u672c\u3002') -f $legacyExe, $aliasPath)
                return
            }
            if (!(Test-SameBinary $legacyExe $legacySnapshot)) {
                Write-Warning ((Get-SetupText '\u5b89\u88c5\u671f\u95f4 {0} \u53d1\u751f\u53d8\u5316\uff0c\u5df2\u4fdd\u7559\u3002\u8bf7\u8fd0\u884c {1}') -f $legacyExe, $aliasPath)
                return
            }
            $backup = "$legacyExe.before-setup-$([guid]::NewGuid().ToString('N')).bak"
        }
        if (Test-Path -LiteralPath $shim) {
            if (!(Test-Path -LiteralPath $shim -PathType Leaf) -or [IO.File]::ReadAllText($shim) -cne $content) {
                Write-Warning ((Get-SetupText '\u5df2\u4fdd\u7559\u539f\u6709\u7684 {0}\u3002') -f $shim)
                return
            }
        } else {
            $stream = [IO.File]::Open($shim, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
            try {
                $bytes = [Text.Encoding]::ASCII.GetBytes($content)
                $stream.Write($bytes, 0, $bytes.Length)
            } finally { $stream.Dispose() }
        }
        $shortVersion = & $shim --version
        if ($LASTEXITCODE -ne 0 -or "$shortVersion".Trim() -ne $Version) {
            throw (Get-SetupText '\u77ed\u547d\u4ee4\u9a8c\u8bc1\u5931\u8d25\uff0c\u8bf7\u4f7f\u7528 aixcoding-cli\u3002')
        }
        # Switch only after the new command has passed its version check.
        if ($backup) {
            if (!(Test-SameBinary $legacyExe $legacySnapshot)) {
                throw ((Get-SetupText '\u8fc1\u79fb\u524d\u6587\u4ef6\u53d1\u751f\u53d8\u5316\uff0c\u5df2\u4fdd\u7559 {0}') -f $legacyExe)
            }
            [IO.File]::Move($legacyExe, $backup)
            Write-Host ((Get-SetupText '\u5df2\u8fc1\u79fb aixcoding \u547d\u4ee4\uff0c\u65e7\u6587\u4ef6\u5907\u4efd\u5728 {0}') -f $backup)
        }
        return $shim
    }
    function Complete-Installation([switch]$AlreadyInstalled) {
        $shortPath = Install-ShortCommand
        $commands = @()
        foreach ($command in 'aixcoding', 'aixcoding-cli') {
            $expected = if ($command -eq 'aixcoding') { $shortPath } else { $aliasPath }
            $resolved = Get-Command $command -ErrorAction SilentlyContinue
            if ($expected -and $resolved -and $resolved.CommandType -eq 'Application' -and $resolved.Source -eq $expected) {
                $commands += $command
            }
        }
        if (!$commands) {
            $commands = "& '" + $aliasPath.Replace("'", "''") + "'"
        }
        $result = if ($AlreadyInstalled) {
            Get-SetupText '\u5df2\u662f\u5f53\u524d\u7248\u672c\uff0c\u65e0\u9700\u91cd\u590d\u5b89\u88c5\u3002'
        } else {
            Get-SetupText '\u5b89\u88c5\u6210\u529f\uff01'
        }
        $summary = Get-SetupText '\n\u2713 AIxCoding CLI {0}\n\n\u5b89\u88c5\u76ee\u5f55\uff1a{1}\n\u542f\u52a8\u547d\u4ee4\uff1a{2}'
        Write-Host ($summary -f $result, $binDir, ($commands -join (Get-SetupText ' \u6216 ')))
    }
    $binDir = Join-Path $env:LOCALAPPDATA 'chrys\bin'
    $ownBinary = Join-Path $binDir 'chrys.exe'
    $others = @(Get-Command aixcoding-cli -CommandType Application -All -ErrorAction SilentlyContinue |
        Where-Object { [IO.Path]::GetDirectoryName($_.Source) -ne $binDir })
    $externalCommand = if ($others) { $others[0].Source } else { '' }
    if ($others -and (Test-Path -LiteralPath $ownBinary -PathType Leaf)) {
        Write-Host ((Get-SetupText '\u68c0\u6d4b\u5230\u53e6\u4e00\u4e2a\u5165\u53e3 {0} \uff0c\u8bf7\u6ce8\u610f\u547d\u4ee4\u4f18\u5148\u7ea7\u3002') -f $externalCommand)
    } elseif ($others) {
        throw ((Get-SetupText '\u68c0\u6d4b\u5230\u5176\u4ed6\u5b89\u88c5\u65b9\u5f0f\u63d0\u4f9b\u7684 {0} \uff0c\u8bf7\u5148\u901a\u8fc7\u539f\u5b89\u88c5\u5de5\u5177\u5904\u7406\u8be5\u547d\u4ee4\u3002') -f $externalCommand)
    }

    $channelUrl = "$root/channels/cli/prod.txt"
    Write-Host (Get-SetupText '\u6b63\u5728\u67e5\u8be2\u5185\u7f51\u7248\u672c\u2026')
    $Version = [string](Invoke-RestMethod -Uri $channelUrl -UseBasicParsing -TimeoutSec 30)
    $Version = $Version.Trim() -replace '^[vV]', ''
    if ($Version -notmatch '^(\d+\.\d+\.\d+)([._-][A-Za-z0-9._-]+)?$') {
        throw ((Get-SetupText '\u7248\u672c\u53f7\u683c\u5f0f\u65e0\u6548\uff1a{0}') -f $Version)
    }

    $release = [version]$Matches[1]
    $aliasPath = Join-Path $binDir 'aixcoding-cli.exe'
    $legacyExe = Join-Path $binDir 'aixcoding.exe'
    $legacySnapshot = $null
    Write-Host "AIxCoding $Version for Windows $arch"
    if ($Force) { Write-Host (Get-SetupText '\u5df2\u542f\u7528\u5f3a\u5236\u91cd\u88c5\uff0c\u8df3\u8fc7\u5df2\u5b89\u88c5\u7248\u672c\u68c0\u67e5\u3002') }
    if (-not $Force -and (Test-NativeBinary $ownBinary) -and (Test-NativeBinary $aliasPath)) {
        $current = & $aliasPath --version 2>$null
        if ($LASTEXITCODE -eq 0 -and "$current".Trim() -eq $Version -and
            (Test-SameBinary $ownBinary $aliasPath)) {
            Complete-Installation -AlreadyInstalled
            return
        }
    }
    if ($release -ge [version]'0.38.1') {
        $name = "AIxCoding-cli-windows-${packageArch}-v${Version}.exe"
    } else {
        $name = "aixcoding-cli-windows-${arch}-v$Version-setup.exe"
    }
    $url = "$root/releases/cli/$Version/$name"
    $work = Join-Path ([IO.Path]::GetTempPath()) ("aixcoding-" + [guid]::NewGuid().ToString('N'))
    [IO.Directory]::CreateDirectory($work) | Out-Null
    try {
        $setup = Join-Path $work $name
        Write-Host ((Get-SetupText '\u6b63\u5728\u4e0b\u8f7d\u5b89\u88c5\u7a0b\u5e8f\uff1a{0}') -f $name)
        $curl = Join-Path $env:SystemRoot 'System32\curl.exe'
        if (Test-Path -LiteralPath $curl -PathType Leaf) {
            & $curl -q -fSL --progress-bar --connect-timeout 15 --retry 2 -o $setup $url
            if ($LASTEXITCODE -ne 0) { throw ((Get-SetupText '\u4e0b\u8f7d\u5931\u8d25\uff0ccurl \u9000\u51fa\u7801 {0}') -f $LASTEXITCODE) }
        } else {
            Invoke-WebRequest -Uri $url -OutFile $setup -UseBasicParsing
        }
        Write-Host (Get-SetupText '\u4e0b\u8f7d\u5b8c\u6210\uff0c\u6b63\u5728\u68c0\u67e5\u5b89\u88c5\u5305\u2026')
        if ((Get-Item -LiteralPath $setup).Length -lt 2) { throw (Get-SetupText '\u5b89\u88c5\u7a0b\u5e8f\u4e3a\u7a7a\u6216\u4e0d\u5b8c\u6574\u3002') }
        $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($setup))
        try {
            if ($reader.ReadUInt16() -ne 0x5A4D) { throw (Get-SetupText '\u4e0b\u8f7d\u5185\u5bb9\u4e0d\u662f Windows \u53ef\u6267\u884c\u6587\u4ef6\u3002') }
        } finally { $reader.Dispose() }
        Write-Host (Get-SetupText '\u8bf7\u5728 Windows \u5b89\u88c5\u5411\u5bfc\u4e2d\u5b8c\u6210\u5b89\u88c5\u3002')
        # Save a private reference only when upgrading a known legacy command.
        if ((Test-Path -LiteralPath $legacyExe -PathType Leaf) -and
            (Test-Path -LiteralPath $ownBinary -PathType Leaf) -and
            -not ((Get-Item -LiteralPath $legacyExe -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            $candidate = Join-Path $work 'legacy.bin'
            [IO.File]::Copy($legacyExe, $candidate)
            if ((Test-SameBinary $candidate $ownBinary) -or
                ((Test-Path -LiteralPath $aliasPath -PathType Leaf) -and (Test-SameBinary $candidate $aliasPath))) {
                $legacySnapshot = $candidate
            }
        }
        $process = Start-Process -FilePath $setup -Wait -PassThru
        if ($process.ExitCode -ne 0) { throw ((Get-SetupText '\u5b89\u88c5\u53d6\u6d88\u6216\u5931\u8d25\uff0c\u9000\u51fa\u7801 {0}') -f $($process.ExitCode)) }
        if (!(Test-NativeBinary $aliasPath)) { throw ((Get-SetupText '\u5b89\u88c5\u540e\u7684\u7a0b\u5e8f\u4e0e {0} \u67b6\u6784\u4e0d\u7b26\u3002') -f $arch) }
        $installed = & $aliasPath --version
        if ($LASTEXITCODE -ne 0 -or "$installed".Trim() -ne $Version) { throw ((Get-SetupText '\u65e0\u6cd5\u9a8c\u8bc1\u5df2\u5b89\u88c5\u7248\u672c {0}') -f $Version) }
        Complete-Installation
    } finally {
        Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Host (Get-SetupText '=== AIxCoding CLI \u5b89\u88c5\u7a0b\u5e8f ===')
Install-AIxCoding -Force:$forceInstall
