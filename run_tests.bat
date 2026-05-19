@echo off
title UI Automation Engine — Tests
echo.
echo ============================================================
echo   Running Test Suite
echo   NOTE: Requires the API server to be running.
echo   Start it in another window with: run_server.bat
echo ============================================================
echo.

if not exist venv (
    echo [ERROR] Virtual environment not found.
    echo         Please run setup.bat first.
    pause & exit /b 1
)

venv\Scripts\python.exe test_server.py
echo.
pause
