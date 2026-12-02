#!/bin/bash
# Crucible verifier entrypoint. Harbor runs this in a fresh container built from
# environment/Dockerfile with no network. The agent's work arrives as a git diff
# of {graded_paths} (collected by [[verifier.collect]] in task.toml).
set -u
mkdir -p /logs/verifier
cd {workdir}
PATCH=/tmp/agent_patch/agent.patch
if [ -s "$PATCH" ]; then
  if ! git apply --whitespace=nowarn "$PATCH" > /logs/verifier/apply.log 2>&1; then
    echo "agent patch did not apply cleanly" >> /logs/verifier/apply.log
    echo 0 > /logs/verifier/reward.txt
    exit 0
  fi
else
  echo "no changes under {graded_paths}" > /logs/verifier/apply.log
fi
python3 /tests/grade.py
