@echo off
setlocal
cd /d "%~dp0"
echo NEXUS - Avvio diagnostico
if not exist "runtime\python.exe" (
  echo ERRORE: runtime python.exe mancante; reinstallare NEXUS.
  pause
  exit /b 1
)
set "QT_PLUGIN_PATH=%~dp0runtime\Lib\site-packages\PySide6\plugins"
set "QT_QPA_PLATFORM_PLUGIN_PATH=%~dp0runtime\Lib\site-packages\PySide6\plugins\platforms"
set "QT_QPA_PLATFORM=windows"
set "PYTHONNOUSERSITE=1"
"%~dp0runtime\python.exe" "%~dp0main.py" %*
echo.
echo Se sopra compare un errore, mandane una foto.
echo Log aggiuntivo: %%LOCALAPPDATA%%\NexusLight\avvio_installed.log
pause
