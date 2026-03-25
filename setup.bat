@echo off
chcp 65001 >nul
echo ============================================
echo  Code Agent Setup
echo ============================================
echo.

if not exist .venv (
    echo [1/3] Creating virtual environment...
    python -m venv .venv
) else (
    echo [1/3] .venv already exists - skip
)

echo [2/3] Installing packages...
call .venv\Scripts\activate.bat
pip install -r requirements.txt --quiet --trusted-host pypi.org --trusted-host files.pythonhosted.org

echo [3/3] Checking .env...
if not exist .env (
    copy .env.example .env
    echo .env.example copied to .env
) else (
    echo .env already exists - skip
)

echo.
echo ============================================
echo  Setup complete!
echo  Run: .venv\Scripts\activate
echo       python main.py [target_directory]
echo  Or:  run.bat [target_directory]
echo ============================================
pause
