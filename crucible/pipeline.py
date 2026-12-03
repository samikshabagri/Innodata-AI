"""Orchestrates candidate selection: per category, validate ranked ideas until one
passes every gate, then enforce cross-task diversity (regenerating from the next
ranked idea when two tasks are too similar)."""

from __future__ import annotations

import json
import shutil
from typing import Any

from . import log
from .config import Config
from .llm import LLMClient, PendingResponse
from .stages import diversity, package
from .stages.validate import validate_idea

STAGE = "select"
MAX_TRIES_PER_CATEGORY = 3


def select(cfg: Config, llm: LLMClient, ideas: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    by_id = {i["id"]: i for i in ideas["ideas"]}
    results: dict[str, dict[str, Any]] = {}
    chosen: dict[str, dict[str, Any]] = {}
    pointer = {cat["id"]: 0 for cat in cfg.categories}
    excluded: set[str] = set()
    pending: list[str] = []

    def next_valid(cat: str) -> dict[str, Any] | None:
        ranked = ideas["ranked"][cat]
        while pointer[cat] < min(len(ranked), MAX_TRIES_PER_CATEGORY):
            iid = ranked[pointer[cat]]
            pointer[cat] += 1
            if iid in excluded:
                continue
            cand = validate_idea(cfg, llm, by_id[iid], baseline)
            results[iid] = cand
            if cand["status"] == "validated":
                return cand
            log.event(STAGE, f"{iid} rejected: {cand['reject_reason']}", level="warn")
        return None

    for cat in cfg.categories:
        try:
            c = next_valid(cat["id"])
        except PendingResponse as exc:
            pending.append(str(exc))
            continue
        if c is not None:
            chosen[cat["id"]] = c
    if pending:
        raise PendingResponse(STAGE, f"{len(pending)} prompts pending:\n" + "\n".join(pending))

    div: dict[str, Any] = {}
    for _round in range(3):
        div = diversity.check(llm, list(chosen.values()))
        bad = [p for p in div["pairs"] if p["too_similar"]]
        if not bad:
            break
        # regenerate the later task of the first offending pair from its category's next idea
        loser_task = sorted([bad[0]["a"], bad[0]["b"]])[1]
        cat = next(k for k, v in chosen.items() if v["task_id"] == loser_task)
        results[chosen[cat]["id"]]["status"] = "rejected"
        results[chosen[cat]["id"]]["reject_reason"] = (
            f"diversity: too similar to {sorted([bad[0]['a'], bad[0]['b']])[0]}"
        )
        excluded.add(chosen[cat]["id"])
        repl = next_valid(cat)
        if repl is None:
            del chosen[cat]
        else:
            chosen[cat] = repl
    return {"chosen": chosen, "results": results, "diversity": div}


def emit_tasks(cfg: Config, chosen: dict[str, dict[str, Any]]) -> list[str]:
    out = cfg.paths.tasks
    keep = {c["task_id"] for c in chosen.values()}
    if out.exists():
        for d in out.iterdir():
            if d.is_dir() and d.name not in keep:
                shutil.rmtree(d)
    ids = []
    for cat in cfg.categories:
        c = chosen.get(cat["id"])
        if c:
            package.package_task(cfg, c, out)
            ids.append(c["task_id"])
    return ids


def funnel(cfg: Config, ideas: dict[str, Any], sel: dict[str, Any]) -> dict[str, Any]:
    all_ideas = ideas["ideas"]
    novel = [i for i in all_ideas if i["status"] == "accepted"]
    attempted = sel["results"]
    validated = [
        r
        for r in attempted.values()
        if r["status"] in ("validated", "superseded") or (r.get("reject_reason") or "").startswith("diversity")
    ]
    hardened = [r for r in attempted.values() if r["idea"].get("hardens")]
    final = [c["id"] for c in sel["chosen"].values()]
    stages = [
        {"stage": "ideas proposed", "count": len(all_ideas)},
        {"stage": "passed gates (novelty, scope, bug-fix, network, deprecated)", "count": len(novel)},
        {"stage": "specified + implemented + tested", "count": len(attempted)},
        {"stage": "passed validation (fail/pass, mutation, anti-cheat, alignment)", "count": len(validated)},
        {"stage": "hardening variants of always-solved tasks", "count": len(hardened)},
        {
            "stage": "hardened variants validated (replace originals)",
            "count": sum(r["status"] == "validated" for r in hardened),
        },
        {"stage": "passed diversity", "count": len(final)},
        {"stage": "final tasks", "count": len(final)},
    ]
    rejects = [
        {"id": i["id"], "slug": i["slug"], "category": i["category"], "stage": "ideate", "reason": i["reject_reason"]}
        for i in all_ideas
        if i["status"] == "rejected"
    ]
    rejects += [
        {
            "id": r["id"],
            "slug": r["idea"]["slug"],
            "category": r["idea"]["category"],
            "stage": (
                "harden"
                if r["status"] == "superseded"
                else "diversity"
                if (r.get("reject_reason") or "").startswith("diversity")
                else "validate"
            ),
            "reason": r["reject_reason"],
        }
        for r in attempted.values()
        if r["status"] != "validated"
    ]
    not_reached = [i["id"] for i in novel if i["id"] not in attempted]
    return {"stages": stages, "rejected": rejects, "accepted_not_needed": not_reached}


def save(cfg: Config, name: str, data: Any) -> None:
    p = cfg.paths.validation / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
