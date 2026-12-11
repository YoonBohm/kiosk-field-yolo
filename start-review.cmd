@echo off
setlocal
cd /d "%~dp0"
set "REVIEW_PY=%~dp0.venv\Scripts\python.exe"
if not exist "%REVIEW_PY%" set "REVIEW_PY=%USERPROFILE%\Documents\Codex\2026-11-19\r\work\kiosk-env\Scripts\python.exe"
if not exist "%REVIEW_PY%" (
  echo Set up the Python environment as described in README.md.
  pause
  exit /b 1
)
"%REVIEW_PY%" review.py
if errorlevel 1 pause
