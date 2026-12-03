@echo off
cd /d "%~dp0"
chcp 65001 >nul
python setup_database.py --stop
echo.
pause
