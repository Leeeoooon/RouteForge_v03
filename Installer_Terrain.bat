@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m pip install -r requirements-terrain.txt
  pause
  exit /b
)
where py >nul 2>nul
if %errorlevel% equ 0 (py -3 -m pip install -r requirements-terrain.txt) else (python -m pip install -r requirements-terrain.txt)
pause
