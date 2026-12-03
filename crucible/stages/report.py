"""Stage 10 - report: results.json, VALIDATION_REPORT.md, scorecards, dashboard."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path
from typing import Any

from .. import log
from ..config import Config
from ..llm import LLMClient, PendingResponse, extract_json
from .calibrate import difficulty

STAGE = "report"

JUDGE_SYSTEM = (
    "You are an experienced pallets/click maintainer reviewing proposed evaluation tasks. "
    "You are strict and concrete. Answer with JSON only."
)
JUDGE = """Score this feature-request task for an AI-coding-agent benchmark.

1. spec_clarity (0-10): could a competent engineer implement exactly what the hidden
   tests check from this text alone? Penalise ambiguity and missing details.
2. realism (0-10): would the click maintainers plausibly accept this feature and this
   API (naming, defaults, error messages, scope) as a pull request?

# Feature request
{instruction}

# Reference implementation size
{lines} changed lines in {files}

Answer with JSON:
{{"spec_clarity": {{"score": 0-10, "why": "..."}}, "realism": {{"score": 0-10, "why": "..."}},
  "suggested_improvement": "..."}}
"""


def _read(path: Path, default: Any = None) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _usd(usage: list[dict[str, Any]]) -> tuple[int, int, float]:
    it = sum(u["input_tokens"] for u in usage)
    ot = sum(u["output_tokens"] for u in usage)
    return it, ot, round(sum(u["cost_usd"] for u in usage), 4)


def collect(cfg: Config, llm: LLMClient) -> dict[str, Any]:
    v = cfg.paths.validation
    cands = _read(v / "candidates.json", {})
    harbor = _read(v / "harbor_results.json", {"tasks": {}})
    agents = _read(v / "agent_runs" / "summary.json", {"tasks": {}})
    diversity = _read(v / "diversity.json", {"pairs": []})
    usage = _read(v / "llm_usage.json", [])
    timing = _read(v / "generation_timing.json", {})
    tasks: dict[str, Any] = {}
    pending: list[str] = []
    for tdir in sorted(d for d in cfg.paths.tasks.iterdir() if (d / "task.toml").exists()):
        meta = tomllib.loads((tdir / "task.toml").read_text(encoding="utf-8"))["metadata"]
        cand = next((c for c in cands.values() if c.get("task_id") == tdir.name), {})
        h = harbor["tasks"].get(tdir.name, {})
        ag = agents["tasks"].get(tdir.name, {})
        mut = cand.get("mutation", {})
        ac = cand.get("anti_cheat", {})
        sims = [
            max(p["tfidf_cosine"], p["llm_similarity"]) for p in diversity["pairs"] if tdir.name in (p["a"], p["b"])
        ]
        tusage = [u for u in usage if u.get("candidate") == cand.get("id")]
        it, ot, usd = _usd(tusage)
        minutes = round(sum((cand.get("timing_sec") or {}).values()) / 60, 1)
        instruction = (tdir / "instruction.md").read_text(encoding="utf-8")
        try:
            judge = extract_json(
                llm.complete(
                    "scorecard",
                    JUDGE_SYSTEM,
                    JUDGE.format(
                        instruction=instruction,
                        lines=meta["solution_lines_changed"],
                        files=", ".join(meta["solution_files"]),
                    ),
                ).text
            )
        except PendingResponse as exc:
            pending.append(str(exc))
            judge = {}
        rate = ag.get("overall_solve_rate")
        best = ag.get("best_agent_solve_rate")
        if rate is None:
            diff_score = None
        elif 0 < rate < 1:
            diff_score = 10.0
        elif rate == 1:
            diff_score = 5.0
        else:
            diff_score = 3.0
        scores = {
            "spec_clarity": (judge.get("spec_clarity") or {}).get("score"),
            "realism": (judge.get("realism") or {}).get("score"),
            "test_strength": round(10 * mut.get("kill_rate", 0), 1),
            "diversity_distance": round(10 * (1 - max(sims)), 1) if sims else None,
            "difficulty": diff_score,
            "cost": round(max(0.0, 10 - 2 * usd), 1),
        }
        present = [x for x in scores.values() if x is not None]
        tasks[tdir.name] = {
            "category": meta["category"],
            "category_title": meta["category_title"],
            "title": tomllib.loads((tdir / "task.toml").read_text(encoding="utf-8"))["task"]["description"],
            "base_commit": meta["base_commit"],
            "n_fail_to_pass": meta["n_fail_to_pass"],
            "n_pass_to_pass": meta["n_pass_to_pass"],
            "solution_files": meta["solution_files"],
            "solution_lines_changed": meta["solution_lines_changed"],
            "harbor": h,
            "local_grader": cand.get("local_grader", {}),
            "mutation": {
                k: mut.get(k) for k in ("total", "killed", "kill_rate", "partial_credit_mutants", "partial_rewards")
            },
            "mutants": mut.get("mutants", []),
            "anti_cheat": ac,
            "alignment": cand.get("alignment", {}),
            "attempts": cand.get("attempts", []),
            "agents": ag,
            "difficulty": ag.get("difficulty", difficulty(None)),
            "best_agent_solve_rate": best,
            "cost": {
                "input_tokens": it,
                "output_tokens": ot,
                "usd": usd,
                "minutes": minutes,
                "usage_estimated": any(u.get("provenance", "").startswith("claude-opus") for u in tusage),
            },
            "scorecard": {
                "scores": scores,
                "overall": round(sum(present) / len(present), 1) if present else None,
                "judge": judge,
            },
        }
    if pending:
        raise PendingResponse(STAGE, f"{len(pending)} prompts pending")
    it, ot, usd = _usd(usage)
    n_valid = sum(1 for t in tasks.values() if t["harbor"].get("passed"))
    return {
        "repo": cfg.repo["name"],
        "base_tag": cfg.repo["tag"],
        "base_commit": cfg.base_commit,
        "model": cfg.model,
        "baseline": _read(v / "baseline.json", {}),
        "tasks": tasks,
        "funnel": _read(v / "funnel.json", {}),
        "diversity": diversity,
        "hardening": _hardening(_read(v / "hardening.json", {"tasks": {}}), agents),
        "novelty": _read(v / "novelty.json", {}),
        "harbor_all_passed": harbor.get("all_passed"),
        "harbor_version": harbor.get("harbor_version"),
        "cost_totals": {
            "input_tokens": it,
            "output_tokens": ot,
            "usd": usd,
            "llm_calls": len(usage),
            "generation_wall_sec": timing,
            "usd_per_validated_task": round(usd / max(1, len(tasks)), 4),
            "validated_tasks_harbor": n_valid,
            "note": "Token counts for session-authored responses are estimated (chars/4) and priced at claude-opus-5-5 list price.",
        },
    }


def _hardening(record: dict[str, Any], agents: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for cat, rec in record.get("tasks", {}).items():
        new_id = (rec.get("result") or "").removeprefix("replaced by ") or None
        orig = agents["tasks"].get(rec["original"], {})
        new = agents["tasks"].get(new_id, {}) if new_id else {}
        rows.append(
            {
                "category": cat,
                "original": rec["original"],
                "original_solve_rate": orig.get("overall_solve_rate"),
                "replacement": new_id,
                "result": rec.get("result"),
                "replacement_solve_rate": new.get("overall_solve_rate"),
                "replacement_difficulty": new.get("difficulty"),
                "rationale": (rec.get("variant") or {}).get("hardening_rationale"),
            }
        )
    return rows


def _fmt(x: Any) -> str:
    if x is None:
        return "–"
    if isinstance(x, float):
        return str(round(x, 4))
    return str(x)


def markdown(res: dict[str, Any], dev_failures: str) -> str:
    T = res["tasks"]
    L: list[str] = []
    L += [
        "# Crucible validation report",
        "",
        f"Repository **{res['repo']}** at release **{res['base_tag']}** (`{res['base_commit']}`). "
        f"Harbor `{res.get('harbor_version') or 'n/a'}`. Generator model `{res['model']}`.",
        "",
        f"Baseline: {res['baseline'].get('n_pass_to_pass')} existing tests pass in all "
        f"{res['baseline'].get('runs')} baseline runs (flaky excluded: {len(res['baseline'].get('flaky_excluded', []))}).",
        "",
    ]
    L += [
        "## Summary",
        "",
        "| Task | Category | F2P | P2P | Harbor nop | Harbor oracle (3 runs) | Mutation kill | Partial-credit mutants | Cheater reward | Difficulty (solve rate) | Score |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for tid, t in T.items():
        h = t["harbor"]
        m = t["mutation"]
        cheat = (t["anti_cheat"].get("cheater") or {}).get("reward")
        rate = t["agents"].get("overall_solve_rate")
        L.append(
            f"| `{tid}` | {t['category']} | {t['n_fail_to_pass']} | {t['n_pass_to_pass']} | "
            f"{_fmt(h.get('nop_reward'))} | {', '.join(_fmt(x) for x in h.get('oracle_rewards', [])) or '–'} | "
            f"{m.get('killed')}/{m.get('total')} ({_fmt(round(100 * (m.get('kill_rate') or 0)))}%) | "
            f"{m.get('partial_credit_mutants')} | {_fmt(cheat)} | {t['difficulty']} ({_fmt(rate)}) | "
            f"{_fmt(t['scorecard']['overall'])} |"
        )
    L += ["", f"All Harbor checks passed: **{res.get('harbor_all_passed')}**", ""]
    f = res["funnel"]
    if f:
        L += ["## Factory funnel", "", "```text"]
        top = max(s["count"] for s in f["stages"]) or 1
        for s in f["stages"]:
            L.append(f"{s['stage'][:62]:62} {'#' * round(40 * s['count'] / top):40} {s['count']}")
        L += ["```", "", "| Candidate | Category | Rejected at | Reason |", "|---|---|---|---|"]
        for r in f["rejected"]:
            L.append(f"| {r['slug']} | {r['category']} | {r['stage']} | {r['reason']} |")
        L += [
            "",
            f"Accepted by the gates but not needed (lower ranked backups): {', '.join(f['accepted_not_needed']) or 'none'}",
            "",
        ]
    for tid, t in T.items():
        L += [
            f"## `{tid}` — {t['title']}",
            "",
            f"- Category: **{t['category']}** ({t['category_title']})",
            f"- Reference solution: {t['solution_lines_changed']} changed lines in {', '.join(t['solution_files'])}",
            f"- Tests: {t['n_fail_to_pass']} fail-to-pass, {t['n_pass_to_pass']} pass-to-pass",
            f"- Local grader (same `tests/test.sh`): nop={_fmt(t['local_grader'].get('nop_reward'))}, oracle={_fmt(t['local_grader'].get('oracle_reward'))}",
            f"- Harbor: nop={_fmt(t['harbor'].get('nop_reward'))}, oracle={t['harbor'].get('oracle_rewards')}, identical={t['harbor'].get('oracle_identical')}, "
            f"runtime nop {_fmt(t['harbor'].get('nop_wall_sec'))}s / oracle {t['harbor'].get('oracle_wall_sec')}s",
            "",
        ]
        L += ["| Mutant | Operator | Location | Change | Reward | Killed |", "|---|---|---|---|---|---|"]
        for mm in t["mutants"]:
            loc = f"{mm['file']}:{mm['line']}" if mm["line"] else mm["file"]
            L.append(
                f"| {mm['id']} | {mm['operator']} | `{loc}` | {mm['description']} | {_fmt(mm['reward'])} | {'yes' if mm['killed'] else '**no**'} |"
            )
        ac = t["anti_cheat"]
        ch = ac.get("cheater", {})
        ho = ac.get("held_out", {})
        lk = ac.get("leakage", {})
        L += [
            "",
            f'- Anti-cheat: hard-coding "cheater" solution scored **{_fmt(ch.get("reward"))}** '
            f"({_fmt(ch.get('f2p_passed'))}/{_fmt(ch.get('f2p_total'))} feature tests) — blocked: {ch.get('blocked')}",
            f"- Held-out tests (use inputs absent from instruction.md): {ho.get('held_out')}/{ho.get('tests')} ({_fmt(ho.get('ratio'))})",
            f"- Leakage check clean: {lk.get('clean')}; integrity: {ac.get('integrity', {}).get('solution_only_graded_paths')}",
            f"- Spec–test alignment review: **{t['alignment'].get('verdict')}**"
            + (
                f" (unstated: {t['alignment'].get('unstated_assertions')})"
                if t["alignment"].get("unstated_assertions")
                else ""
            ),
            f"- Generation attempts: {len(t['attempts'])}",
        ]
        for a in t["attempts"]:
            if a.get("problems"):
                L.append(
                    f"  - attempt {a['attempt']}: {len(a['problems'])} problem(s) — {a['problems'][0][:220].splitlines()[0]}"
                    + (
                        f"; repaired {a.get('repaired')}: {' '.join(a.get('repair_diagnosis', '').split())[:220]}"
                        if a.get("repaired")
                        else ""
                    )
                )
            else:
                L.append(f"  - attempt {a['attempt']}: passed (kill rate {a.get('kill_rate')})")
        ag = t["agents"].get("agents", {})
        if ag:
            L += ["", "| Agent | Attempts (rewards) | Solve rate |", "|---|---|---|"]
            for name, a in ag.items():
                L.append(
                    f"| {name} — {a.get('model', '')} | {', '.join(_fmt(x['reward']) for x in a['attempts'])} | {_fmt(a['solve_rate'])} |"
                )
        sc = t["scorecard"]
        L += [
            "",
            "Scorecard: "
            + ", ".join(f"{k} {_fmt(v)}" for k, v in sc["scores"].items())
            + f" → overall **{_fmt(sc['overall'])}**/10",
            "",
        ]
        if sc["judge"]:
            L += [
                f"> Judge (clarity): {sc['judge'].get('spec_clarity', {}).get('why', '')}",
                f"> Judge (realism): {sc['judge'].get('realism', {}).get('why', '')}",
                "",
            ]
    if res.get("hardening"):
        L += [
            "## Hardening (difficulty feedback loop)",
            "",
            "Tasks that every calibration agent solved in every attempt were sent back to the model for a "
            "harder variant of the same feature; each variant passed the full set of gates again and "
            "replaced the original.",
            "",
            "| Category | Original task | Original solve rate | Replacement | Replacement solve rate | Difficulty |",
            "|---|---|---|---|---|---|",
        ]
        for h in res["hardening"]:
            L.append(
                f"| {h['category']} | `{h['original']}` | {_fmt(h['original_solve_rate'])} | "
                f"`{h['replacement'] or '-'}` | {_fmt(h['replacement_solve_rate'])} | {h['replacement_difficulty'] or h['result']} |"
            )
        L.append("")
    d = res["diversity"]
    L += [
        "## Diversity check",
        "",
        f"Categories distinct: {d.get('categories_distinct')}; passed: **{d.get('passed')}** "
        f"(thresholds {d.get('thresholds')})",
        "",
        "| A | B | TF-IDF cosine | Symbol Jaccard | LLM similarity | Too similar |",
        "|---|---|---|---|---|---|",
    ]
    for p in d.get("pairs", []):
        L.append(
            f"| {p['a']} | {p['b']} | {p['tfidf_cosine']} | {p['symbol_jaccard']} | {p['llm_similarity']} | {p['too_similar']} |"
        )
    L += ["", "## Novelty evidence", ""]
    for slug, ev in res["novelty"].items():
        for term, hits in ev.get("terms", {}).items():
            L.append(
                f"- `{slug}` term `{term}`: base source {len(hits['base_source'])} hits, upstream main "
                f"({ev['upstream_commit'][:12]}) source {len(hits['upstream_source'])} hits, upstream changelog "
                f"{len(hits['upstream_changelog'])} hits"
            )
    c = res["cost_totals"]
    L += [
        "",
        "## Cost and speed",
        "",
        f"- LLM calls: {c['llm_calls']}; tokens in/out: {c['input_tokens']:,}/{c['output_tokens']:,}; "
        f"estimated cost ${c['usd']:.2f}; **${c['usd_per_validated_task']:.2f} per validated task**",
        f"- Generation wall time per stage (s): {c['generation_wall_sec']}",
        f"- {c['note']}",
        "",
    ]
    L += ["## Failures seen during development", "", dev_failures.split("\n", 2)[-1] if dev_failures else "", ""]
    return "\n".join(L) + "\n"


def main(cfg: Config, llm: LLMClient) -> dict[str, Any]:
    from . import dashboard

    res = collect(cfg, llm)
    v = cfg.paths.validation
    (v / "results.json").write_text(json.dumps(res, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    sc = v / "scorecards"
    sc.mkdir(exist_ok=True)
    for tid, t in res["tasks"].items():
        (sc / f"{tid}.json").write_text(
            json.dumps({"task": tid, **t["scorecard"], "cost": t["cost"], "difficulty": t["difficulty"]}, indent=1)
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
    dev = (v / "dev_failures.md").read_text(encoding="utf-8") if (v / "dev_failures.md").exists() else ""
    (v / "VALIDATION_REPORT.md").write_text(markdown(res, dev), encoding="utf-8", newline="\n")
    (v / "dashboard.html").write_text(dashboard.render(res), encoding="utf-8", newline="\n")
    log.event(STAGE, "report written", tasks=len(res["tasks"]))
    return res
