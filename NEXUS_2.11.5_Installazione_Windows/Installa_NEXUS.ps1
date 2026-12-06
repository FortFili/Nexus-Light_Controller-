# NEXUS Light Controller – installazione per utente corrente (Windows 10/11).
# Non richiede privilegi di amministratore.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$source = Join-Path $here 'App'
$parent = Join-Path $env:LOCALAPPDATA 'Programs'
$dest = Join-Path $parent 'NEXUS Light Controller'
$stage = Join-Path $parent ('NEXUS-install-' + [guid]::NewGuid().ToString('N'))
$backup = Join-Path $parent ('NEXUS-backup-' + [guid]::NewGuid().ToString('N'))
$uninstallReg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\NEXUSLightController'

function Assert-Installation([string] $root) {
    foreach ($file in @('main.py','NEXUS_Light_Controller.exe','nexus.ico','NEXUS_Logo_Desktop_2112.ico','nexus_icon.png',
                        'runtime\pythonw.exe','runtime\Lib\site-packages\PySide6\plugins\platforms\qwindows.dll')) {
        $target = Join-Path $root $file
        if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
            throw "File necessario non trovato: $file. Estrai prima tutto lo ZIP."
        }
    }
}
function Create-NexusShortcut([string] $where,[string] $target,[string] $folder) {
    if (-not (Test-Path -LiteralPath $where -PathType Container)) {
        New-Item -ItemType Directory -Path $where -Force | Out-Null
    }
    $shell = New-Object -ComObject WScript.Shell
    $lnk = $shell.CreateShortcut((Join-Path $where 'NEXUS Light Controller.lnk'))
    $lnk.TargetPath = $target
    $lnk.WorkingDirectory = $folder
    $lnk.IconLocation = ((Join-Path $folder 'NEXUS_Logo_Desktop_2112.ico') + ',0')
    $lnk.Description = 'NEXUS Light Controller - sviluppato da Filippo Grosso'
    $lnk.Save()
}

try {
    if ([string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {throw 'LOCALAPPDATA non disponibile.'}
    Write-Host 'NEXUS Light Controller - Installazione desktop' -ForegroundColor Cyan
    Write-Host 'Chiudi NEXUS se e aperto. Non vengono cancellati Wi-Fi, profili e scene.'
    Assert-Installation $source
    New-Item -ItemType Directory -Path $parent -Force | Out-Null
    New-Item -ItemType Directory -Path $stage -Force | Out-Null
    Write-Host 'Copia dei file dell applicazione...'
    Copy-Item -Path (Join-Path $source '*') -Destination $stage -Recurse -Force
    Assert-Installation $stage
    # Keep a reversible copy of the previous installed version during upgrade.
    if (Test-Path -LiteralPath $dest) {
        Move-Item -LiteralPath $dest -Destination $backup -ErrorAction Stop
    }
    try {
        Move-Item -LiteralPath $stage -Destination $dest -ErrorAction Stop
    } catch {
        if (Test-Path -LiteralPath $backup) {
            Move-Item -LiteralPath $backup -Destination $dest -ErrorAction SilentlyContinue
        }
        throw
    }
    $exe = Join-Path $dest 'NEXUS_Light_Controller.exe'
    $desktop = [Environment]::GetFolderPath('DesktopDirectory')
    if ([string]::IsNullOrWhiteSpace($desktop)) {
        $desktop = Join-Path $env:USERPROFILE 'Desktop'
    }
    Write-Host 'Creo il collegamento NEXUS sul desktop...'
    Create-NexusShortcut $desktop $exe $dest
    $startMenu = [Environment]::GetFolderPath('Programs')
    Create-NexusShortcut (Join-Path $startMenu 'NEXUS Light Controller') $exe $dest
    New-Item -Path $uninstallReg -Force | Out-Null
    $uninstaller = Join-Path $dest 'Disinstalla_NEXUS.ps1'
    $pwsh = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $uninstallCommand = '"' + $pwsh + '" -NoProfile -ExecutionPolicy Bypass -File "' + $uninstaller + '"'
    New-ItemProperty -Path $uninstallReg -Name 'DisplayName' -Value 'NEXUS Light Controller' -PropertyType String -Force | Out-Null
    New-ItemProperty -Path $uninstallReg -Name 'DisplayVersion' -Value '2.11.2' -PropertyType String -Force | Out-Null
    New-ItemProperty -Path $uninstallReg -Name 'Publisher' -Value 'Filippo Grosso' -PropertyType String -Force | Out-Null
    New-ItemProperty -Path $uninstallReg -Name 'InstallLocation' -Value $dest -PropertyType String -Force | Out-Null
    New-ItemProperty -Path $uninstallReg -Name 'DisplayIcon' -Value (Join-Path $dest 'NEXUS_Logo_Desktop_2112.ico') -PropertyType String -Force | Out-Null
    New-ItemProperty -Path $uninstallReg -Name 'UninstallString' -Value $uninstallCommand -PropertyType String -Force | Out-Null
    New-ItemProperty -Path $uninstallReg -Name 'NoModify' -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path $uninstallReg -Name 'NoRepair' -Value 1 -PropertyType DWord -Force | Out-Null
    if (Test-Path -LiteralPath $backup) {
        try {Remove-Item -LiteralPath $backup -Recurse -Force -ErrorAction Stop}
        catch {Write-Warning 'La vecchia installazione non si e potuta eliminare; e stata lasciata una copia di backup.'}
    }
    Write-Host 'INSTALLAZIONE COMPLETATA' -ForegroundColor Green
    Write-Host ('Percorso: ' + $dest)
    Write-Host ('Desktop: ' + (Join-Path $desktop 'NEXUS Light Controller.lnk'))
    Write-Host 'Ora avvio NEXUS...'
    Start-Process -FilePath $exe -WorkingDirectory $dest
    exit 0
} catch {
    Write-Host ('ERRORE INSTALLAZIONE: ' + $_.Exception.Message) -ForegroundColor Red
    Write-Host 'Chiudi NEXUS e ripeti. Se necessario usa Diagnostica_NEXUS.cmd.'
    if (Test-Path -LiteralPath $stage) {Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue}
    exit 1
}
