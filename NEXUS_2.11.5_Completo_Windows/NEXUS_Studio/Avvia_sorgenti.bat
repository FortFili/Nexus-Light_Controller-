@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
where py >nul 2>nul
if errorlevel 1 goto pythonpath
py -3.12 -m venv .venv 2>nul
if exist ".venv\Scripts\python.exe" goto deps
py -3.11 -m venv .venv 2>nul
if exist ".venv\Scripts\python.exe" goto deps
:pythonpath
python -m venv .venv
if errorlevel 1 goto failure
:deps
if exist ".venv\nexus-deps-2" goto launch
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failure
type nul > ".venv\nexus-deps-2"
:launch
".venv\Scripts\python.exe" main.py %*
if errorlevel 1 goto failure
exit /b 0
:failure
echo Controlla il messaggio qui sopra. Usa Python 3.11 o 3.12 a 64 bit.
pause
exit /b 1
