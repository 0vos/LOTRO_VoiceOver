@echo off
setlocal
cd /d "%~dp0"

if exist "%~dp0companion\LOTRO_VoiceOver_Companion.exe" (
    "%~dp0companion\LOTRO_VoiceOver_Companion.exe" %*
    goto :done
)

if exist "%~dp0runtime\python\python.exe" (
    "%~dp0runtime\python\python.exe" companion\lotro_vo_bridge.py %*
    goto :done
)

where python >nul 2>&1
if %errorlevel%==0 (
    python companion\lotro_vo_bridge.py %*
    goto :done
)

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 companion\lotro_vo_bridge.py %*
    goto :done
)

echo [ERR] Python 3 not found!
echo Run "0_Build_Portable_Runtime.bat" first to bundle portable Python + ffplay.

:done
echo.
pause
