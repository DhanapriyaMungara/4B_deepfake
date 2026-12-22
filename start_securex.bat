@echo off
REM =========================================================
REM SECUREX WINDOWS STARTUP SCRIPT
REM Uses the canonical root virtual environment (.\venv)
REM Backend : http://127.0.0.1:8000 (Docs: /docs)
REM Frontend: http://127.0.0.1:5500
REM =========================================================

cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Root virtual environment not found at .\venv\
    echo Please create it or activate the correct Python 3.13 environment.
    pause
    exit /b 1
)

echo Starting SecureX FastAPI Backend at http://127.0.0.1:8000 ...
start "SecureX Backend (FastAPI)" cmd /k "cd /d ""%~dp0backend"" && ""%~dp0venv\Scripts\python.exe"" -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

echo Starting SecureX Frontend Server at http://127.0.0.1:5500 ...
start "SecureX Frontend" cmd /k "cd /d ""%~dp0frontend"" && ""%~dp0venv\Scripts\python.exe"" -m http.server 5500 --bind 127.0.0.1"

echo.
echo SecureX is starting!
echo   Frontend : http://127.0.0.1:5500
echo   Backend  : http://127.0.0.1:8000
echo   API Docs : http://127.0.0.1:8000/docs
echo.
pause
