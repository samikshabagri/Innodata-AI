"""SecondCharge: match used batteries to second-life projects.

Two rule sets run on the same records:

* baseline  - trusts the reported energy, exactly as the RENEW brief asks.
* evidence  - reads the intake note too: refuses to match on missing or
              conflicting evidence, uses the most conservative number it can
              find, optionally keeps an ageing buffer, and always names the
              next check a person should make.

Pure Python, no dependencies, so it runs the same in Streamlit, Colab and tests.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# --------------------------------------------------------------------------
# Starter scenario (fictional, from the RENEW brief)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Project:
    name: str
    need_kwh: float
    use: str


@dataclass(frozen=True)
class Record:
    id: str
    reported_kwh: float | None
    note: str


PROJECTS = [
    Project("Community greenhouse", 4.0, "store solar energy for evening use"),
    Project("Tool library", 2.0, "backup power"),
]

RECORDS = [
    Record("R-01", 5.0, "Test report and usage history on file"),
    Record("R-02", 2.6, "Test report and usage history on file"),
    Record("R-03", 4.5, "Usage history missing"),
    Record("R-04", 3.2, "Attached report says 1.8 kWh"),
    Record("R-05", None, "Test report missing"),
    Record("R-06", 1.5, "Test report and usage history on file"),
]

REVIEW = "Review"

# --------------------------------------------------------------------------
# Reading the intake note
# --------------------------------------------------------------------------

_KWH = re.compile(r"(\d+(?:[.,]\d+)?)\s*kWh", re.IGNORECASE)


@dataclass
class Evidence:
    has_test_report: bool
    has_usage_history: bool
    note_kwh: float | None          # an energy value written in the note
    note_quote: str | None          # the exact words that value came from
    missing: list[str] = field(default_factory=list)


def read_note(note: str) -> Evidence:
    """Turn a free-text intake note into structured evidence.

    Deliberately simple and transparent: every flag can be traced back to
    words in the note, which is what a reviewer needs to trust it.
    """
    text = note.lower()
    report_missing = "test report missing" in text or "no test report" in text
    history_missing = "usage history missing" in text or "no usage history" in text
    match = _KWH.search(note)
    note_kwh = float(match.group(1).replace(",", ".")) if match else None
    # quote the exact words the number came from, so a person can check it
    quote = note.strip() if match else None

    # Only what the note explicitly says is missing counts as missing:
    # we flag gaps we can point to, we do not invent them.
    missing = []
    if report_missing:
        missing.append("test report")
    if history_missing:
        missing.append("usage history")

    return Evidence(
        has_test_report=not report_missing,
        has_usage_history=not history_missing,
        note_kwh=note_kwh,
        note_quote=quote,
        missing=missing,
    )


# --------------------------------------------------------------------------
# Rule sets
# --------------------------------------------------------------------------


@dataclass
class Result:
    record_id: str
    match: str                      # project name or REVIEW
    energy_used_kwh: float | None   # the number the decision rested on
    status: str                     # "Match", "Match (check)", "Review"
    reason: str
    next_step: str
    evidence_gap: bool              # matched although evidence is missing/conflicting


def _best_project(kwh: float, projects: list[Project], buffer: float = 0.0) -> Project | None:
    """Project with the highest requirement the battery meets (with buffer)."""
    fits = [p for p in projects if kwh >= p.need_kwh * (1 + buffer)]
    return max(fits, key=lambda p: p.need_kwh) if fits else None


def baseline(rec: Record, projects: list[Project] = PROJECTS) -> Result:
    ev = read_note(rec.note)
    gap = bool(ev.missing) or (ev.note_kwh is not None and ev.note_kwh != rec.reported_kwh)
    if rec.reported_kwh is None:
        return Result(rec.id, REVIEW, None, "Review", "Reported energy is missing.",
                      "Get a capacity value.", False)
    proj = _best_project(rec.reported_kwh, projects)
    if proj is None:
        smallest = min(p.need_kwh for p in projects)
        return Result(rec.id, REVIEW, rec.reported_kwh, "Review",
                      f"{rec.reported_kwh} kWh is below the smallest need ({smallest} kWh).",
                      "Find another use.", False)
    return Result(rec.id, proj.name, rec.reported_kwh, "Match",
                  f"{rec.reported_kwh} kWh ≥ {proj.need_kwh} kWh.", "-", gap)


def evidence_based(rec: Record, projects: list[Project] = PROJECTS,
                   buffer: float = 0.0) -> Result:
    """The improved rules.

    1. No number at all -> review, ask for a capacity test.
    2. Two numbers disagree -> plan on the lower one, review the gap.
    3. Usage history missing -> do not match yet; history reveals abuse
       (fast charging, heat, deep discharge) a single test cannot.
    4. Otherwise match on the trusted number, with an optional ageing buffer.
    """
    ev = read_note(rec.note)
    smallest = min(p.need_kwh for p in projects)

    if rec.reported_kwh is None and ev.note_kwh is None:
        return Result(rec.id, REVIEW, None, "Review",
                      "No energy value and no test report: nothing to match on.",
                      "Run a capacity test (full charge/discharge at a known rate) "
                      "and attach the report.", False)

    if (rec.reported_kwh is not None and ev.note_kwh is not None
            and abs(rec.reported_kwh - ev.note_kwh) > 0.05):
        low = min(rec.reported_kwh, ev.note_kwh)
        high = max(rec.reported_kwh, ev.note_kwh)
        drop = (high - low) / high * 100
        fits_low = _best_project(low, projects, buffer)
        fits_high = _best_project(high, projects, buffer)
        if fits_low and fits_low == fits_high:
            return Result(rec.id, fits_low.name, low, "Match (check)",
                          f"Values disagree ({rec.reported_kwh} vs {ev.note_kwh} kWh) "
                          f"but both fit {fits_low.name}.",
                          "Confirm which value is newer before installing.", False)
        return Result(rec.id, REVIEW, low, "Review",
                      f"Conflict: record says {rec.reported_kwh} kWh, report says "
                      f"{ev.note_kwh} kWh ({drop:.0f}% lower). At the safe value "
                      f"({low} kWh) it "
                      + (f"only fits {fits_low.name}." if fits_low
                         else f"fits no project (smallest need {smallest} kWh)."),
                      "Which value is newer? Re-test capacity; if 1.8 kWh is "
                      "confirmed, check for a weak cell or module.", False)

    kwh = rec.reported_kwh if rec.reported_kwh is not None else ev.note_kwh

    if not ev.has_usage_history or not ev.has_test_report:
        gaps = " and ".join(ev.missing)
        would = _best_project(kwh, projects, buffer)
        hint = f" Would fit {would.name} once cleared." if would else ""
        return Result(rec.id, REVIEW, kwh, "Review",
                      f"{kwh} kWh reported, but {gaps} missing.{hint}",
                      "Ask the previous owner for the usage history (cycle count, "
                      "fast-charging share, temperature extremes, any crash or "
                      "water damage) or run a health test.", False)

    proj = _best_project(kwh, projects, buffer)
    if proj is None:
        need = smallest * (1 + buffer)
        return Result(rec.id, REVIEW, kwh, "Review",
                      f"Healthy record, but {kwh} kWh is below the smallest need "
                      f"({need:.1f} kWh incl. buffer).",
                      "Offer to a smaller project (e.g. lighting, e-bike charging "
                      "station) or send to certified recycling.", False)
    headroom = (kwh - proj.need_kwh) / proj.need_kwh * 100
    return Result(rec.id, proj.name, kwh, "Match",
                  f"Full evidence. {kwh} kWh vs {proj.need_kwh} kWh need "
                  f"(+{headroom:.0f}% headroom).",
                  "Visual safety check, then install with a battery management "
                  "system and log first-month performance.", False)


# --------------------------------------------------------------------------
# Test both versions on the same records
# --------------------------------------------------------------------------


def compare(records: list[Record] = RECORDS, projects: list[Project] = PROJECTS,
            buffer: float = 0.0) -> dict:
    base = [baseline(r, projects) for r in records]
    imp = [evidence_based(r, projects, buffer) for r in records]
    changed = [(b, i) for b, i in zip(base, imp) if b.match != i.match]
    return {
        "baseline": base,
        "improved": imp,
        "changed": changed,
        "summary": {
            "Baseline": {
                "to_review": sum(r.status == "Review" for r in base),
                "matched_despite_gap": sum(r.evidence_gap for r in base),
            },
            "Improved": {
                "to_review": sum(r.status == "Review" for r in imp),
                "matched_despite_gap": sum(r.evidence_gap for r in imp),
            },
        },
    }


if __name__ == "__main__":
    out = compare()
    print(f"{'ID':5} {'Baseline':22} {'Improved':22} Next step")
    for b, i in zip(out["baseline"], out["improved"]):
        print(f"{b.record_id:5} {b.match:22} {i.match:22} {i.next_step}")
    print()
    for name, s in out["summary"].items():
        print(f"{name:9} review={s['to_review']}  matched despite missing/conflicting "
              f"evidence={s['matched_despite_gap']}")
