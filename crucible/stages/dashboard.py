"""Self-contained results dashboard (validation/dashboard.html): no external assets."""

from __future__ import annotations

import html
from typing import Any

CSS = """
:root{--surface:#fcfcfb;--panel:#ffffff;--ink:#0b0b0b;--ink2:#52514e;--rule:#e4e3df;
--series:#2a78d6;--good:#0ca30c;--bad:#d03b3b;--warn:#b7791f}
@media (prefers-color-scheme: dark){:root{--surface:#1a1a19;--panel:#232321;--ink:#f0efec;
--ink2:#c3c2b7;--rule:#383835;--series:#3987e5}}
*{box-sizing:border-box}body{margin:0;background:var(--surface);color:var(--ink);
font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 24px 60px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:32px 0 10px}
.sub{color:var(--ink2);margin:0 0 20px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.tile{background:var(--panel);border:1px solid var(--rule);border-radius:10px;padding:14px 16px}
.tile .v{font-size:26px;font-weight:650;font-variant-numeric:tabular-nums}
.tile .k{color:var(--ink2);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--rule);border-radius:10px;overflow:hidden}
th,td{padding:8px 10px;border-bottom:1px solid var(--rule);text-align:left;vertical-align:top}
th{font-size:12px;color:var(--ink2);font-weight:600}td.n{text-align:right;font-variant-numeric:tabular-nums}
tr:hover td{background:rgba(127,127,127,.07)}
.ok{color:var(--good);font-weight:600}.no{color:var(--bad);font-weight:600}
.bar{fill:var(--series)}.bar:hover{opacity:.8}.lbl{fill:var(--ink);font-size:12px}.val{fill:var(--ink2);font-size:12px}
.meter{height:8px;background:var(--rule);border-radius:4px;min-width:80px}
.meter>span{display:block;height:8px;border-radius:4px;background:var(--series)}
code{font:12px ui-monospace,Consolas,monospace}
.tw{overflow-x:auto;border-radius:10px}.tw>table{min-width:960px}
td code{white-space:nowrap}
"""


def _e(x: Any) -> str:
    return html.escape("–" if x is None else str(x))


def _status(ok: bool | None, yes: str = "pass", no: str = "fail") -> str:
    if ok is None:
        return "<span>– not run</span>"
    return f'<span class="ok">✓ {yes}</span>' if ok else f'<span class="no">✗ {no}</span>'


