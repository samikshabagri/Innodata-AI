"""Diversity check: structural overlap + lexical similarity + LLM judge."""

from __future__ import annotations

import itertools
import math
import re
from collections import Counter
from typing import Any

from ..llm import LLMClient

STOP = set(
    """a an the and or of to in for on with is are be by as it this that when if not
no it's its from at can must should may will each any all into than then only also does do
click option options value values""".split()
)

JUDGE_SYSTEM = (
    "You judge whether evaluation tasks for coding agents are substantively different. Answer with JSON only."
)
JUDGE = """Below are {n} feature requests for the same repository. Two tasks are "too similar"
if solving one substantially solves the other, or if they exercise the same behaviour,
rules or interactions (renaming/rewording does not count as variation).

{specs}

Answer with JSON: {{"pairs": [{{"a": "<id>", "b": "<id>", "similarity": 0.0-1.0, "reason": "..."}}],
"verdict": "diverse" | "too_similar"}} covering every pair.
"""


# Constructor/introspection plumbing that every new parameter must touch; it says
# nothing about the behaviour under test, so it is excluded from the overlap metric.
PLUMBING = {"__init__", "to_info_dict", "__getattr__"}


def touched_symbols(patch: str) -> set[str]:
    out = set()
    cur = ""
    for ln in patch.splitlines():
        if ln.startswith("+++ b/"):
            cur = ln[6:]
            out.add(cur)
        m = re.match(r"@@ .* @@\s*(?:class|def)?\s*([A-Za-z_]\w*)", ln)
        if m and cur and m.group(1) not in PLUMBING:
            out.add(f"{cur}:{m.group(1)}")
        m = re.match(r"\+\s*(?:def|class)\s+([A-Za-z_]\w*)", ln)
        if m and cur and m.group(1) not in PLUMBING:
            out.add(f"{cur}:{m.group(1)}")
    return out


def _tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z_][a-z_0-9]+", text.lower()) if w not in STOP and len(w) > 2]


def tfidf_cosine(docs: dict[str, str]) -> dict[tuple[str, str], float]:
    tf = {k: Counter(_tokens(v)) for k, v in docs.items()}
    df: Counter[str] = Counter()
    for c in tf.values():
        df.update(set(c))
    n = len(docs)
    vec = {k: {w: c * math.log((1 + n) / (1 + df[w])) for w, c in cnt.items()} for k, cnt in tf.items()}
    out = {}
    for a, b in itertools.combinations(sorted(docs), 2):
        va, vb = vec[a], vec[b]
        dot = sum(va[w] * vb.get(w, 0.0) for w in va)
        na = math.sqrt(sum(x * x for x in va.values()))
        nb = math.sqrt(sum(x * x for x in vb.values()))
        out[(a, b)] = round(dot / (na * nb), 3) if na and nb else 0.0
    return out


def check(
    llm: LLMClient, cands: list[dict[str, Any]], max_cos: float = 0.5, max_jac: float = 0.5, max_llm: float = 0.6
) -> dict[str, Any]:
    ids = [c["task_id"] for c in cands]
    docs = {c["task_id"]: c["instruction"] for c in cands}
    sym = {c["task_id"]: touched_symbols(c["patch"]) for c in cands}
    cos = tfidf_cosine(docs)
    specs = "\n\n".join(f"### {c['task_id']} (category {c['idea']['category']})\n{c['instruction']}" for c in cands)
    judge = llm.complete("diversity", JUDGE_SYSTEM, JUDGE.format(n=len(cands), specs=specs)).json()
    llm_sim = {tuple(sorted((p["a"], p["b"]))): float(p["similarity"]) for p in judge["pairs"]}
    pairs = []
    for a, b in itertools.combinations(sorted(ids), 2):
        fa = {s for s in sym[a] if ":" in s}
        fb = {s for s in sym[b] if ":" in s}
        jac = round(len(fa & fb) / max(1, len(fa | fb)), 3)
        ls = llm_sim.get((a, b), 0.0)
        pairs.append(
            {
                "a": a,
                "b": b,
                "tfidf_cosine": cos[(a, b)],
                "symbol_jaccard": jac,
                "llm_similarity": ls,
                "shared_symbols": sorted(fa & fb),
                "too_similar": cos[(a, b)] > max_cos or jac > max_jac or ls > max_llm,
            }
        )
    cats = [c["idea"]["category"] for c in cands]
    return {
        "pairs": pairs,
        "categories_distinct": len(set(cats)) == len(cats),
        "thresholds": {"tfidf_cosine": max_cos, "symbol_jaccard": max_jac, "llm_similarity": max_llm},
        "llm_verdict": judge.get("verdict"),
        "passed": not any(p["too_similar"] for p in pairs) and len(set(cats)) == len(cats),
    }
