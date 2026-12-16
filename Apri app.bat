@echo off
rem Apre l'app (in alternativa al collegamento sul desktop)
if not exist "%~dp0.venv\Scripts\pythonw.exe" (
  echo Prima esegui Installa.bat
  pause
  exit /b 1
)
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app.py"
