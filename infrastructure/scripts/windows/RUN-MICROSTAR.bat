@echo off
setlocal
for %%I in ("%~dp0..\..\..") do set "PROJECT_ROOT=%%~fI"
cd /d "%PROJECT_ROOT%"

set "START_SCRIPT=%PROJECT_ROOT%\infrastructure\scripts\Start-Microstar.ps1"
if not exist "%START_SCRIPT%" (
    echo [ERROR] Startup script was not found:
    echo %START_SCRIPT%
    pause
    exit /b 1
)

echo ================================================
echo       MICROSTAR INFORMATIQUE - RUN
echo ================================================
echo.

if /i "%~1"=="--rebuild" (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%START_SCRIPT%" -ForceRebuild
) else (
    powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%START_SCRIPT%"
)
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [ERROR] MICROSTAR startup failed. See logs\startup.log when available.
    pause
    exit /b %EXIT_CODE%
)

echo.
echo [ OK ] MICROSTAR is running. Docker Desktop must remain open.
echo Storefront: http://127.0.0.1:3000/
echo Admin:      http://127.0.0.1:3000/admin/login
echo Tip: run this launcher with --rebuild to force a full rebuild.
echo.
exit /b 0
