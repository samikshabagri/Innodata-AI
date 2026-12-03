"""D1 - agent difficulty calibration.

Every attempt by a real coding agent is graded by the real Harbor verifier:

* recorded attempts (validation/agent_runs/<task>/<agent>/attempt-<n>.patch, produced by
  an agent that saw only instruction.md and a clean checkout) are replayed with
  `crucible.harbor_agents:PatchReplayAgent`;
* with `CRUCIBLE_LIVE_AGENTS=claude-code:claude-sonnet-5-5,...` and the matching API keys,
  Harbor's built-in agents are run directly (`harbor run -a claude-code -m ... -k 3`).

Results are cached in validation/agent_runs/summary.json so replay mode can show them.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .. import log
from ..config import Config
from ..sandbox import require_docker
from .harbor_run import run_one

STAGE = "calibrate"


def difficulty(rate: float | None) -> str:
    if rate is None:
        return "not measured"
    if rate == 0.0:
        return "very hard (unsolved)"
    if rate < 0.5:
        return "hard"
    if rate < 1.0:
        return "medium"
    return "easy (always solved)"


def main(cfg: Config, tasks: list[str] | None) -> dict[str, Any]:
    require_docker(STAGE)
    runs_root = cfg.paths.validation / "agent_runs"
    out = runs_root / "summary.json"
    summary: dict[str, Any] = json.loads(out.read_text()) if out.exists() else {"tasks": {}}
    jobs_root = cfg.paths.root / "jobs" / "calibration"
    os.environ["PYTHONPATH"] = str(cfg.paths.root) + os.pathsep + os.environ.get("PYTHONPATH", "")
    task_dirs = sorted(d for d in cfg.paths.tasks.iterdir() if (d / "task.toml").exists())
    for td in task_dirs:
        if tasks and td.name not in tasks:
            continue
        tsum = summary["tasks"].setdefault(td.name, {"agents": {}})
        for agent_dir in sorted((runs_root / td.name).glob("*")) if (runs_root / td.name).exists() else []:
            if not agent_dir.is_dir():
                continue
            meta = json.loads((agent_dir / "meta.json").read_text()) if (agent_dir / "meta.json").exists() else {}
            attempts = []
            for patch in sorted(agent_dir.glob("attempt-*.patch")):
                res = run_one(
                    cfg,
                    td,
                    "crucible.harbor_agents:PatchReplayAgent",
                    f"{agent_dir.name}-{patch.stem}",
                    jobs_root,
                    ["--ak", f"patch={patch.resolve()}"],
                )
                attempts.append(
                    {
                        "attempt": patch.stem,
                        "reward": res["reward"],
                        "exception": res["exception"],
                        "patch_lines": sum(
                            1
                            for ln in patch.read_text().splitlines()
                            if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))
                        ),
                    }
                )
            if attempts:
                solved = [a for a in attempts if a["reward"] == 1.0]
                tsum["agents"][agent_dir.name] = {
                    **meta,
                    "attempts": attempts,
                    "k": len(attempts),
                    "solve_rate": round(len(solved) / len(attempts), 3),
                    "mean_reward": round(sum(a["reward"] or 0 for a in attempts) / len(attempts), 3),
                }
        live = os.environ.get("CRUCIBLE_LIVE_AGENTS")
        if live:
            for spec in live.split(","):
                agent, _, model = spec.partition(":")
                rewards = []
                for i in range(1, 4):
                    r = run_one(cfg, td, agent, f"live-{agent}-{i}", jobs_root, ["-m", model] if model else [])
                    rewards.append(r["reward"])
                tsum["agents"][f"{agent}:{model}"] = {
                    "provenance": f"harbor built-in agent {agent} ({model}), live",
                    "attempts": [{"attempt": i + 1, "reward": x} for i, x in enumerate(rewards)],
                    "k": 3,
                    "solve_rate": round(sum(x == 1.0 for x in rewards) / 3, 3),
                    "mean_reward": round(sum(x or 0 for x in rewards) / 3, 3),
                }
        rates = [a["solve_rate"] for a in tsum["agents"].values()]
        all_attempts = [x for a in tsum["agents"].values() for x in a["attempts"]]
        tsum["overall_solve_rate"] = (
            round(sum(x["reward"] == 1.0 for x in all_attempts) / len(all_attempts), 3) if all_attempts else None
        )
        tsum["best_agent_solve_rate"] = max(rates) if rates else None
        tsum["difficulty"] = difficulty(tsum["overall_solve_rate"])
        log.event(STAGE, f"{td.name}: {tsum['difficulty']}", solve_rate=tsum["overall_solve_rate"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n")
    return summary


def workspace(cfg: Config, task: str, agent: str, attempt: int) -> Path:
    """Path of a blind workspace for an external agent attempt."""
    return cfg.paths.work / "agent_ws" / task / agent / f"attempt-{attempt}"


AGENT_META = {
    "sonnet": {"model": "Claude Sonnet (Claude Code subagent, model alias 'sonnet')"},
    "haiku": {"model": "Claude Haiku (Claude Code subagent, model alias 'haiku')"},
}


def collect_attempts(cfg: Config, ws_root: Path) -> int:
    """Turn blind agent workspaces (<ws>/<task>/<agent>/attempt-N/click) into patches."""
    from ..sandbox import diff

    n = 0
    for click_dir in sorted(ws_root.glob("*/*/attempt-*/click")):
        attempt_dir = click_dir.parent
        agent, task = attempt_dir.parent.name, attempt_dir.parent.parent.name
        patch = diff(click_dir, cfg.base_commit, cfg.repo["graded_paths"])
        dest = cfg.paths.validation / "agent_runs" / task / agent
        dest.mkdir(parents=True, exist_ok=True)
        (dest / f"{attempt_dir.name}.patch").write_text(patch, encoding="utf-8", newline="\n")
        meta = {
            **AGENT_META.get(agent, {"model": agent}),
            "provenance": "blind attempt: the agent saw only ISSUE.md (= instruction.md) and a clean "
            "checkout at base_commit; no tests, no reference solution",
            "graded_with": "harbor run -a crucible.harbor_agents:PatchReplayAgent",
        }
        (dest / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8", newline="\n")
        n += 1
    log.event(STAGE, f"collected {n} agent attempts from {ws_root}")
    return n
