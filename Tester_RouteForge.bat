@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m unittest -v
  pause
  exit /b
)
where py >nul 2>nul
if %errorlevel% equ 0 (py -3 -m unittest -v) else (python -m unittest -v)
pause
