$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = "python"
$logDir = Join-Path $root "data"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$stdout = Join-Path $logDir "server.out.log"
$stderr = Join-Path $logDir "server.err.log"
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $python
$psi.Arguments = "run_server.py"
$psi.WorkingDirectory = $root
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$p = [System.Diagnostics.Process]::Start($psi)
Start-Sleep -Milliseconds 500
if ($p.HasExited) {
  Write-Host "Failed to start. Exit code: $($p.ExitCode)"
  Write-Host $p.StandardError.ReadToEnd()
  exit 1
}
"$($p.Id)" | Set-Content -Encoding ASCII (Join-Path $logDir "server.pid")
Write-Host "US Options Strategy Assistant started: http://127.0.0.1:8020"
