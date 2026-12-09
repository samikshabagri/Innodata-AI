"""Crucible CLI.

python -m crucible all            # replay mode (default): no API key needed
python -m crucible all --live     # call the LLM, refresh cache/ for new prompts
python -m crucible harbor         # official Harbor nop/oracle runs (+3x oracle)
python -m crucible report         # results.json, VALIDATION_REPORT.md, dashboard
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import log
from .config import load_config
from .llm import PendingResponse, make_client
from .log import StageError


def cmd_generate(cfg, llm, force: bool) -> None:
    from . import pipeline
    from .stages import analyse, ideate, prepare

    t = {}
    t0 = time.time()
    base = prepare.main(cfg, force=force)
    t["prepare"] = round(time.time() - t0, 1)
    t0 = time.time()
    repo_map = analyse.main(cfg)
    t["analyse"] = round(time.time() - t0, 1)
    t0 = time.time()
    ideas = ideate.main(cfg, llm, repo_map)
    t["ideate"] = round(time.time() - t0, 1)
    t0 = time.time()
    sel = pipeline.select(cfg, llm, ideas, base)
    t["select"] = round(time.time() - t0, 1)
    t0 = time.time()
    from .stages import diversity, harden

    hardening = harden.main(cfg, llm, ideas, sel, base)
    if hardening["tasks"]:
        sel["diversity"] = diversity.check(llm, list(sel["chosen"].values()))
        if not sel["diversity"]["passed"]:
            raise StageError("harden", "hardened task set failed the diversity check; see validation/diversity.json")
    t["harden"] = round(time.time() - t0, 1)
    pipeline.save(cfg, "hardening.json", hardening)
    ids = pipeline.emit_tasks(cfg, sel["chosen"])
    pipeline.save(cfg, "diversity.json", sel["diversity"])
    pipeline.save(cfg, "funnel.json", pipeline.funnel(cfg, ideas, sel))
    # Read evidence from the chosen candidates themselves: hardened variants get new ids
    # that are not in ideas["ideas"], so filtering the idea list by id would drop them.
    pipeline.save(
        cfg, "novelty.json", {c["task_id"]: c["idea"].get("novelty_evidence", {}) for c in sel["chosen"].values()}
    )
    cands = {
        r["id"]: {k: v for k, v in r.items() if k not in ("patch", "tests", "instruction", "p2p", "from_cache")}
        for r in sel["results"].values()
    }
    pipeline.save(cfg, "candidates.json", cands)
    # LLM usage and wall time must not depend on whether candidates came from the local
    # build cache: candidate-level usage/timing is taken from each candidate's own record
    # (written when it was actually generated), stage-level usage from this run.
    usage = [u for u in llm.usage if not u.get("candidate")]
    seen = {(u["stage"], u["key"]) for u in usage}
    for r in sel["results"].values():
        for u in r.get("llm_usage", []):
            if (u["stage"], u["key"]) not in seen:
                seen.add((u["stage"], u["key"]))
                usage.append(u)
    cached = sum(1 for r in sel["results"].values() if r.get("from_cache"))
    if cached:
        # Stage wall times of a warm-cache run are meaningless; keep the full-run record.
        prev = cfg.paths.validation / "generation_timing.json"
        if prev.exists():
            t = json.loads(prev.read_text(encoding="utf-8"))
    pipeline.save(cfg, "llm_usage.json", usage)
    pipeline.save(cfg, "generation_timing.json", t)
    log.event("generate", f"{len(ids)} tasks written to tasks/", tasks=",".join(ids))
    if len(ids) != len(cfg.categories):
        raise StageError("generate", f"only {len(ids)} of {len(cfg.categories)} categories produced a valid task")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="crucible", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "command",
        choices=[
            "all",
            "generate",
            "prepare",
            "harbor",
            "calibrate",
            "report",
            "answer",
            "pending",
            "collect-attempts",
            "doctor",
        ],
    )
    ap.add_argument("--config", default=None)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument(
        "--replay", dest="mode", action="store_const", const="replay", help="use cached LLM responses only (default)"
    )
    mode.add_argument(
        "--live", dest="mode", action="store_const", const="live", help="call the Anthropic API on cache misses"
    )
    mode.add_argument(
        "--session",
        dest="mode",
        action="store_const",
        const="session",
        help="write cache misses to cache/pending/ for an external model to answer",
    )
    ap.set_defaults(mode="replay")
    ap.add_argument("--force", action="store_true", help="rebuild image and baseline")
    ap.add_argument("--tasks", nargs="*", help="limit harbor/calibrate to these task ids")
    ap.add_argument("--repeats", type=int, default=3, help="oracle repetitions for the flakiness check")
    ap.add_argument(
        "--workers", type=int, default=None, help="harbor: parallel trials (default: fit to Docker CPUs/memory, max 8)"
    )
    ap.add_argument("--pending-file", help="answer: path of the pending prompt file")
    ap.add_argument("--response-file", help="answer: file holding the model response")
    ap.add_argument("--ws", help="collect-attempts: root of blind agent workspaces")
    ap.add_argument("--provenance", default="claude-opus-5-5 via Claude Code session (no API key)")
    args = ap.parse_args(argv)
    if args.command == "doctor":
        from . import doctor

        return doctor.main()

    cfg = load_config(args.config)
    log.configure(cfg.paths.validation / "logs" / "pipeline.jsonl")
    llm = make_client(cfg, args.mode)
    log.event("cli", f"command={args.command}", mode=args.mode, model=cfg.model)
    try:
        if args.command in ("all", "generate"):
            cmd_generate(cfg, llm, args.force)
            if args.command == "all":
                from .stages import report

                report.main(cfg, llm)
        elif args.command == "prepare":
            from .stages import prepare

            prepare.main(cfg, force=args.force)
        elif args.command == "harbor":
            from .stages import harbor_run

            harbor_run.main(cfg, args.tasks, args.repeats, args.workers)
        elif args.command == "calibrate":
            from .stages import calibrate

            calibrate.main(cfg, args.tasks)
        elif args.command == "report":
            from .stages import report

            report.main(cfg, llm)
        elif args.command == "collect-attempts":
            from .stages import calibrate

            calibrate.collect_attempts(cfg, Path(args.ws))
        elif args.command == "pending":
            for p in sorted(cfg.paths.pending.glob("*.md")) if cfg.paths.pending.exists() else []:
                print(p)
        elif args.command == "answer":
            p = Path(args.pending_file)
            stage, key = p.stem.split("__")
            text = Path(args.response_file).read_text(encoding="utf-8")
            out = llm.answer(stage, key, text, args.provenance)
            print(f"stored {out}")
    except PendingResponse as exc:
        log.event("cli", "waiting for LLM responses", level="warn", detail=str(exc)[:500])
        return 3
    except StageError as exc:
        log.event("cli", str(exc), level="error")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
