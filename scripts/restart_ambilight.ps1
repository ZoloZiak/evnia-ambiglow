# Restart the Ambilight daemon exactly like the HKCU Run autostart does (hidden, single instance).
$ErrorActionPreference = 'Continue'
$old = @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'evnia-vlc-ambiglow.*ambilight\.py' -and $_.Name -like 'python*' })
foreach ($p in $old) { taskkill.exe /F /T /PID $p.ProcessId | Out-Null; "KILLED_TREE=$($p.ProcessId)" }
Start-Sleep -Seconds 2
$vbs = Join-Path $PSScriptRoot 'ambilight_hidden.vbs'
Start-Process -FilePath "$env:WINDIR\System32\wscript.exe" -ArgumentList '//B', '//NoLogo', "`"$vbs`""
"LAUNCHED"
