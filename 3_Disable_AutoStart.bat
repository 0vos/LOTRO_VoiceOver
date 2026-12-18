@echo off
setlocal
cd /d "%~dp0"

reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "LOTRO_VoiceOver" /f >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "LOTRO_InstanceVO" /f >nul 2>&1
echo [OK] Removed Windows Registry auto-start entry.

set "LNK_PATH=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\LOTRO_VoiceOver.lnk"
if exist "%LNK_PATH%" del /F /Q "%LNK_PATH%" >nul 2>&1

echo [INFO] Auto-start is disabled. It will not run after next reboot.
echo.
pause
