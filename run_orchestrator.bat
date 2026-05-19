@echo off
title UI Automation Engine — Orchestrator (VLM Loop)
echo.
echo ============================================================
echo   UI Automation Orchestrator — Phase 2 VLM Loop
echo ============================================================
echo.

if not exist venv (
    echo [ERROR] Virtual environment not found.
    echo         Please run setup.bat first.
    pause & exit /b 1
)

:: ── Check API key is set ─────────────────────────────────────
for /f "tokens=2 delims==" %%v in ('type config.json ^| findstr /i "provider"') do set PROVIDER=%%v

echo [INFO] VLM Provider: %PROVIDER%
echo.
echo [INFO] Make sure you have set your API key:
echo        For Gemini : set GOOGLE_API_KEY=your_key_here
echo        For OpenAI : set OPENAI_API_KEY=your_key_here
echo.
echo [INFO] Also ensure run_server.bat is running in another window.
echo.

set /p TASK="Enter task description: "
if "%TASK%"=="" (
    echo [ERROR] Task cannot be empty.
    pause & exit /b 1
)

echo.
echo [Starting orchestrator...]
echo.
venv\Scripts\python.exe orchestrator.py %TASK%
echo.
pause
