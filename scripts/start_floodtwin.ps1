param(
    [ValidateSet('Production', 'Development')][string]$Mode = 'Production',
    [switch]$SmokeTest
)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$frontendRoot = Join-Path $projectRoot 'frontend'
$condaCommand = Get-Command conda.exe -ErrorAction SilentlyContinue
$condaPath = if ($condaCommand) { $condaCommand.Source } else { Join-Path $env:USERPROFILE 'miniforge3\Scripts\conda.exe' }
if (-not (Test-Path -LiteralPath $condaPath)) { throw 'Conda was not found. Install Miniforge or add conda.exe to PATH.' }
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npmCommand) { throw 'npm.cmd was not found. Install Node.js and reopen PowerShell.' }
if (-not (Test-Path -LiteralPath (Join-Path $frontendRoot 'node_modules'))) { throw 'Frontend packages missing. Run npm.cmd ci in frontend.' }

& $condaPath run --no-capture-output -n floodtwin python -c 'import fastapi,rasterio,networkx'
if ($LASTEXITCODE -ne 0) { throw 'The floodtwin Conda environment is missing or broken.' }
Write-Host 'FloodTwin Python environment ready.'

function Test-LocalPort([int]$Port) {
    $client = [System.Net.Sockets.TcpClient]::new()
    try { $client.Connect('127.0.0.1', $Port); return $true }
    catch { return $false }
    finally { $client.Dispose() }
}
function Get-ListeningPid([int]$Port) {
    $pattern = '^\s*TCP\s+127\.0\.0\.1:' + $Port + '\s+\S+\s+LISTENING\s+(\d+)\s*$'
    foreach ($line in (& netstat.exe -ano)) {
        if ($line -match $pattern) { return [int]$Matches[1] }
    }
    return $null
}
if (Test-LocalPort 8000) { throw 'Port 8000 is occupied. Stop or reconfigure the existing service; this script will not kill it.' }
if ($Mode -eq 'Development' -and (Test-LocalPort 5173)) { throw 'Port 5173 is occupied. Stop or reconfigure the existing service; this script will not kill it.' }

if ($Mode -eq 'Production') {
    Push-Location $frontendRoot
    try {
        & $npmCommand.Source run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend production build failed.' }
    } finally { Pop-Location }
}
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot '.env'))) { Write-Warning 'No .env file; Gemini chat may be unavailable. Other local tools can still run.' }

function Wait-Http([string]$Url) {
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) { return }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    throw "Service did not become ready: $Url"
}

$started = @()
$ownedListenerPids = @()
$launchTime = Get-Date
try {
    $backend = Start-Process -FilePath $condaPath -ArgumentList @('run', '--no-capture-output', '-n', 'floodtwin', 'python', '-m', 'uvicorn', 'backend.api.main:app', '--host', '127.0.0.1', '--port', '8000') -WorkingDirectory $projectRoot -PassThru -WindowStyle Hidden
    $started += $backend
    Wait-Http 'http://127.0.0.1:8000/health'
    $backendPid = Get-ListeningPid 8000
    if (-not $backendPid) { throw 'Backend HTTP endpoint worked, but no local listener PID could be verified.' }
    $ownedListenerPids += $backendPid
    if ($Mode -eq 'Development') {
        $frontend = Start-Process -FilePath $npmCommand.Source -ArgumentList @('run', 'dev') -WorkingDirectory $frontendRoot -PassThru -WindowStyle Hidden
        $started += $frontend
        Wait-Http 'http://127.0.0.1:5173/'
        $frontendPid = Get-ListeningPid 5173
        if (-not $frontendPid) { throw 'Vite responded, but no local listener PID could be verified.' }
        $ownedListenerPids += $frontendPid
        Write-Host 'FloodTwin development: http://127.0.0.1:5173/'
    } else {
        Wait-Http 'http://127.0.0.1:8000/'
        Write-Host 'FloodTwin production build: http://127.0.0.1:8000/'
    }
    Write-Host 'Backend health: http://127.0.0.1:8000/health'
    if (-not $SmokeTest) { Read-Host 'Press Enter to stop FloodTwin' | Out-Null }
} finally {
    foreach ($listenerPid in $ownedListenerPids) {
        $listenerProcess = Get-Process -Id $listenerPid -ErrorAction SilentlyContinue
        if ($listenerProcess -and $listenerProcess.StartTime -ge $launchTime.AddSeconds(-2)) {
            Stop-Process -Id $listenerPid -Force -ErrorAction SilentlyContinue
        }
    }
    foreach ($process in $started) {
        $process.Refresh()
        if (-not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
    }
    Write-Host 'FloodTwin launcher stopped its own processes.'
}
