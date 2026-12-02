#!/usr/bin/env python3
"""Crucible grader (SWE-bench style).

reward = 0.0                         if any PASS_TO_PASS test does not pass
       = passed(F2P) / len(F2P)      otherwise   (1.0 when every feature test passes)

Always writes a numeric reward, so a crashed test run scores 0.0, never null.
"""

import json
import os
import shutil
import subprocess
import sys

TESTS = os.environ.get("CRUCIBLE_TESTS_DIR", "/tests")
LOGS = os.environ.get("CRUCIBLE_LOG_DIR", "/logs/verifier")
REPO = os.environ.get("CRUCIBLE_REPO", "{workdir}")


def load(name):
    with open(os.path.join(TESTS, name), encoding="utf-8") as fh:
        return json.load(fh)


def main() -> float:
    meta = load("crucible.json")
    f2p, p2p = load("fail_to_pass.json"), load("pass_to_pass.json")
    dest = os.path.join(REPO, meta["feature_test_dest"])
    shutil.copyfile(os.path.join(TESTS, meta["feature_test_file"]), dest)
    report = os.path.join(LOGS, "test_results.json")
    env = dict(os.environ, PYTHONPATH=TESTS, CRUCIBLE_REPORT=report, PYTHONDONTWRITEBYTECODE="1")
    cmd = [sys.executable, "-m", "pytest", "-p", "crucible_report", *meta["pytest_args"]]
    with open(os.path.join(LOGS, "pytest.log"), "w", encoding="utf-8") as out:
        try:
            subprocess.run(cmd, cwd=REPO, env=env, stdout=out, stderr=subprocess.STDOUT,
                           timeout=int(meta.get("timeout_sec", 900)), check=False)
        except subprocess.TimeoutExpired:
            out.write("\nCRUCIBLE: test run timed out\n")
    try:
        with open(report, encoding="utf-8") as fh:
            results = json.load(fh)
    except (OSError, ValueError):
        results = {}
    p2p_bad = [t for t in p2p if results.get(t) != "passed"]
    f2p_ok = [t for t in f2p if results.get(t) == "passed"]
    reward = 0.0 if p2p_bad else round(len(f2p_ok) / len(f2p), 4)
    verdict = {
        "reward": reward,
        "fail_to_pass": {"total": len(f2p), "passed": len(f2p_ok),
                         "failing": [t for t in f2p if t not in f2p_ok]},
        "pass_to_pass": {"total": len(p2p), "passed": len(p2p) - len(p2p_bad),
                         "failing": p2p_bad[:50]},
    }
    with open(os.path.join(LOGS, "grading.json"), "w", encoding="utf-8") as fh:
        json.dump(verdict, fh, indent=1)
    return reward


if __name__ == "__main__":
    os.makedirs(LOGS, exist_ok=True)
    try:
        r = main()
    except Exception as exc:  # never leave the reward empty
        print(f"CRUCIBLE grader error: {exc!r}", file=sys.stderr)
        r = 0.0
    with open(os.path.join(LOGS, "reward.txt"), "w") as fh:
        fh.write(f"{r}\n")
    print(f"reward={r}")