def _funnel(stages: list[dict[str, Any]]) -> str:
    if not stages:
        return "<p>No funnel data.</p>"
    w, row, label_w = 760, 34, 360
    top = max(s["count"] for s in stages) or 1
    h = row * len(stages) + 8
    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Factory funnel">']
    for i, s in enumerate(stages):
        y = i * row + 4
        bw = max(2, (w - label_w - 60) * s["count"] / top)
        parts.append(f'<text class="lbl" x="0" y="{y + 19}">{_e(s["stage"])}</text>')
        parts.append(
            f'<rect class="bar" x="{label_w}" y="{y + 5}" width="{bw:.1f}" height="20" rx="4">'
            f"<title>{_e(s['stage'])}: {s['count']}</title></rect>"
        )
        parts.append(f'<text class="val" x="{label_w + bw + 8:.1f}" y="{y + 19}">{s["count"]}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _meter(frac: float | None) -> str:
    if frac is None:
        return "–"
    return (
        f'<div class="meter" title="{frac * 100:.0f}%"><span style="width:{frac * 100:.0f}%"></span></div>'
        f"{frac * 100:.0f}%"
    )


def render(res: dict[str, Any]) -> str:
    T = res["tasks"]
    n = len(T)
    harbor_ok = res.get("harbor_all_passed")
    kills = [t["mutation"].get("kill_rate") or 0 for t in T.values()]
    c = res["cost_totals"]
    tiles = [
        ("Validated tasks", f"{n}"),
        ("Harbor nop=0 / oracle=1", "all pass" if harbor_ok else ("not run" if harbor_ok is None else "FAIL")),
        ("Mean mutation kill", f"{100 * sum(kills) / max(1, n):.0f}%"),
        ("Existing tests guarded", f"{res['baseline'].get('n_pass_to_pass', '–')}"),
        ("Cost / validated task", f"${c['usd_per_validated_task']:.2f}"),
    ]
    rows = []
    for tid, t in T.items():
        h = t["harbor"]
        ch = t["anti_cheat"].get("cheater") or {}
        oracle = h.get("oracle_rewards") or []
        rows.append(
            "<tr>"
            f"<td><code>{_e(tid)}</code><br><small>{_e(t['title'])}</small></td>"
            f"<td>{_e(t['category'])}</td>"
            f"<td class=n>{t['n_fail_to_pass']}</td>"
            f"<td class=n>{_e(h.get('nop_reward'))}</td>"
            f"<td class=n>{_e(', '.join(str(x) for x in oracle) or None)}</td>"
            f"<td>{_status(h.get('passed') if h else None)}</td>"
            f"<td>{_meter(t['mutation'].get('kill_rate'))}<br><small>{t['mutation'].get('killed')}/{t['mutation'].get('total')} killed, "
            f"{t['mutation'].get('partial_credit_mutants')} partial</small></td>"
            f"<td>{_status(ch.get('blocked'), 'blocked', 'passed!')}<br><small>reward {_e(ch.get('reward'))}</small></td>"
            f"<td>{_status(t['alignment'].get('verdict') == 'pass' if t['alignment'] else None)}</td>"
            f"<td>{_e(t['difficulty'])}<br><small>solve rate {_e(t['agents'].get('overall_solve_rate'))}</small></td>"
            f"<td class=n>{_e(t['scorecard']['overall'])}</td>"
            f"<td class=n>${t['cost']['usd']:.2f}</td>"
            "</tr>"
        )
    agent_rows = []
    for tid, t in T.items():
        for name, a in (t["agents"].get("agents") or {}).items():
            agent_rows.append(
                f"<tr><td><code>{_e(tid)}</code></td><td>{_e(name)}</td>"
                f"<td>{_e(', '.join(str(x['reward']) for x in a['attempts']))}</td>"
                f"<td>{_meter(a['solve_rate'])}</td></tr>"
            )
    div_rows = [
        f"<tr><td>{_e(p['a'])}</td><td>{_e(p['b'])}</td><td class=n>{p['tfidf_cosine']}</td>"
        f"<td class=n>{p['symbol_jaccard']}</td><td class=n>{p['llm_similarity']}</td>"
        f"<td>{_status(not p['too_similar'], 'distinct', 'too similar')}</td></tr>"
        for p in res["diversity"].get("pairs", [])
    ]
    rej = [
        f"<tr><td>{_e(r['slug'])}</td><td>{_e(r['category'])}</td><td>{_e(r['stage'])}</td><td>{_e(r['reason'])}</td></tr>"
        for r in res["funnel"].get("rejected", [])
    ]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Crucible results dashboard</title>
<style>{CSS}</style></head><body><main>
<h1>Crucible — task factory results</h1>
<p class="sub">{_e(res["repo"])} @ {_e(res["base_tag"])} (<code>{_e(res["base_commit"][:12])}</code>) ·
Harbor {_e(res.get("harbor_version"))} · generator model {_e(res["model"])}</p>
<div class="tiles">{"".join(f'<div class="tile"><div class="k">{_e(k)}</div><div class="v">{_e(v)}</div></div>' for k, v in tiles)}</div>
<h2>Tasks</h2>
<div class="tw"><table><thead><tr><th>Task</th><th>Category</th><th>F2P</th><th>nop</th><th>oracle ×3</th><th>Harbor</th>
<th>Mutation kill</th><th>Cheater</th><th>Alignment</th><th>Difficulty</th><th>Score /10</th><th>Cost</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<h2>Factory funnel</h2>{_funnel(res["funnel"].get("stages", []))}
<h2>Rejected candidates</h2><div class="tw"><table><thead><tr><th>Idea</th><th>Category</th><th>Stage</th><th>Reason</th></tr></thead>
<tbody>{"".join(rej)}</tbody></table></div>
<h2>Hardening (always-solved tasks replaced by harder variants)</h2><div class="tw"><table><thead><tr><th>Category</th><th>Original</th><th>Original solve rate</th><th>Replacement</th><th>Replacement solve rate</th></tr></thead>
<tbody>{"".join(f"<tr><td>{_e(h['category'])}</td><td><code>{_e(h['original'])}</code></td><td>{_meter(h['original_solve_rate'])}</td><td><code>{_e(h['replacement'])}</code></td><td>{_meter(h['replacement_solve_rate'])}</td></tr>" for h in res.get("hardening", [])) or "<tr><td colspan=5>No hardening needed.</td></tr>"}</tbody></table></div>
<h2>Agent difficulty calibration</h2><div class="tw"><table><thead><tr><th>Task</th><th>Agent</th><th>Rewards</th><th>Solve rate</th></tr></thead>
<tbody>{"".join(agent_rows) or "<tr><td colspan=4>Not run.</td></tr>"}</tbody></table></div>
<h2>Diversity (pairwise)</h2><div class="tw"><table><thead><tr><th>A</th><th>B</th><th>TF-IDF cos</th><th>Symbol Jaccard</th><th>LLM sim</th><th>Verdict</th></tr></thead>
<tbody>{"".join(div_rows)}</tbody></table></div>
<h2>Cost</h2><p>{c["llm_calls"]} LLM calls · {c["input_tokens"]:,} input / {c["output_tokens"]:,} output tokens ·
estimated ${c["usd"]:.2f} total · ${c["usd_per_validated_task"]:.2f} per validated task. <small>{_e(c["note"])}</small></p>
</main></body></html>
"""
