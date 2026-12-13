# ChordGlyph installer for Windows. Run "Install ChordGlyph (Windows).bat".
# Installs into your user folder (%LOCALAPPDATA%\ChordGlyph). No admin needed.
#
#   -Gpu              use an NVIDIA graphics card
#   -Update           update an existing install: the app's Update button runs
#                     this with -WaitPid <its process>, then it reopens the app
#
# Installing over an existing copy is an update: charts, settings and the
# downloaded models are kept, and if anything fails the previous version is
# put back.
param([switch]$Gpu, [switch]$Update, [int]$WaitPid = 0)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Dest = Join-Path $env:LOCALAPPDATA 'ChordGlyph'
$App = Join-Path $Dest 'app'
$OldApp = Join-Path $Dest 'app.old'
$Venv = Join-Path $Dest 'venv'
$Info = Join-Path $Dest 'install.json'

# uv and Python print UTF-8; without this PowerShell 5 reads it as the old code page
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$Log = Join-Path $Dest 'install.log'
$IssuesUrl = 'https://github.com/Lawrence-Pearce/ChordGlyph/issues'

# Everything shown in this window also goes to install.log. Programs' output
# only reaches the log when piped through Invoke-Logged below.
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
try { Start-Transcript -Path $Log -Force | Out-Null } catch { $Log = $null }

# What the last install wrote (empty if there wasn't one)
$Previous = $null
if (Test-Path $Info) { try { $Previous = Get-Content -Raw $Info | ConvertFrom-Json } catch {} }

$script:Uv = $null
$script:Done = $false

function Say($text) { Write-Host "`n==> [$(Get-Date -Format 'HH:mm:ss')] $text" -ForegroundColor Cyan }

# Rename, retrying for a few seconds: Windows keeps a folder locked briefly
# after the program using it has closed
function Move-Folder([string]$From, [string]$To) {
    for ($i = 0; $i -lt 20; $i++) {
        try { Move-Item -LiteralPath $From -Destination $To -ErrorAction Stop; return }
        catch { Start-Sleep -Milliseconds 500 }
    }
    Move-Item -LiteralPath $From -Destination $To -ErrorAction Stop
}

# If the install stops after the old version was moved aside, put it back.
# Its libraries are restored from uv's cache, so this is quick.
function Restore-Previous {
    if ($script:Done -or -not (Test-Path $OldApp)) { return }
    Write-Host "`nPutting the previous version back."
    try {
        Set-Location $Dest
        if (Test-Path $App) { Remove-Item -Recurse -Force $App }
        Move-Folder $OldApp $App
        if ($script:Uv -and -not (Test-Path (Join-Path $App '.venv'))) {
            Set-Location $App
            # its output is a program's, not PowerShell errors: don't let it stop us
            $ErrorActionPreference = 'Continue'
            & $script:Uv sync --frozen --no-dev --extra $Extra --python 3.11 *> $null
        }
    }
    catch { Write-Host "(Couldn't put it back: run the installer again.)" }
}

