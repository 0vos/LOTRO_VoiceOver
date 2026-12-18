@echo off
setlocal
cd /d "%~dp0"

set "PY_EXE=%~dp0runtime\python\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

echo Testing LOTRO VoiceOver audio playback directly (no need to launch LOTRO)...
echo.
"%PY_EXE%" "%~dp0companion\lotro_vo_bridge.py" --play-test
echo.
pause
