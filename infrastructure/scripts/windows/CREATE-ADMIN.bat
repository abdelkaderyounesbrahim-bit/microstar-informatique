@echo off
setlocal EnableExtensions

rem Resolve the project root without a trailing backslash. A quoted path that ends
rem in " can be parsed incorrectly by some Windows command-line runtimes.
for %%I in ("%~dp0..\..\..") do set "PROJECT_ROOT=%%~fI"
set "ENV_FILE=%PROJECT_ROOT%\.env"
set "COMPOSE_FILE=%PROJECT_ROOT%\infrastructure\docker-compose.yml"
set "PROJECT_NAME=microstar-store"

 echo ================================================
 echo      MICROSTAR - CREATE FIRST ADMIN
 echo ================================================
 echo.

if not exist "%COMPOSE_FILE%" (
    echo [ERROR] Docker Compose file was not found:
    echo "%COMPOSE_FILE%"
    goto :failed
)

if not exist "%ENV_FILE%" (
    echo [ERROR] .env file was not found in the project root:
    echo "%ENV_FILE%"
    echo Run RUN-MICROSTAR.bat once to prepare the environment first.
    goto :failed
)

where docker >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker CLI was not found. Install or start Docker Desktop.
    goto :failed
)

docker info >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Docker engine is not running. Start Docker Desktop, then retry.
    goto :failed
)

 echo [ MICROSTAR ] Checking the backend container...

docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" exec -T backend python -c "print('Backend container is ready')" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Backend is not running or is not ready.
    echo Start MICROSTAR with RUN-MICROSTAR.bat, then retry this tool.
    echo.
    docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" ps
    echo.
    docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" logs --tail 40 backend
    goto :failed
)

 echo.
 echo [ MICROSTAR ] Create the first administrator account.
 echo Enter a strong password when prompted. The password input is hidden.
 echo.

docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" --profile tools run --rm admin-cli create-admin --username owner
if errorlevel 1 (
    echo.
    echo [ERROR] Admin creation failed. Check the backend logs below.
    docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" logs --tail 60 db-migrate backend
    goto :failed
)

echo.
echo [ OK ] Administrator account created successfully.
echo Login: http://127.0.0.1:3000/admin/login
echo.
pause
endlocal
exit /b 0

:failed
echo.
echo [ERROR] Could not create the admin. Your database volumes were not modified.
echo Do not run docker compose down -v.
echo.
pause
endlocal
exit /b 1
