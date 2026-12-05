@echo off
title Warren Desktop App
cd /d "%~dp0\..\.."
"%LOCALAPPDATA%\Python\bin\python.exe" "%~dp0app.py"
if errorlevel 1 (
    echo.
    echo [Warren] App exited with an error. Press any key to close...
    pause >nul
)

