# Collega il launcher del pacchetto completo senza spostare il runtime.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$target = Join-Path $root 'NEXUS_Light_Controller.exe'
if (-not (Test-Path $target)) { throw 'Eseguibile NEXUS non trovato.' }
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $desktop 'NEXUS Light Controller.lnk'))
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = $root
$shortcut.IconLocation = (Join-Path $root 'nexus.ico') + ',0'
$shortcut.Description = 'NEXUS Light Controller - sviluppato da Filippo Grosso'
$shortcut.Save()
Write-Host 'Collegamento NEXUS creato sul Desktop.'
