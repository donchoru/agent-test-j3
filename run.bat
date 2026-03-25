@echo off
chcp 65001 >nul
cd /d %~dp0
call .venv\Scripts\activate.bat

if "%~1"=="" (
    set /p TARGET_DIR="Target directory: "
) else (
    set TARGET_DIR=%~1
)

python main.py "%TARGET_DIR%"
pause
