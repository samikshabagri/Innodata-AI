#!/usr/bin/env bash
# Build and run the Crucible pipeline image against the host Docker daemon
# (Linux, macOS, and Git Bash on Windows; PowerShell: dockerun.ps1).
#   docker/run.sh            full verify: doctor, generate, Harbor nop/oracle, report
#   docker/run.sh all        same without Harbor
#   docker/run.sh doctor     preflight only
set -euo pipefail
export MSYS_NO_PATHCONV=1   # Git Bash: pass /c/... paths through untouched (Docker Desktop accepts them)
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
echo "building crucible-pipeline image (first time: a few minutes)..."
docker build -q -t crucible-pipeline -f docker/Dockerfile . >/dev/null
exec docker run --rm -i \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$ROOT:$ROOT" -w "$ROOT" \
  ${ANTHROPIC_API_KEY:+-e ANTHROPIC_API_KEY} \
  crucible-pipeline "$@"
