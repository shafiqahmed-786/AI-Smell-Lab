param([string]$Url, [string]$Name = "service", [int]$TimeoutSec = 120)
$deadline = (Get-Date).AddSeconds($TimeoutSec)
while ((Get-Date) -lt $deadline) {
  try {
    $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
    if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 500) { Write-Host "[OK] $Name is up: $Url" -ForegroundColor Green; exit 0 }
  } catch { Start-Sleep -Seconds 1 }
}
Write-Host "[X] $Name did not respond within $TimeoutSec s: $Url" -ForegroundColor Red
exit 1
