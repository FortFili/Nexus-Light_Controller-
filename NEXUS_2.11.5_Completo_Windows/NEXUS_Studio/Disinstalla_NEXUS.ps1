$ErrorActionPreference='Stop'
$root=Split-Path -Parent $MyInvocation.MyCommand.Path
$reg='HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\NEXUSLightController'
try {
    Write-Host 'Chiudi NEXUS prima di disinstallare.'
    $desktop=[Environment]::GetFolderPath('DesktopDirectory')
    $startMenu=Join-Path ([Environment]::GetFolderPath('Programs')) 'NEXUS Light Controller'
    Remove-Item -LiteralPath (Join-Path $desktop 'NEXUS Light Controller.lnk') -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $startMenu -Force -Recurse -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $reg -Force -Recurse -ErrorAction SilentlyContinue
    # Do not remove %APPDATA%\NexusLight: that contains user settings/keys.
    $runner=Join-Path $env:TEMP ('nexus-remove-'+[guid]::NewGuid().ToString('N')+'.cmd')
    $contents='@echo off' + "`r`n" + 'timeout /t 2 /nobreak >nul' + "`r`n" + 'rmdir /s /q "'+$root+'"' + "`r`n" + 'del "%~f0"' + "`r`n"
    [System.IO.File]::WriteAllText($runner,$contents,[System.Text.Encoding]::ASCII)
    Start-Process -FilePath $env:ComSpec -ArgumentList ('/c "'+$runner+'"') -WindowStyle Hidden
    Write-Host 'Disinstallazione avviata. Profili, scene e reti Wi-Fi restano salvati.'
} catch {
    Write-Error ('Disinstallazione non completata: '+$_.Exception.Message)
}
