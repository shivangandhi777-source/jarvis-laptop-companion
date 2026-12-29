@echo off
rem JARVIS laptop companion: starts in the background, no console window.
cd /d "%~dp0"
where pythonw >nul 2>&1
if errorlevel 1 (
  echo Python is not installed. Install it from python.org, tick "Add Python to PATH", then run this again.
  pause
  exit /b 1
)
start "" pythonw "%~dp0jarvis_companion.py"
