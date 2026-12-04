# Crucible one-shot entrypoint for Windows PowerShell (no make / bash needed).
#   .\run.ps1                 preflight + regenerate tasks + Harbor runs + report (replay mode, no API key)
#   .\run.ps1 -SkipHarbor     skip the (slow) official Harbor runs
#   .\run.ps1 -Live           call the Anthropic API on cache misses (needs $env:ANTHROPIC_API_KEY)
# If scripts are blocked:  powershell -ExecutionPolicy Bypass -File .\run.ps1
param([switch]$SkipHarbor, [switch]$Live)
$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'

function Test-Py([string[]]$cmd) {
    try {
        $exe = $cmd[0]; $rest = @(); if ($cmd.Length -gt 1) { $rest = $cmd[1..($cmd.Length - 1)] }
        & $exe @rest -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

$venvPy = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if ((Test-Path $venvPy) -and -not (Test-Py @($venvPy))) {
    Write-Host 'Existing .venv is older than Python 3.12; recreating it.'
    Remove-Item -Recurse -Force (Join-Path $PSScriptRoot '.venv')
}
if (-not (Test-Path $venvPy)) {
    $candidates = @(@('py', '-3.12'), @('py', '-3.13'), @('py', '-3'), @('python3.12'), @('python'), @('python3'))
    $base = $null
    foreach ($c in $candidates) { if (Test-Py $c) { $base = $c; break } }
    if ($null -eq $base) {
        throw 'Python 3.12+ not found. Install it (python.org or `winget install Python.Python.3.12`) and re-run.'
    }
    Write-Host "Creating .venv with: $($base -join ' ')"
    $exe = $base[0]; $rest = @(); if ($base.Length -gt 1) { $rest = $base[1..($base.Length - 1)] }
    & $exe @rest -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
}

& $venvPy -m pip install -q --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'pip install failed (check network / proxy)' }

# Docker Desktop is often installed but not running: start it and wait for the engine.
function Test-DockerEngine {
    try { docker info --format '{{.ServerVersion}}' *> $null; return ($LASTEXITCODE -eq 0) } catch { return $false }
}
if (-not (Test-DockerEngine)) {
    $dd = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $dd) {
        Write-Host 'Docker engine is not running; starting Docker Desktop (waiting up to 4 minutes)...'
        Start-Process -FilePath $dd | Out-Null
        $deadline = (Get-Date).AddMinutes(4)
        while (-not (Test-DockerEngine) -and (Get-Date) -lt $deadline) { Start-Sleep -Seconds 5 }
        if (Test-DockerEngine) { Write-Host 'Docker engine is up.' -ForegroundColor Green }
    }
}

& $venvPy -m crucible doctor
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed: fix the FAIL lines above and re-run.' }

$mode = if ($Live) { '--live' } else { '--replay' }
& $venvPy -m crucible generate $mode
if ($LASTEXITCODE -ne 0) { throw "generate failed (exit $LASTEXITCODE); see validation\logs\pipeline.jsonl" }
if (-not $SkipHarbor) {
    & $venvPy -m crucible harbor
    if ($LASTEXITCODE -ne 0) { throw "harbor runs failed (exit $LASTEXITCODE)" }
}
& $venvPy -m crucible report $mode
if ($LASTEXITCODE -ne 0) { throw 'report failed' }

git diff --exit-code --stat -- tasks/
if ($LASTEXITCODE -eq 0) { Write-Host 'tasks/ reproduced byte-for-byte' -ForegroundColor Green }
else { Write-Warning 'tasks/ differ from the committed version (see git diff above)' }
