#!/usr/bin/env bash
# Runs inside the pipeline container; the working directory is the mounted repo.
#   verify (default)  doctor + generate + harbor + report + byte-identical check
#   all               doctor + generate + report (no Harbor)
#   <anything else>   passed to `python -m crucible`
set -euo pipefail
[ -f crucible/__main__.py ] || { echo "mount the repo at the same path and set -w to it (see docker/run.sh)" >&2; exit 2; }
# Temp dirs are bind-mounted into sibling containers, so they must live on the shared host path.
export TMPDIR="$PWD/build/tmp"; mkdir -p "$TMPDIR"
owner="$(stat -c %u:%g .)"
fix_owner() { chown -R "$owner" tasks validation build jobs cache 2>/dev/null || true; }
trap fix_owner EXIT
cmd="${1:-verify}"; shift || true
case "$cmd" in
  verify)
    python -m crucible doctor
    python -m crucible generate --replay
    python -m crucible harbor
    python -m crucible report --replay
    git diff --exit-code --stat -- tasks/ && echo "tasks/ reproduced byte-for-byte" ;;
  all)
    python -m crucible doctor
    python -m crucible generate --replay
    python -m crucible report --replay
    git diff --exit-code --stat -- tasks/ && echo "tasks/ reproduced byte-for-byte" ;;
  *) python -m crucible "$cmd" "$@" ;;
esac
