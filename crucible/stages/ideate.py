"""Stage 3 - ideate: LLM proposes features per category; automatic gates filter them.

Gates (all automatic, every rejection is recorded with evidence):
  bugfix      - the idea is a bug fix (out of scope)
  network     - the feature or its tests would need network access
  scope       - estimated change size outside [min_lines, max_lines]
  deprecated  - builds on an API the changelog marks as deprecated
  novelty     - a novelty term already appears in the base source, upstream
                main, or the upstream changelog
  duplicate   - same slug/terms as an earlier idea
"""

from __future__ import annotations

import json
import re
from typing import Any

from .. import log
from ..config import Config
from ..llm import LLMClient, PendingResponse
from ..sandbox import git
from .analyse import compact

STAGE = "ideate"

SYSTEM = (
    "You are a senior maintainer of the Python library pallets/click. You propose "
    "small-to-medium NEW FEATURES or BEHAVIOUR CHANGES that the click maintainers could "
    "plausibly accept. You never propose bug fixes, never propose anything that needs "
    "network access, and you answer with JSON only."
)

PROMPT = """Propose {n} candidate features for click in the category below. They will become
evaluation tasks for AI coding agents, so each must be:
- a NEW feature or behaviour change (not a bug fix, not a refactor, not docs),
- implementable in roughly {min_lines}-{max_lines} changed lines of src/click,
- fully testable with deterministic, offline pytest tests (no network, no clock, no real credentials),
- not already present in click (we verify this automatically against the base commit,
  upstream main and the changelog using your `novelty_terms`),
- consistent with click's public API conventions (keyword arguments with defaults,
  `click.UsageError` / `BadParameter` for user errors, `to_info_dict` for introspection).

Category: {cat_id} - {cat_title}
Where it usually lives: {cat_focus}

Repository map:
{repo_map}

Answer with a JSON object of the form:
{{"ideas": [{{
  "slug": "kebab-case-id",
  "title": "short title",
  "kind": "feature | behaviour_change | bugfix",
  "summary": "2-4 sentences: motivation and behaviour",
  "public_api": "exact new/changed public names and signatures",
  "touches": ["src/click/<file>.py", "..."],
  "est_lines": 80,
  "needs_network": false,
  "novelty_terms": ["identifiers that would exist in the code if this were already implemented"],
  "plausibility": 1-10
}}]}}
"""

# "fix" alone is too broad ("let CliRunner fix the width"); look for bug-fix phrasing.
BUGFIX_RE = re.compile(
    r"\b(bug|bugfix|crash(es)?|regression|broken)\b|\bfix(es|ed)?\s+(a|an|the)?\s*(bug|crash|error|issue|problem)",
    re.I,
)
NETWORK_RE = re.compile(r"\b(http|https|url|download|network|socket|remote server|pypi)\b", re.I)


def deprecated_names(cfg: Config) -> set[str]:
    """Identifiers the base changelog says are deprecated."""
    text = git(cfg.paths.repo, "show", f"{cfg.base_commit}:{cfg.repo['changelog']}")
    names: set[str] = set()
    subject = r"(?:\{\w+\})?`([A-Za-z_][\w.]*)(?:\(\))?`"
    patterns = [rf"[Dd]eprecate[sd]?\s+(?:the\s+)?{subject}", rf"{subject}\s+(?:is|are)\s+(?:now\s+)?deprecated"]
    for pat in patterns:
        for ident in re.findall(pat, text):
            names.add(ident.split(".")[-1])
    return {n for n in names if len(n) > 3}


def novelty_evidence(cfg: Config, terms: list[str]) -> dict[str, Any]:
    repo, src = cfg.paths.repo, cfg.repo["source_dir"]
    upstream = cfg.repo["upstream_ref"]
    ev: dict[str, Any] = {
        "base_commit": cfg.base_commit,
        "upstream_ref": upstream,
        "upstream_commit": git(repo, "rev-parse", upstream).strip(),
        "terms": {},
    }
    for term in terms:
        hits = {}
        for label, ref, paths in (
            ("base_source", cfg.base_commit, [src]),
            ("upstream_source", upstream, [src]),
            ("upstream_changelog", upstream, [cfg.repo["changelog"]]),
        ):
            out = git(repo, "grep", "-n", "-w", "-F", term, ref, "--", *paths, check=False)
            hits[label] = [line.split(":", 1)[1] for line in out.splitlines()][:5]
        ev["terms"][term] = hits
    ev["novel"] = all(not any(h.values()) for h in ev["terms"].values())
    return ev


