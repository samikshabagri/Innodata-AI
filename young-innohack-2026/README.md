# SecondCharge: Young InnoHack 2026, RENEW challenge

A tool that matches used batteries to second-life jobs and says what to check before trusting the match.

| File | What it is |
|---|---|
| [docs/VERDICT.md](docs/VERDICT.md) | Judge's comparison of all four challenges, why RENEW, and criticism of our own solution |
| [docs/NABC_submission.md](docs/NABC_submission.md) | **Friday submission**: paste into the form before 18:00 CET |
| [docs/readiness_map.md](docs/readiness_map.md) | **Friday submission**: innovation readiness map |
| [docs/PITCH_and_QA.md](docs/PITCH_and_QA.md) | Saturday: 5-minute pitch script, impact case, jury Q&A |
| [docs/google-sheets-formulas.md](docs/google-sheets-formulas.md) | The same rules as Sheets formulas (backup demo) |
| `renew/matcher.py` | Baseline and evidence-aware rules, comparison |
| `app.py` | Streamlit demo |

## Run
```bash
pip install -r requirements.txt
python renew/matcher.py        # prints both versions and the counts
streamlit run app.py           # web demo
python -m pytest -q tests      # 6 tests
```

## Result on the brief's records

| Record | Baseline | Improved | Why |
|---|---|---|---|
| R-01 | Greenhouse | Greenhouse | Full evidence, +25% headroom |
| R-02 | Tool library | Tool library | Full evidence, +30% headroom |
| R-03 | Greenhouse | **Review** | Usage history missing: ask for cycles, fast charging, heat, damage |
| R-04 | Tool library | **Review** | Report says 1.8 kWh, 44% below the record; at the safe value it fits nothing |
| R-05 | Review | Review | No value, no test report: run a capacity test |
| R-06 | Review | Review | 1.5 kWh is below every need: smaller use or recycling |

**Counts:** sent to review: baseline 2, improved 4. Matched despite missing or conflicting evidence: baseline 2, improved **0**.
