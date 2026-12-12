# ChordBox installer for Windows. Run "Install ChordBox (Windows).bat".
# Installs into your user folder (%LOCALAPPDATA%\ChordBox). No admin needed.
param([switch]$Gpu)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Dest = Join-Path $env:LOCALAPPDATA 'ChordBox'
$Extra = if ($Gpu) { 'gpu' } else { 'cpu' }

function Say($text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
function Fail($text) {
    Write-Host "`nSorry, the install stopped: $text" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path (Join-Path $Here 'app'))) {
    Fail "the 'app' folder is missing. Right-click the download and choose 'Extract All' first."
}

Write-Host @"
ChordBox installer
------------------
This downloads about 1.3 GB (the music-listening models and the bits they
need). On a normal connection that takes 5 to 20 minutes.
It installs to: $Dest
"@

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

# 2. Copy the app and install its libraries
Say 'Copying ChordBox'
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$app = Join-Path $Dest 'app'
if (Test-Path $app) { Remove-Item -Recurse -Force $app }
Copy-Item -Recurse (Join-Path $Here 'app') $app
Set-Location $app

Say 'Downloading libraries (this is the long bit)'
& $uv sync --frozen --no-dev --extra $Extra --python 3.11
if ($LASTEXITCODE -ne 0) { Fail 'downloading libraries failed. Check your connection and run the installer again.' }

Say 'Downloading the models'
& $uv run --no-sync chordbox-cli --download-models
if ($LASTEXITCODE -ne 0) { Fail "the models didn't download." }

# 3. Launcher and shortcuts
$launcher = Join-Path $Dest 'ChordBox.bat'
@"
@echo off
title ChordBox
cd /d "$app"
"$uv" run --no-sync chordbox
if errorlevel 1 pause
"@ | Set-Content -Encoding ASCII $launcher

$shell = New-Object -ComObject WScript.Shell
$links = @(
    (Join-Path ([Environment]::GetFolderPath('Desktop')) 'ChordBox.lnk'),
    (Join-Path ([Environment]::GetFolderPath('Programs')) 'ChordBox.lnk')
)
foreach ($path in $links) {
    $link = $shell.CreateShortcut($path)
    $link.TargetPath = $launcher
    $link.WorkingDirectory = $Dest
    $link.Description = 'Chord charts for your Rockbox player'
    $link.Save()
}

$uninstall = Join-Path $Dest 'Uninstall ChordBox.bat'
@"
@echo off
rem Removes ChordBox. Your music and the charts it made are left alone.
del "$($links[0])" "$($links[1])" 2>nul
cd /d "%TEMP%"
rmdir /s /q "$Dest"
echo ChordBox has been removed.
pause
"@ | Set-Content -Encoding ASCII $uninstall

Say 'All done!'
Write-Host 'Open ChordBox from your Desktop or the Start menu.'
Write-Host "To remove it later, run: $uninstall"
