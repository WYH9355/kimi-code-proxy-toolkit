# 创建桌面快捷方式：Kimi Code Canary -> kimi-kernel\start-kimi.cmd
$root = Split-Path -Parent $PSScriptRoot
$cmd = Join-Path $root 'kimi-kernel\start-kimi.cmd'
$exe = Join-Path $env:LOCALAPPDATA 'Programs\Kimi Code Canary\Kimi Code Canary.exe'
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Kimi Code Canary.lnk'))
$lnk.TargetPath = $cmd
$lnk.WorkingDirectory = Join-Path $root 'kimi-kernel'
$lnk.WindowStyle = 7
if (Test-Path $exe) { $lnk.IconLocation = "$exe,0" }
$lnk.Description = 'Kimi Code Canary (dedicated concord kernel 17890)'
$lnk.Save()
Write-Output "OK: $cmd"
