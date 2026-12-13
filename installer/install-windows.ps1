# ChordGlyph installer for Windows. Run "Install ChordGlyph (Windows).bat".
# Installs into your user folder (%LOCALAPPDATA%\ChordGlyph). No admin needed.
param([switch]$Gpu)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Dest = Join-Path $env:LOCALAPPDATA 'ChordGlyph'
$Extra = if ($Gpu) { 'gpu' } else { 'cpu' }

# uv and Python print UTF-8; without this PowerShell 5 reads it as the old code page
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$Log = Join-Path $Dest 'install.log'
$IssuesUrl = 'https://github.com/Lawrence-Pearce/ChordGlyph/issues'

# Everything shown in this window also goes to install.log. Programs' output
# only reaches the log when piped through Invoke-Logged below.
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
try { Start-Transcript -Path $Log -Force | Out-Null } catch { $Log = $null }

function Say($text) { Write-Host "`n==> [$(Get-Date -Format 'HH:mm:ss')] $text" -ForegroundColor Cyan }
function Fail($text) {
    Write-Host "`nSorry, the install stopped: $text" -ForegroundColor Red
    if ($Log) { Write-Host "A log of everything above is in: $Log" -ForegroundColor Yellow }
    else { Write-Host "(No install log: Windows wouldn't let the installer write one.)" }
    # PRERELEASE: remove this note at release
    Write-Host @"

ChordGlyph is still pre-release, so some computers aren't tested yet. Please
open an issue at $IssuesUrl
and attach install.log (it shows your Windows version and folder names, but
nothing else about you or your music).
"@ -ForegroundColor Yellow
    # END PRERELEASE
    if ($Log) { try { Stop-Transcript | Out-Null } catch {} }
    exit 1
}
# Any error not handled below still stops the install with a message and a log
trap { Fail "unexpected error: $_`n$($_.ScriptStackTrace)" }

# Run a program, show and log its output, and return its exit code.
function Invoke-Logged([string]$Exe, [string[]]$Arguments) {
    Write-Host "> $Exe $($Arguments -join ' ')" -ForegroundColor DarkGray
    $previous = $ErrorActionPreference
    # PowerShell 5 turns a program's stderr lines into errors once they are
    # redirected: with 'Stop' the first warning would end the install
    $ErrorActionPreference = 'Continue'
    # A blank stderr line would otherwise show as 'System.Management.Automation.RemoteException'
    try {
        & $Exe @Arguments 2>&1 | ForEach-Object {
            if ($_ -is [System.Management.Automation.ErrorRecord]) { Write-Host $_.Exception.Message }
            else { Write-Host "$_" }
        }
    }
    finally { $ErrorActionPreference = $previous }
    return $LASTEXITCODE
}

# Write a .bat file that works whatever letters the paths in it use (e.g. a
# user folder with accented letters in its name). cmd reads batch files in
# the console's old code page, which may not have those letters, so the file
# switches the console to UTF-8 first and is saved as UTF-8 without a
# byte-order mark (cmd would read a mark as part of the first command).
function Write-Batch([string]$Path, [string]$Text) {
    $body = "@echo off`r`nchcp 65001 >nul`r`n" + ($Text.Trim() -replace "`r?`n", "`r`n") + "`r`n"
    [IO.File]::WriteAllText($Path, $body, (New-Object Text.UTF8Encoding $false))
}

if (-not (Test-Path (Join-Path $Here 'app'))) {
    Fail "the 'app' folder is missing. Right-click the download and choose 'Extract All' first."
}

Write-Host @"
ChordGlyph installer
------------------
This downloads about 1.3 GB (the music-listening models and the bits they
need). On a normal connection that takes 5 to 20 minutes.
It installs to: $Dest
"@

Say 'About this computer (for the log)'
$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
Write-Host "Windows: $($os.Caption) $($os.Version) ($env:PROCESSOR_ARCHITECTURE)"
Write-Host "PowerShell: $($PSVersionTable.PSVersion)"
Write-Host "Installer folder: $Here"
Write-Host "Install folder: $Dest"
if ($Dest -match '[^\x00-\x7F]') { Write-Host 'Note: the install folder has non-ASCII characters in it.' }
$drive = Get-PSDrive -Name $Dest.Substring(0, 1) -ErrorAction SilentlyContinue
if ($drive) { Write-Host ("Free space on {0}: {1:N1} GB" -f $drive.Name, ($drive.Free / 1GB)) }

# 1. uv: fetches the right Python and all the libraries for us
$uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
$localUv = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
if (-not $uv -and (Test-Path $localUv)) { $uv = $localUv }
if (-not $uv) {
    Say 'Getting uv (the tool that installs everything else)'
    $env:UV_NO_MODIFY_PATH = '1'
    try { Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression }
    catch { Fail "couldn't download uv. Check your internet connection." }
    $uv = $localUv
    if (-not (Test-Path $uv)) { Fail "uv didn't install." }
}
Write-Host "uv: $uv ($(& $uv --version 2>&1))"

# 2. Copy the app and install its libraries
Say 'Copying ChordGlyph'
$app = Join-Path $Dest 'app'
if (Test-Path $app) { Remove-Item -Recurse -Force $app }
Copy-Item -Recurse (Join-Path $Here 'app') $app
Set-Location $app

Say 'Downloading libraries (this is the long bit)'
Write-Host 'It can sit quietly for several minutes before printing anything.'
$code = Invoke-Logged $uv @('sync', '--frozen', '--no-dev', '--extra', $Extra, '--python', '3.11')
if ($code -ne 0) { Fail "downloading libraries failed (exit code $code). Check your connection and run the installer again." }

Say 'Downloading the models'
# Show the libraries' own output and a trace on a native crash: the log needs them
$env:PYTHONFAULTHANDLER = '1'
$env:PYTHONUNBUFFERED = '1'
$env:PYTHONUTF8 = '1'
$env:TF_CPP_MIN_LOG_LEVEL = '1'   # TensorFlow: warnings and errors, not CPU-feature notes
$code = Invoke-Logged $uv @('run', '--no-sync', 'chordglyph-cli', '--download-models', '--verbosity', '2')
if ($code -ne 0) { Fail "the models didn't download (exit code $code)." }

# 3. Launcher and shortcuts
$launcher = Join-Path $Dest 'ChordGlyph.bat'
Write-Batch $launcher @"
title ChordGlyph
cd /d "$app"
"$uv" run --no-sync chordglyph
if errorlevel 1 pause
"@

$shell = New-Object -ComObject WScript.Shell
$links = @(
    (Join-Path ([Environment]::GetFolderPath('Desktop')) 'ChordGlyph.lnk'),
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'ChordGlyph.lnk')
)
foreach ($path in $links) {
    $link = $shell.CreateShortcut($path)
    $link.TargetPath = $launcher
    $link.WorkingDirectory = $Dest
    $link.Description = 'Chord charts for your Rockbox player'
    $link.Save()
}

$uninstall = Join-Path $Dest 'Uninstall ChordGlyph.bat'
Write-Batch $uninstall @"
rem Removes ChordGlyph. Your music and the charts it made are left alone.
del "$($links[0])" "$($links[1])" 2>nul
cd /d "%TEMP%"
rmdir /s /q "$Dest"
echo ChordGlyph has been removed.
pause
"@

Say 'All done!'
Write-Host 'Open ChordGlyph from your Desktop or the Start menu.'
Write-Host "To remove it later, run: $uninstall"
if ($Log) { Write-Host "The install log is in: $Log"; Stop-Transcript | Out-Null }
