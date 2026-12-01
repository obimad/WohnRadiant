@echo off
cd /d "%~dp0"
where pwsh.exe >nul 2>nul
if %errorlevel% equ 0 (
  pwsh.exe -NoProfile -File "%~dp0Start-Deutschland.ps1"
) else (
  powershell.exe -NoProfile -File "%~dp0Start-Deutschland.ps1"
)
if errorlevel 1 (
  echo Atlas konnte nicht gestartet werden. Bitte die Fehlermeldung oben beachten.
  pause
)
