@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -c "import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,13) and struct.calcsize('P')==8 else 1)"
if errorlevel 1 goto dependencias_generales
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --require-hashes -r requirements-lock-windows-py313.txt
if errorlevel 1 goto error
goto construir
:dependencias_generales
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-build.txt
if errorlevel 1 goto error
:construir
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed --name Migrival_Permisos --collect-all psycopg --collect-all psycopg_binary --collect-all reportlab --collect-submodules PIL main.py
if errorlevel 1 goto error
copy ".env.example" "dist\Migrival_Permisos\.env.example" >nul
copy ".env.example" "dist\Migrival_Permisos\.env" >nul
copy "LEEME.md" "dist\Migrival_Permisos\LEEME.md" >nul
echo Compilacion generada. Todavia debe validarse en Windows con el checklist.
echo Distribuya la carpeta completa dist\Migrival_Permisos y configure .env junto al EXE.
echo Esta compilacion no solicita elevacion administrativa.
pause
exit /b 0
:error
echo No se completo la compilacion. Revise el error y el manual tecnico.
pause
exit /b 1
