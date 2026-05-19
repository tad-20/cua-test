@echo off
title UI Automation Engine — Demo
echo.
echo ============================================================
echo   UI Automation Demo: Open, Modify, and Hide a File
echo ============================================================
echo.
echo   IMPORTANT: Do NOT move the mouse or click anything
echo   during the demo. The automation will control the screen.
echo.
echo   Press any key to start...
pause >nul

if not exist venv (
    echo [ERROR] Virtual environment not found.
    echo         Please run setup.bat first.
    pause & exit /b 1
)

venv\Scripts\python.exe demo_hide_file.py
echo.
pause
