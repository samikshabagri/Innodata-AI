#!/usr/bin/env bash
# Build and run the Crucible pipeline image against the host Docker daemon (Linux/macOS).
#   docker/run.sh            full verify: doctor, generate, Harbor nop/oracle, report
#   docker/run.sh all        same without Harbor
#   docker/run.sh doctor     preflight only
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
docker build -q -t crucible-pipeline -f docker/Dockerfile . >/dev/null
exec docker run --rm -i \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$ROOT:$ROOT" -w "$ROOT" \
  ${ANTHROPIC_API_KEY:+-e ANTHROPIC_API_KEY} \
  crucible-pipeline "$@"
