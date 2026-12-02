#!/usr/bin/env bash
# Crucible one-shot entrypoint (equivalent to `make verify`). Replay mode by default:
#   ./run.sh            regenerate tasks + report from cached LLM responses (no API key)
#   ./run.sh --live     call the Anthropic API for any prompt not in cache/ (needs ANTHROPIC_API_KEY)
#   SKIP_HARBOR=1 ./run.sh   skip the (slow) official Harbor runs
set -euo pipefail
cd "$(dirname "$0")"
MODE="${1:---replay}"
PY=.venv/bin/python; [ -x "$PY" ] || PY=.venv/Scripts/python
if [ ! -x "$PY" ]; then python3.12 -m venv .venv || python3 -m venv .venv; PY=.venv/bin/python; [ -x "$PY" ] || PY=.venv/Scripts/python; fi
"$PY" -m pip install -q -r requirements.txt
"$PY" -m crucible generate "$MODE"
if [ -z "${SKIP_HARBOR:-}" ]; then "$PY" -m crucible harbor; fi
"$PY" -m crucible report "$MODE"
git diff --exit-code --stat -- tasks/ && echo "tasks/ reproduced byte-for-byte"
