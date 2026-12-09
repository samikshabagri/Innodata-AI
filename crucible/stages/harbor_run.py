"""Stage 9 - harbor: run the official Harbor commands for every task.

    harbor run -p <task_dir> -a nop    -k 1 -o <out_dir> --no-delete -y   -> must be 0.0
    harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y   -> must be 1.0 (x3)

Raw Harbor outputs (job/trial result.json, trial.log, verifier logs) are copied
to validation/harbor/<task>/<run>/ and summarised in validation/harbor_results.json.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .. import log
from ..config import Config
from ..log import StageError
from ..sandbox import require_docker, run

STAGE = "harbor"
KEEP_VERIFIER_FILES = ("reward.txt", "grading.json", "apply.log", "test-stdout.txt")


def harbor_bin() -> str:
    exe = Path(sys.executable).parent / ("harbor.exe" if os.name == "nt" else "harbor")
    return str(exe) if exe.exists() else "harbor"


def run_one(
    cfg: Config, task_dir: Path, agent: str, run_name: str, jobs_root: Path, extra: list[str] | None = None
) -> dict[str, Any]:
    out_dir = jobs_root / task_dir.name
    job_dir = out_dir / run_name
    if job_dir.exists():
        shutil.rmtree(job_dir)
    cmd = [
        harbor_bin(),
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
        "-q",
        "--job-name",
        run_name,
        *(extra or []),
    ]
    env_cmd = " ".join(cmd[1:])
    log.event(STAGE, f"{task_dir.name}: harbor {env_cmd}")
    t0 = time.time()
    os.environ.setdefault("PYTHONUTF8", "1")
    proc = run(cmd, check=False, timeout=5400)
    wall = round(time.time() - t0, 1)
    res: dict[str, Any] = {
        "task": task_dir.name,
        "agent": agent,
        "run": run_name,
        "wall_sec": wall,
        "command": "harbor " + env_cmd,
        "exit_code": proc.returncode,
    }
    job_result = job_dir / "result.json"
    trials = [d for d in job_dir.iterdir() if d.is_dir()] if job_dir.exists() else []
    reward, exc = None, None
    if trials:
        tr = json.loads((trials[0] / "result.json").read_text(encoding="utf-8"))
        vr = tr.get("verifier_result") or {}
        reward = (vr.get("rewards") or {}).get("reward")
        exc = tr.get("exception_info")
    res.update(reward=reward, exception=(exc or {}).get("exception_type") if isinstance(exc, dict) else exc)
    # copy raw logs
    dest = cfg.paths.validation / "harbor" / task_dir.name / run_name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    (dest / "harbor_stdout.txt").write_text(proc.stdout[-20000:] + proc.stderr[-5000:], encoding="utf-8", newline="\n")
    if job_result.exists():
        shutil.copy(job_result, dest / "job_result.json")
    if trials:
        t = trials[0]
        shutil.copy(t / "result.json", dest / "trial_result.json")
        if (t / "trial.log").exists():
            shutil.copy(t / "trial.log", dest / "trial.log")
        for name in KEEP_VERIFIER_FILES:
            if (t / "verifier" / name).exists():
                shutil.copy(t / "verifier" / name, dest / name)
    log.event(STAGE, f"{task_dir.name} {run_name}: reward={reward}", wall=wall)
    return res


TRIAL_CPUS = 2  # matches [environment] cpus / memory_mb in every task.toml
TRIAL_MEM_BYTES = 4096 * 1024 * 1024
MAX_WORKERS = 8


def auto_workers() -> int:
    """How many Harbor trials fit side by side in the Docker engine (2 CPUs + 4 GB each)."""
    info = run(["docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}"], check=False)
    try:
        ncpu, mem = (int(x) for x in info.stdout.split())
    except ValueError:
        return 3
    if ncpu <= 0 or mem <= 0:  # engine not reachable / not reporting: keep the old default
        return 3
    # 3 was the long-standing fixed value and is known to work on small machines: never go below it.
    return max(3, min(MAX_WORKERS, ncpu // TRIAL_CPUS, mem // TRIAL_MEM_BYTES))


def main(cfg: Config, tasks: list[str] | None, repeats: int = 3, workers: int | None = None) -> dict[str, Any]:
    require_docker(STAGE)
    task_dirs = sorted(d for d in cfg.paths.tasks.iterdir() if (d / "task.toml").exists())
    if tasks:
        task_dirs = [d for d in task_dirs if d.name in tasks]
    if not task_dirs:
        raise StageError(STAGE, "no tasks found", hint="run `python -m crucible all` first")
    jobs_root = cfg.paths.root / "jobs"
    lint = run([harbor_bin(), "lint", *[str(d) for d in task_dirs], "--json"], check=False)
    plan = [(d, "nop", "nop") for d in task_dirs] + [
        (d, "oracle", f"oracle-{i}") for d in task_dirs for i in range(1, repeats + 1)
    ]
    workers = min(len(plan), workers or auto_workers())
    log.event(STAGE, f"running {len(plan)} Harbor trials, {workers} at a time")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        runs = list(pool.map(lambda p: run_one(cfg, p[0], p[1], p[2], jobs_root), plan))
    summary: dict[str, Any] = {
        "harbor_version": run([harbor_bin(), "--version"], check=False).stdout.strip(),
        "lint": lint.stdout.strip() or "[]",
        "tasks": {},
    }
    ok = True
    for d in task_dirs:
        mine = [r for r in runs if r["task"] == d.name]
        nop = next(r for r in mine if r["agent"] == "nop")
        oracles = [r for r in mine if r["agent"] == "oracle"]
        o_rewards = [r["reward"] for r in oracles]
        passed = nop["reward"] == 0.0 and all(x == 1.0 for x in o_rewards)
        ok &= passed
        summary["tasks"][d.name] = {
            "nop_reward": nop["reward"],
            "oracle_rewards": o_rewards,
            "oracle_identical": len(set(map(str, o_rewards))) == 1,
            "passed": passed,
            "nop_wall_sec": nop["wall_sec"],
            "oracle_wall_sec": [r["wall_sec"] for r in oracles],
            "exceptions": [r["exception"] for r in mine if r["exception"]],
            "commands": [r["command"] for r in mine],
        }
    summary["all_passed"] = ok
    out = cfg.paths.validation / "harbor_results.json"
    out.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n")
    if not ok:
        raise StageError(
            STAGE, "some Harbor rewards are not exactly nop=0.0 / oracle=1.0; see validation/harbor_results.json"
        )
    log.event(STAGE, "all Harbor checks passed", tasks=len(task_dirs))
    return summary
