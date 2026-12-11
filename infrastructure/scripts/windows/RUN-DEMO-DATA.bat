@echo off
setlocal EnableExtensions
for %%I in ("%~dp0..\..\..") do set "PROJECT_ROOT=%%~fI"
cd /d "%PROJECT_ROOT%"

set "COMPOSE_FILE=%PROJECT_ROOT%\infrastructure\docker-compose.yml"
set "ENV_FILE=%PROJECT_ROOT%\.env"
set "PROJECT_NAME=microstar-store"

echo ================================================
echo       MICROSTAR - LOAD STORE SAMPLE DATA
echo ================================================
echo.

if not exist "%COMPOSE_FILE%" (
  echo [ERROR] Project files were not found. Run this file from infrastructure/scripts/windows.
  goto :failed
)
if not exist "%ENV_FILE%" (
  echo [ERROR] .env was not found. Run RUN-MICROSTAR.bat once to prepare the environment.
  goto :failed
)

where docker >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Docker CLI is not installed or is not in PATH.
  goto :failed
)

docker info >nul 2>&1
if errorlevel 1 (
  echo [MICROSTAR] Trying to start Docker Desktop...
  docker desktop start >nul 2>&1
  for /L %%N in (1,1,45) do (
    docker info >nul 2>&1 && goto :docker_ready
    timeout /t 2 /nobreak >nul
  )
  echo [ERROR] Docker Engine did not become ready. Open Docker Desktop and retry.
  goto :failed
)

:docker_ready
echo [OK] Docker Engine is ready.
echo [MICROSTAR] Starting database, cache, backend and storefront using existing images...
docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" up -d --no-build db redis backend frontend
if errorlevel 1 (
  echo.
  echo [ERROR] Could not start the existing containers.
  echo Run RUN-MICROSTAR.bat first to build and start the project, then run this file again.
  goto :failed
)

echo [MICROSTAR] Waiting for the backend to become ready...
set "BACKEND_READY=0"
for /L %%N in (1,1,45) do (
  docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" exec -T backend python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)" >nul 2>&1
  if not errorlevel 1 (
    set "BACKEND_READY=1"
    goto :seed
  )
  timeout /t 2 /nobreak >nul
)
echo [ERROR] Backend did not become healthy. Check logs with:
echo docker compose -p microstar-store logs backend
goto :failed

:seed
echo [OK] Backend is ready.
docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" exec -T backend python -c "import backend.app.seed_demo" >nul 2>&1
if errorlevel 1 (
  echo [ERROR] The backend image does not contain the demo loader yet.
  echo Run RUN-MICROSTAR.bat --rebuild once, then run this file again.
  goto :failed
)
echo [MICROSTAR] Loading sample products, categories, campaigns, offers, bundles, articles and orders...
docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" exec -T backend python -m backend.app.seed_demo
if errorlevel 1 (
  echo.
  echo [ERROR] Sample data could not be loaded. Existing store data was not deleted.
  goto :failed
)

echo.
echo [OK] Sample storefront data has been loaded.
echo [MICROSTAR] Waiting for the storefront page...
for /L %%N in (1,1,30) do (
  docker compose --project-directory "%PROJECT_ROOT%" --env-file "%ENV_FILE%" -f "%COMPOSE_FILE%" -p "%PROJECT_NAME%" exec -T frontend node -e "fetch('http://127.0.0.1:3000/').then(r=>process.exit(r.status<500?0:1)).catch(()=>process.exit(1))" >nul 2>&1
  if not errorlevel 1 goto :open_store
  timeout /t 2 /nobreak >nul
)
echo [WARNING] Frontend did not respond yet. The data was loaded successfully.
echo Start or inspect the frontend container before opening the store.
:open_store
echo Storefront: http://127.0.0.1:3000/
echo Admin:      http://127.0.0.1:3000/admin/login
echo.
start "" "http://127.0.0.1:3000/"
echo You can open the store now. Keep Docker Desktop running.
echo This loader is safe to run again: it inserts missing sample records only.
echo NOTE: Prices are illustrative and sample customer orders must never be contacted.
echo.
pause
exit /b 0

:failed
echo.
echo [ERROR] Sample data loader stopped. Your database and Docker volumes were not deleted.
echo Do NOT run docker compose down -v.
echo.
pause
exit /b 1