def gate(cfg: Config, idea: dict[str, Any], deprecated: set[str], seen: set[str]) -> tuple[str | None, dict[str, Any]]:
    text = " ".join(str(idea.get(k, "")) for k in ("title", "summary", "public_api"))
    g = cfg.gen
    if idea.get("kind") == "bugfix" or BUGFIX_RE.search(idea.get("title", "")):
        return "bugfix: bug fixes are out of scope", {}
    if idea.get("needs_network") or NETWORK_RE.search(text):
        return "network: feature or tests would need network access", {}
    est = int(idea.get("est_lines", 0))
    if not g["min_lines"] <= est <= g["max_lines"]:
        return f"scope: estimated {est} lines outside [{g['min_lines']}, {g['max_lines']}]", {}
    hit = sorted(d for d in deprecated if re.search(rf"\b{re.escape(d)}\b", text))
    if hit:
        return f"deprecated: builds on deprecated API {hit}", {}
    key = idea["slug"]
    if key in seen or set(idea.get("novelty_terms", [])) & seen:
        return "duplicate: same slug/terms as an earlier idea", {}
    ev = novelty_evidence(cfg, idea.get("novelty_terms", []))
    if not idea.get("novelty_terms"):
        return "novelty: no novelty terms to verify against", ev
    if not ev["novel"]:
        found = [t for t, h in ev["terms"].items() if any(h.values())]
        return f"novelty: already exists upstream ({', '.join(found)})", ev
    return None, ev


def main(cfg: Config, llm: LLMClient, repo_map: dict[str, Any]) -> dict[str, Any]:
    rmap = compact(repo_map)
    deprecated = deprecated_names(cfg)
    ideas: list[dict[str, Any]] = []
    pending = []
    for cat in cfg.categories:
        prompt = PROMPT.format(
            n=cfg.gen["ideas_per_category"],
            min_lines=cfg.gen["min_lines"],
            max_lines=cfg.gen["max_lines"],
            cat_id=cat["id"],
            cat_title=cat["title"],
            cat_focus=cat["focus"],
            repo_map=rmap,
        )
        try:
            res = llm.complete(STAGE, SYSTEM, prompt)
        except PendingResponse as exc:
            pending.append(str(exc))
            continue
        for i, idea in enumerate(res.json()["ideas"]):
            idea["category"] = cat["id"]
            idea["id"] = f"{cat['id']}-{i + 1:02d}"
            ideas.append(idea)
    if pending:
        raise PendingResponse(STAGE, f"{len(pending)} prompts pending:\n" + "\n".join(pending))

    seen: set[str] = set()
    for idea in ideas:
        reason, ev = gate(cfg, idea, deprecated, seen)
        idea["status"] = "rejected" if reason else "accepted"
        idea["reject_reason"] = reason
        idea["novelty_evidence"] = ev
        seen.add(idea["slug"])
        seen.update(idea.get("novelty_terms", []))
        log.event(STAGE, f"{idea['id']} {idea['slug']}: {reason or 'accepted'}")

    # Rank survivors per category: plausibility, then closeness to a 100-line change.
    ranked: dict[str, list[str]] = {}
    for cat in cfg.categories:
        ok = [i for i in ideas if i["category"] == cat["id"] and i["status"] == "accepted"]
        ok.sort(key=lambda i: (-int(i.get("plausibility", 0)), abs(int(i["est_lines"]) - 100), i["id"]))
        ranked[cat["id"]] = [i["id"] for i in ok]
    out = {"ideas": ideas, "ranked": ranked, "deprecated_names": sorted(deprecated)}
    (cfg.paths.build / "ideas.json").write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    log.event(STAGE, "ideation done", ideas=len(ideas), accepted=sum(i["status"] == "accepted" for i in ideas))
    return out
