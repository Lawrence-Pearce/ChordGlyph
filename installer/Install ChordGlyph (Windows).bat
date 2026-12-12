@echo off
rem Double-click to install ChordGlyph.
rem If Windows shows "Windows protected your PC", click "More info" then "Run anyway".
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-windows.ps1" %*
echo.
pause
