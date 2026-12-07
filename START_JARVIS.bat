@echo off
title JARVIS AI Assistant
cd /d "%~dp0"

echo ===================================================
echo             STARTING J.A.R.V.I.S.
echo ===================================================
echo.

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" app.py
) else if exist ".venv\Scripts\python.exe" (
    start "" ".venv\Scripts\python.exe" app.py
) else (
    start "" pythonw.exe app.py
)
