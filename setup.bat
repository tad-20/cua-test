@echo off
setlocal EnableDelayedExpansion
title UI Automation Engine — Setup

echo.
echo ============================================================
echo   UI Automation Engine — First-Time Setup
echo ============================================================
echo.

:: ── 1. Check Python is available ────────────────────────────
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python was not found in PATH.
    echo.
    echo   Please install Python 3.11+ from:
    echo   https://www.python.org/downloads/
    echo.
    echo   IMPORTANT: During install, check the box:
    echo   "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

:: ── 2. Check Python version is 3.9 or higher ────────────────
for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
for /f "tokens=1,2 delims=." %%a in ("!PYVER!") do (
    set PYMAJ=%%a
    set PYMIN=%%b
)
if !PYMAJ! LSS 3 (
    echo [ERROR] Python 3.9+ is required. Found: !PYVER!
    pause & exit /b 1
)
if !PYMAJ! EQU 3 if !PYMIN! LSS 9 (
    echo [ERROR] Python 3.9+ is required. Found: !PYVER!
    pause & exit /b 1
)
echo [OK] Python !PYVER! detected.

:: ── 3. Check SSL works (critical — install fails without it) ─
python -c "import ssl" >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python's SSL module is not working.
    echo.
    echo   This usually means Python was installed without OpenSSL.
    echo   Please reinstall Python from https://www.python.org/downloads/
    echo   and ensure you use the standard Windows installer (64-bit).
    echo.
    pause & exit /b 1
)
echo [OK] SSL module available.

:: ── 4. Create virtual environment ────────────────────────────
if exist venv (
    echo [OK] Virtual environment already exists. Skipping creation.
) else (
    echo [..] Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause & exit /b 1
    )
    echo [OK] Virtual environment created.
)

:: ── 5. Install dependencies ───────────────────────────────────
echo [..] Installing dependencies (this may take 1-2 minutes)...
venv\Scripts\python.exe -m pip install --upgrade pip --quiet
venv\Scripts\python.exe -m pip install -r requirements.txt --quiet

if %errorlevel% neq 0 (
    echo [ERROR] pip install failed. Check your internet connection.
    pause & exit /b 1
)
echo [OK] All dependencies installed.

:: ── 6. Create Messy Folder with demo files ───────────────────
if not exist "Messy Folder" mkdir "Messy Folder"
if not exist "Messy Folder\invoice_jan.txt"  echo Invoice 101 - Amount: $500  > "Messy Folder\invoice_jan.txt"
if not exist "Messy Folder\invoice_feb.txt"  echo Invoice 102 - Amount: $200  > "Messy Folder\invoice_feb.txt"
if not exist "Messy Folder\notes.txt"        echo Meeting notes - Q1 Review   > "Messy Folder\notes.txt"
if not exist "Messy Folder\random.txt"       echo Random text file            > "Messy Folder\random.txt"
echo [OK] Demo folder and sample files ready.

echo.
echo ============================================================
echo   SETUP COMPLETE
echo ============================================================
echo.
echo   Next steps:
echo     1. Start the API server:  run_server.bat
echo     2. Run the full demo:     run_demo.bat
echo     3. Run tests:             run_tests.bat
echo.
pause
