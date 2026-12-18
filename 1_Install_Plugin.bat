@echo off
setlocal
cd /d "%~dp0"

REM Query Windows' real "Documents" folder via Registry
set "WIN_DOCS="
for /f "tokens=2,*" %%A in ('reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders" /v Personal 2^>nul ^| find /i "Personal"') do set "WIN_DOCS=%%B"
if defined WIN_DOCS call set "WIN_DOCS=%WIN_DOCS%"

set "TARGET="
if defined WIN_DOCS if exist "%WIN_DOCS%\The Lord of the Rings Online" set "TARGET=%WIN_DOCS%\The Lord of the Rings Online\Plugins\LotroVO"
if not defined TARGET if exist "%USERPROFILE%\Documents\The Lord of the Rings Online" set "TARGET=%USERPROFILE%\Documents\The Lord of the Rings Online\Plugins\LotroVO"
if not defined TARGET if exist "%USERPROFILE%\OneDrive\Documents\The Lord of the Rings Online" set "TARGET=%USERPROFILE%\OneDrive\Documents\The Lord of the Rings Online\Plugins\LotroVO"
if not defined TARGET if defined WIN_DOCS set "TARGET=%WIN_DOCS%\The Lord of the Rings Online\Plugins\LotroVO"
if not defined TARGET set "TARGET=%USERPROFILE%\Documents\The Lord of the Rings Online\Plugins\LotroVO"

echo [1/3] Installing LOTRO VoiceOver Lua plugin...
echo       Target: %TARGET%
if not exist "%TARGET%" mkdir "%TARGET%"
if exist "%TARGET%\InstanceVO.plugin" del /F /Q "%TARGET%\InstanceVO.plugin" >nul 2>&1
if exist "%TARGET%\InstanceVO" rmdir /S /Q "%TARGET%\InstanceVO" >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "LOTRO_InstanceVO" /f >nul 2>&1
xcopy /E /I /Y "%~dp0Plugins\LotroVO\*" "%TARGET%\" >nul
if not %errorlevel%==0 goto :copy_fail

REM Clean up any old .lnk / .pid / .lock / .stop files from earlier versions
set "LNK_PATH=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\LOTRO_VoiceOver.lnk"
if exist "%LNK_PATH%" del /F /Q "%LNK_PATH%" >nul 2>&1
if exist "%~dp0companion\.instance_vo.pid" del /F /Q "%~dp0companion\.instance_vo.pid" >nul 2>&1
if exist "%~dp0companion\.instance_vo.lock" del /F /Q "%~dp0companion\.instance_vo.lock" >nul 2>&1
if exist "%~dp0companion\.instance_vo.stop" del /F /Q "%~dp0companion\.instance_vo.stop" >nul 2>&1

set "PYW_EXE=%~dp0runtime\python\pythonw.exe"
if not exist "%PYW_EXE%" set "PYW_EXE=pythonw.exe"
set "SCRIPT_PATH=%~dp0companion\lotro_vo_bridge.py"
set "LOG_PATH=%~dp0companion\lotro_vo.log"

echo [2/3] Enabling native Windows Registry auto-start (no VBS, no .lnk)...
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "LOTRO_VoiceOver" /t REG_SZ /d "\"%PYW_EXE%\" \"%SCRIPT_PATH%\" --log-file \"%LOG_PATH%\"" /f >nul

echo [3/3] Starting LOTRO VoiceOver Companion silently in the background...
start "" "%PYW_EXE%" "%SCRIPT_PATH%" --log-file "%LOG_PATH%"

echo.
echo [OK] All set! You do NOT need to click anything before launching LOTRO.
echo      - Voice companion is running silently in the background (strictly single instance).
echo      - It will also auto-start silently every time you log into Windows.
echo      - Just launch LOTRO directly and type "/vo test" in-game chat to verify audio!
echo      - (To disable auto-start anytime, double-click 3_Disable_AutoStart.bat)
echo.
pause
exit /b 0

:copy_fail
echo [ERR] Copy failed. Please manually copy Plugins\LotroVO into:
echo       %TARGET%
pause
exit /b 1
