#!/usr/bin/env bash
# Crucible one-shot entrypoint (equivalent to `make verify`). Replay mode by default:
#   ./run.sh            regenerate tasks + report from cached LLM responses (no API key)
#   ./run.sh --live     call the Anthropic API for any prompt not in cache/ (needs ANTHROPIC_API_KEY)
#   SKIP_HARBOR=1 ./run.sh   skip the (slow) official Harbor runs
# Windows without bash: use run.ps1 instead.
set -euo pipefail
cd "$(dirname "$0")"
MODE="${1:---replay}"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

venv_py() { if [ -x .venv/bin/python ]; then echo .venv/bin/python; elif [ -x .venv/Scripts/python ]; then echo .venv/Scripts/python; fi; }
ok312() { "$@" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1; }

PY="$(venv_py)"
if [ -n "$PY" ] && ! ok312 "$PY"; then echo "existing .venv is older than Python 3.12; recreating"; rm -rf .venv; PY=""; fi
if [ -z "$PY" ]; then
  BASE=""
  for c in python3.12 python3.13 python3 python "py -3.12" "py -3"; do
    # shellcheck disable=SC2086
    if ok312 $c; then BASE="$c"; break; fi
  done
  [ -n "$BASE" ] || { echo "Python 3.12+ not found - install Python 3.12 and re-run" >&2; exit 1; }
  echo "creating .venv with: $BASE"
  # shellcheck disable=SC2086
  $BASE -m venv .venv
  PY="$(venv_py)"
fi
"$PY" -m pip install -q --disable-pip-version-check -r requirements.txt
"$PY" -m crucible doctor
"$PY" -m crucible generate "$MODE"
if [ -z "${SKIP_HARBOR:-}" ]; then "$PY" -m crucible harbor; fi
"$PY" -m crucible report "$MODE"
git diff --exit-code --stat -- tasks/ && echo "tasks/ reproduced byte-for-byte"
