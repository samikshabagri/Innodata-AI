"""D1 feedback loop - harden tasks that every calibration agent solved.

Reads validation/agent_runs/summary.json. For each selected task whose overall solve rate
is 1.0, the LLM proposes a harder variant of the same feature (same category, still a
single well-specified feature, 120-200 changed lines). The variant goes through exactly the
same gates as any other idea (ideation gates, specify/implement/test-gen, Docker
validation, repair loop, mutation, anti-cheat, alignment, diversity). A validated variant
replaces the original task; otherwise the original is kept and the reason is recorded in
validation/hardening.json.

Calibration entries are keyed by task id and a variant gets a new id, so the prompt for a
given original task depends only on that task's own (committed) calibration results and is
reproducible in replay mode.
"""

from __future__ import annotations

import json
from typing import Any

from .. import log
from ..config import Config
from ..llm import LLMClient, PendingResponse
from . import ideate
from .validate import validate_idea

STAGE = "harden"

SYSTEM = (
    "You are a senior maintainer of pallets/click who designs evaluation tasks for AI coding "
    "agents. You answer with JSON only."
)

PROMPT = """The feature request below became an evaluation task, and it turned out to be too easy:
every attempt by every calibration agent solved it.

Calibration: {calibration}

Propose ONE harder variant of the same feature for the same category. Make it harder
through genuine feature depth, not through vagueness or trick requirements:
- keep everything the original asks for, and add 2-4 tightly related capabilities that
  interact with existing click machinery in subtle ways (other parameter sources, help
  rendering, parsing order, inheritance through contexts, existing edge cases);
- every rule must still be fully and unambiguously specifiable, deterministic, offline and
  testable; no hidden requirements;
- it must remain a plausible single pull request for click maintainers: roughly 120-200
  changed lines under src/click, not a new subsystem;
- it must not exist in click (base or upstream main): list novelty terms for any new names;
- existing click tests must keep passing (for example, do not change what existing classes
  return from `to_info_dict`).

# Original idea
{idea}

# Original feature request (instruction.md)
{instruction}

Answer with a JSON object with the same fields as an ideation idea:
{{"slug": "...", "title": "...", "kind": "feature", "summary": "...", "public_api": "...",
  "touches": ["src/click/..."], "est_lines": 160, "needs_network": false,
  "novelty_terms": ["..."], "plausibility": 1-10,
  "hardening_rationale": "why this variant is harder for an agent"}}
"""


def _calibration_line(entry: dict[str, Any]) -> str:
    parts = []
    for name, a in sorted(entry.get("agents", {}).items()):
        rewards = ", ".join(str(x["reward"]) for x in a["attempts"])
        parts.append(f"{name}: {len(a['attempts'])} attempts, rewards [{rewards}]")
    return "; ".join(parts) + f"; overall solve rate {entry.get('overall_solve_rate')}"


def main(
    cfg: Config, llm: LLMClient, ideas: dict[str, Any], sel: dict[str, Any], baseline: dict[str, Any]
) -> dict[str, Any]:
    summary_path = cfg.paths.validation / "agent_runs" / "summary.json"
    record: dict[str, Any] = {"rounds": 1, "tasks": {}}
    if not summary_path.exists():
        log.event(STAGE, "no calibration results; nothing to harden")
        return record
    summary = json.loads(summary_path.read_text(encoding="utf-8"))["tasks"]
    deprecated = ideate.deprecated_names(cfg)
    seen = {i["slug"] for i in ideas["ideas"]} | {t for i in ideas["ideas"] for t in i.get("novelty_terms", [])}
    pending: list[str] = []
    for cat in cfg.categories:
        cand = sel["chosen"].get(cat["id"])
        if cand is None:
            continue
        cal = summary.get(cand["task_id"])
        if not cal or cal.get("overall_solve_rate") != 1.0:
            continue
        rec: dict[str, Any] = {"original": cand["task_id"], "original_calibration": _calibration_line(cal)}
        public = {k: cand["idea"][k] for k in ("title", "summary", "public_api", "touches")}
        try:
            res = llm.complete(
                STAGE,
                SYSTEM,
                PROMPT.format(
                    calibration=_calibration_line(cal),
                    idea=json.dumps(public, indent=1),
                    instruction=cand["instruction"],
                ),
            )
        except PendingResponse as exc:
            pending.append(str(exc))
            continue
        variant = res.json()
        variant["category"] = cat["id"]
        variant["id"] = f"{cat['id']}-hard"
        variant["hardens"] = cand["task_id"]
        reason, ev = ideate.gate(cfg, variant, deprecated, seen)
        variant["novelty_evidence"] = ev
        rec["variant"] = {k: variant.get(k) for k in ("id", "slug", "title", "est_lines", "hardening_rationale")}
        if reason:
            rec["result"] = f"kept original: variant rejected at ideation gates ({reason})"
            record["tasks"][cat["id"]] = rec
            continue
        try:
            vc = validate_idea(cfg, llm, variant, baseline)
        except PendingResponse as exc:
            pending.append(str(exc))
            continue
        sel["results"][variant["id"]] = vc
        if vc["status"] == "validated":
            sel["results"][cand["id"]]["status"] = "superseded"
            sel["results"][cand["id"]]["reject_reason"] = f"hardened: replaced by {vc['task_id']}"
            sel["chosen"][cat["id"]] = vc
            rec["result"] = f"replaced by {vc['task_id']}"
        else:
            rec["result"] = f"kept original: variant failed validation ({vc['reject_reason']})"
        record["tasks"][cat["id"]] = rec
        log.event(STAGE, f"{cand['task_id']}: {rec['result']}")
    if pending:
        raise PendingResponse(STAGE, f"{len(pending)} prompts pending:\n" + "\n".join(pending))
    return record