function Fail($text) {
    Write-Host "`nSorry, the install stopped: $text" -ForegroundColor Red
    Restore-Previous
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
    # the app opened this window for the update: keep it open to be read
    if ($Update) { Read-Host 'Press Enter to close this window' | Out-Null }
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

$NewVersion = ''
$m = Select-String -Path (Join-Path $Here 'app\pyproject.toml') -Pattern '^version = "(.*)"' | Select-Object -First 1
if ($m) { $NewVersion = $m.Matches[0].Groups[1].Value }
$OldVersion = if ($Previous) { $Previous.version } else { '' }

# Keep a GPU install on the GPU when updating without -Gpu
$Extra = if ($Gpu -or ($Previous -and $Previous.extra -eq 'gpu')) { 'gpu' } else { 'cpu' }

if ($WaitPid) {
    Say 'Waiting for ChordGlyph to close'
    $running = Get-Process -Id $WaitPid -ErrorAction SilentlyContinue
    if ($running -and -not $running.WaitForExit(30000)) {
        Fail 'ChordGlyph is still open. Close it, then run the update again.'
    }
}

if ($Update -or (Test-Path $App)) {
    $from = if ($OldVersion) { $OldVersion } else { '(an earlier version)' }
    Write-Host @"
ChordGlyph update
-----------------
Updating ChordGlyph $from to $NewVersion in:
$Dest
Your charts, settings and downloaded models are kept. Only the parts that
changed are downloaded, so this usually takes a minute or two.
"@
}
else {
    Write-Host @"
ChordGlyph installer
------------------
This downloads about 1.3 GB (the music-listening models and the bits they
need). On a normal connection that takes 5 to 20 minutes.
It installs to: $Dest
"@
}

Say 'About this computer (for the log)'
$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
Write-Host "Windows: $($os.Caption) $($os.Version) ($env:PROCESSOR_ARCHITECTURE)"
Write-Host "PowerShell: $($PSVersionTable.PSVersion)"
Write-Host "Installer folder: $Here"
Write-Host "Install folder: $Dest"
Write-Host "Version: $(if ($OldVersion) { $OldVersion } else { 'none' }) -> $NewVersion ($Extra)"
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
$script:Uv = $uv
Write-Host "uv: $uv ($(& $uv --version 2>&1))"

# 2. Put the new app in place, keeping the old one until everything works.
# The libraries live in $Dest\venv, outside the app folder, so an update only
# downloads what changed. (Installs before 0.2.0 kept them in app\.venv.)
Say "Copying ChordGlyph $NewVersion"
Set-Location $Dest
$NewApp = Join-Path $Dest 'app.new'
foreach ($leftover in @($NewApp, $OldApp)) {
    if (Test-Path $leftover) { Remove-Item -Recurse -Force $leftover }
}
Copy-Item -Recurse (Join-Path $Here 'app') $NewApp
if (Test-Path $App) { Move-Folder $App $OldApp }
Move-Folder $NewApp $App
$env:UV_PROJECT_ENVIRONMENT = $Venv
Set-Location $App

Say 'Downloading libraries (this is the long bit on a first install)'
Write-Host 'It can sit quietly for several minutes before printing anything.'
$code = Invoke-Logged $uv @('sync', '--frozen', '--no-dev', '--extra', $Extra, '--python', '3.11')
if ($code -ne 0) { Fail "downloading libraries failed (exit code $code). Check your connection and run the installer again." }

Say 'Checking the models (downloading them if needed)'
# Show the libraries' own output and a trace on a native crash: the log needs them
$env:PYTHONFAULTHANDLER = '1'
$env:PYTHONUNBUFFERED = '1'
$env:PYTHONUTF8 = '1'
$env:TF_CPP_MIN_LOG_LEVEL = '1'   # TensorFlow: warnings and errors, not CPU-feature notes
$code = Invoke-Logged $uv @('run', '--no-sync', 'chordglyph-cli', '--download-models', '--verbosity', '2')
if ($code -ne 0) { Fail "the models didn't download (exit code $code)." }

# A beat model the last version used and this one doesn't: remove it
$ErrorActionPreference = 'Continue'   # a program's stderr isn't a PowerShell error
$NewCheckpoint = (& $uv run --no-sync python -c 'from chordglyph.config import Config; print(Config().beat_checkpoint)' 2>$null | Select-Object -Last 1)
$ErrorActionPreference = 'Stop'
$OldCheckpoint = if ($Previous) { "$($Previous.beat_checkpoint)" } else { '' }
if ($OldCheckpoint -match '^[A-Za-z0-9_-]+$' -and $OldCheckpoint -ne $NewCheckpoint) {
    $prog = "import pathlib, sys, torch`nold = pathlib.Path(torch.hub.get_dir(), 'checkpoints', 'beat_this-' + sys.argv[1] + '.ckpt')`nif old.exists():`n    old.unlink()`n    print('Removed the old beat model:', old)"
    Invoke-Logged $uv @('run', '--no-sync', 'python', '-c', $prog, $OldCheckpoint) | Out-Null
}

# 3. Launcher, shortcuts and what was installed
$launcher = Join-Path $Dest 'ChordGlyph.bat'
Write-Batch $launcher @"
title ChordGlyph
cd /d "$App"
set "UV_PROJECT_ENVIRONMENT=$Venv"
set "CHORDGLYPH_HOME=$Dest"
"$uv" run --no-sync chordglyph
if errorlevel 1 pause
"@

# The shortcuts' icon, kept outside the app folder so an update never
# leaves them without it (the launcher is a .bat, which has no icon of its own)
$icon = Join-Path $Dest 'chordglyph.ico'
Copy-Item -Force (Join-Path $App 'src\chordglyph\web\static\chordglyph.ico') $icon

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
    $link.IconLocation = "$icon,0"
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

# Read by the app (to update) and by the next install
$installed = [ordered]@{
    version = $NewVersion; extra = $Extra; uv = $uv
    beat_checkpoint = "$NewCheckpoint"; platform = 'Windows'
}
[IO.File]::WriteAllText($Info, ($installed | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))

$script:Done = $true
Set-Location $Dest
if (Test-Path $OldApp) {
    try { Remove-Item -Recurse -Force $OldApp }
    catch { Write-Host "(Couldn't remove $OldApp yet: it's safe to delete.)" }
}

if ($Update) {
    Say "Updated to ChordGlyph $NewVersion"
    if ($Log) { Write-Host "The install log is in: $Log"; Stop-Transcript | Out-Null }
    Write-Host 'Opening ChordGlyph...'
    Start-Process -FilePath $launcher -WorkingDirectory $Dest
    # the update was downloaded to a temporary folder: tidy it away
    if ((Split-Path -Leaf $Here) -like 'chordglyph-update-*') {
        Set-Location $Dest
        Remove-Item -Recurse -Force $Here -ErrorAction SilentlyContinue
    }
}
else {
    Say 'All done!'
    Write-Host 'Open ChordGlyph from your Desktop or the Start menu.'
    Write-Host "To remove it later, run: $uninstall"
    if ($Log) { Write-Host "The install log is in: $Log"; Stop-Transcript | Out-Null }
}
