@echo off
cd /d "%~dp0"
chcp 65001 >nul
python buat_admin.py
if errorlevel 1 (
    echo.
    echo Aplikasi berhenti karena error. Periksa pesan di atas.
    pause
)
