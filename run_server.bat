@echo off
title UI Automation Engine — API Server
echo.
echo ============================================================
echo   Starting UI Control Execution Engine (FastAPI Server)
echo   URL: http://127.0.0.1:8000
echo   Docs: http://127.0.0.1:8000/docs
echo ============================================================
echo.

if not exist venv (
    echo [ERROR] Virtual environment not found.
    echo         Please run setup.bat first.
    pause & exit /b 1
)

echo   Press Ctrl+C to stop the server.
echo.
venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
pause
