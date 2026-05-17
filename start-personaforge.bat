@echo off
setlocal

set "ROOT=%~dp0"
set "BACKEND_APP_DIR=%ROOT%backend"
set "PYTHON=D:\Anaconda\envs\personaforge\python.exe"
set "BACKEND_PORT=8000"
set "FRONTEND_PORT=5173"
set "PERSONAFORGE_DATABASE_PATH=data\personaforge.sqlite3"

cd /d "%ROOT%"

if not exist "%PYTHON%" (
  echo [PersonaForge] Python not found: %PYTHON%
  echo Please create or repair the Conda environment named personaforge.
  pause
  exit /b 1
)

if not exist "%ROOT%frontend\node_modules" (
  echo [PersonaForge] frontend\node_modules not found.
  echo Run this once first:
  echo   cd frontend
  echo   npm.cmd install
  pause
  exit /b 1
)

if not exist "%ROOT%data" (
  mkdir "%ROOT%data"
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort %BACKEND_PORT% -State Listen -ErrorAction SilentlyContinue) { exit 1 }"
if errorlevel 1 (
  echo [PersonaForge] Port %BACKEND_PORT% is already in use.
  echo Close the old backend window/process, then run this script again.
  pause
  exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort %FRONTEND_PORT% -State Listen -ErrorAction SilentlyContinue) { exit 1 }"
if errorlevel 1 (
  echo [PersonaForge] Port %FRONTEND_PORT% is already in use.
  echo Close the old frontend window/process, then run this script again.
  pause
  exit /b 1
)

echo [PersonaForge] Starting backend on http://127.0.0.1:%BACKEND_PORT%
start "PersonaForge Backend" cmd /k "cd /d ""%ROOT%"" && set ""PYTHONPATH=%BACKEND_APP_DIR%"" && set ""PERSONAFORGE_DATABASE_PATH=%PERSONAFORGE_DATABASE_PATH%"" && ""%PYTHON%"" -m uvicorn personaforge.main:create_app --factory --reload --app-dir ""%BACKEND_APP_DIR%"" --host 127.0.0.1 --port %BACKEND_PORT%"

echo [PersonaForge] Starting frontend on http://127.0.0.1:%FRONTEND_PORT%
start "PersonaForge Frontend" cmd /k "cd /d ""%ROOT%frontend"" && set ""VITE_API_BASE_URL=http://127.0.0.1:%BACKEND_PORT%"" && npm.cmd run dev -- --host 127.0.0.1 --port %FRONTEND_PORT%"

echo.
echo PersonaForge is starting.
echo Backend:  http://127.0.0.1:%BACKEND_PORT%
echo Frontend: http://127.0.0.1:%FRONTEND_PORT%
echo.
echo Wait until both windows finish loading, then open the Frontend URL.
pause
