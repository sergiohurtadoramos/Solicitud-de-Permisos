@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto error
if not exist ".env" copy ".env.example" ".env" >nul
if errorlevel 1 goto error
start "" ".venv\Scripts\pythonw.exe" "main.py"
exit /b 0
:error
echo Revise Python, la conexion a Internet y los pasos de LEEME.md.
pause
exit /b 1
