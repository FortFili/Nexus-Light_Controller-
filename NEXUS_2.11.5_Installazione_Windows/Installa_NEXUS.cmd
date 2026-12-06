@echo off
setlocal
cd /d "%~dp0"
if not exist "App\main.py" (
  echo Estrai TUTTO lo ZIP in una cartella prima di avviare l'installazione.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Installa_NEXUS.ps1"
if errorlevel 1 (
  echo.
  echo Installazione non completata. Controlla il messaggio qui sopra.
  pause
  exit /b 1
)
echo.
echo NEXUS installato. Trovi l'icona sul desktop e nel menu Start.
pause
