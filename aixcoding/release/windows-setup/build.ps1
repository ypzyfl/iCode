param(
    [Parameter(Mandatory)][ValidateSet('x86_64','aarch64')][string]$Arch,
    [Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+(-dev-[0-9a-f]+)?$')][string]$Version,
    [Parameter(Mandatory)][string]$Payload,
    [Parameter(Mandatory)][string]$OutputDir
)
$ErrorActionPreference = 'Stop'
$Payload = (Resolve-Path -LiteralPath $Payload).Path
$reader = [IO.BinaryReader]::new([IO.File]::OpenRead($Payload))
try {
    if ($reader.ReadUInt16() -ne 0x5a4d) { throw 'Missing DOS header.' }
    $reader.BaseStream.Position = 0x3c
    $offset = $reader.ReadInt32()
    $reader.BaseStream.Position = $offset
    $machine = if ($Arch -eq 'x86_64') { 0x8664 } else { 0xaa64 }
    if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne $machine) {
        throw "Payload architecture does not match $Arch."
    }
} finally { $reader.Dispose() }

$OutputDir = [IO.Directory]::CreateDirectory($OutputDir).FullName
$work = [IO.Directory]::CreateDirectory((Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))).FullName
try {
    $installer = Join-Path $work 'innosetup-7.1.1-x64.exe'
    Invoke-WebRequest 'https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe' -OutFile $installer
    $expected = '8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0'
    if ((Get-FileHash -LiteralPath $installer).Hash -ne $expected) { throw 'Compiler checksum mismatch.' }
    if ((Get-AuthenticodeSignature -LiteralPath $installer).Status -ne 'Valid') { throw 'Compiler signature verification failed.' }
    $compilerDir = Join-Path $work 'compiler'
    $process = Start-Process $installer -ArgumentList "/CURRENTUSER /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /NOICONS /PORTABLE=1 /DIR=`"$compilerDir`"" -WindowStyle Hidden -PassThru -Wait
    if ($process.ExitCode -ne 0) { throw "Compiler installation failed ($($process.ExitCode))." }
    $systemArch = if ($Arch -eq 'x86_64') { 'x64os' } else { 'arm64' }
    & "$compilerDir\ISCC.exe" "/DSystemArch=$systemArch" "/DArch=$Arch" "/DVersion=$Version" "/DPayload=$Payload" "/O$OutputDir" "$PSScriptRoot\setup.iss"
    if ($LASTEXITCODE -ne 0) { throw 'Setup compilation failed.' }
    $setup = Get-Item -LiteralPath (Join-Path $OutputDir "aixcoding-cli-windows-$Arch-v$Version-setup.exe")
    if ($setup.PSIsContainer -or $setup.Length -eq 0) { throw "Expected a non-empty Setup executable: $setup" }
} finally {
    if ([IO.Path]::GetDirectoryName($work) -eq [IO.Path]::GetTempPath().TrimEnd('\')) {
        foreach ($delay in 0, 250, 500, 1000) {
            if ($delay) { Start-Sleep -Milliseconds $delay }
            try {
                Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction Stop
                break
            } catch {
                if ($delay -eq 1000) {
                    Write-Warning "Could not clean up temporary compiler directory '$work': $($_.Exception.Message)"
                }
            }
        }
    }
}
