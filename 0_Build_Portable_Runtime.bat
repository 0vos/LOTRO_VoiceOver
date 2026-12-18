@echo off
setlocal
cd /d "%~dp0"

echo ========================================================================
echo   LOTRO VoiceOver - Portable Windows Runtime Bundler
echo ========================================================================
echo This downloads official portable Python 3.12 (~10 MB) into .\runtime\
echo Audio plays natively via Windows winmm.dll (ZERO ffplay/ffmpeg needed!).
echo.

set "RT_DIR=%~dp0runtime"
set "PY_DIR=%RT_DIR%\python"
set "TMP_DIR=%RT_DIR%\_tmp"
if not exist "%PY_DIR%" mkdir "%PY_DIR%"
if not exist "%TMP_DIR%" mkdir "%TMP_DIR%"

REM Detect Windows CPU architecture (native ARM64 vs AMD64)
set "PY_URL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip"
if /I "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "PY_URL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-arm64.zip"
if /I "%PROCESSOR_ARCHITEW6432%"=="ARM64" set "PY_URL=https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-arm64.zip"

if exist "%PY_DIR%\pythonw.exe" goto :py_done

echo [1/1] Downloading official Python 3.12.8 embeddable zip - about 10 MB...
curl -L --fail --connect-timeout 15 --progress-bar "%PY_URL%" -o "%TMP_DIR%\py.zip"
if exist "%TMP_DIR%\py.zip" goto :py_extract
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -Uri '%PY_URL%' -OutFile '%TMP_DIR%\py.zip'"

:py_extract
if not exist "%TMP_DIR%\py.zip" goto :py_fail
echo       Extracting Python...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -Path '%TMP_DIR%\py.zip' -DestinationPath '%PY_DIR%' -Force"
if not exist "%PY_DIR%\pythonw.exe" goto :py_fail
echo [OK] Portable Python ready at %PY_DIR%
goto :cleanup

:py_fail
echo [ERR] Failed to download portable Python. Check network or proxy.
pause
exit /b 1

:py_done
echo [1/1] Portable Python already exists, skipping.

:cleanup
rmdir /S /Q "%TMP_DIR%" >nul 2>&1

echo.
echo [DONE] Portable runtime ready inside .\runtime\python\ (no ffmpeg needed!)
echo        Now double-click 1_Install_Plugin.bat to install and start.
echo.
pause
