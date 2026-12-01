param([switch]$OhneBrowser)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath 'web/data/germany.json')) {
    throw 'Deutschland-Daten fehlen. Bitte zuerst die Aufbereitung aus README.md ausführen.'
}
$atlasUrl = 'http://127.0.0.1:8765'
$atlasReady = $false
$health = $null
try {
    $health = Invoke-RestMethod "$atlasUrl/api/health" -TimeoutSec 2
    $atlasReady = $health.status -eq 'ok' -and $health.routing -eq 'walking'
} catch { }
if ($null -ne $health -and -not $atlasReady) { throw 'Port 8765 wird von einer anderen Anwendung verwendet.' }
if (-not $atlasReady) {
    New-Item -ItemType Directory -Force -Path (Join-Path $PSScriptRoot '.local') | Out-Null
    $serverScript = Join-Path $PSScriptRoot 'scripts/serve.py'
    $serverProcess = Start-Process -FilePath (Get-Command python).Source -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -ArgumentList @("`"$serverScript`"", '--port', '8765') -RedirectStandardOutput (Join-Path $PSScriptRoot '.local/server.log') -RedirectStandardError (Join-Path $PSScriptRoot '.local/server-error.log') -PassThru
    $serverProcess.Id | Set-Content -LiteralPath (Join-Path $PSScriptRoot '.local/server.pid')
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $health = Invoke-RestMethod "$atlasUrl/api/health" -TimeoutSec 1
            if ($health.status -eq 'ok' -and $health.routing -eq 'walking') { $atlasReady = $true; break }
        } catch { }
        if ($serverProcess.HasExited) { break }
        Start-Sleep -Milliseconds 200
    }
}
if (-not $atlasReady) { throw 'Server konnte nicht gestartet werden. Details stehen in .local/server-error.log.' }
if (-not $OhneBrowser) { Start-Process $atlasUrl }
Write-Host "WohnRadiant läuft unter $atlasUrl"
