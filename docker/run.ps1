# Build and run the Crucible pipeline image from Windows PowerShell (Docker Desktop).
#   .\docker\run.ps1            full verify: doctor, generate, Harbor nop/oracle, report
#   .\docker\run.ps1 all        same without Harbor
#   .\docker\run.ps1 doctor     preflight only
# If scripts are blocked:  powershell -ExecutionPolicy Bypass -File .\docker\run.ps1
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
# The pipeline bind-mounts repo paths into sibling containers, so inside the container the repo
# must sit at the path Docker Desktop understands as the host path: C:\a\b -> /c/a/b
$unix = '/' + $root.Substring(0, 1).ToLower() + ($root.Substring(2) -replace '\', '/')
Write-Host 'building crucible-pipeline image (first time: a few minutes)...'
docker build -q -t crucible-pipeline -f (Join-Path $root 'docker\Dockerfile') $root | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'docker build failed - is Docker Desktop running with Linux containers?' }
$runArgs = @('run', '--rm', '-i', '-v', '/var/run/docker.sock:/var/run/docker.sock', '-v', "${root}:${unix}", '-w', $unix)
if ($env:ANTHROPIC_API_KEY) { $runArgs += @('-e', 'ANTHROPIC_API_KEY') }
docker @runArgs crucible-pipeline @args
exit $LASTEXITCODE
