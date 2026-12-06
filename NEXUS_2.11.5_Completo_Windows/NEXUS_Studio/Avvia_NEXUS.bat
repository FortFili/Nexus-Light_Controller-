@echo off
cd /d "%~dp0"
if not exist "runtime\python.exe" (echo Runtime mancante. Estrai tutto lo ZIP. & pause & exit /b 1)
"runtime\python.exe" main.py %*
if errorlevel 1 pause
