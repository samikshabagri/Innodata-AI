# Crucible — demo video script (≈ 3½ minutes)

Screen layout: terminal on the left, browser/editor on the right. Pre-build the Docker
image once before recording (`make setup && python -m crucible prepare`) so the demo does
not wait on downloads; everything shown is real output.

---

**0:00 – 0:20 · Hook** *(title slide, then README)*

> "Coding agents are only as good as the tasks we test them on. A broken task — a test
> that passes without the feature, or one a cheat can pass — silently poisons a benchmark.
> Crucible is a production line for coding-agent evaluation data: validated,
> mutation-tested, cheat-resistant, difficulty-calibrated, and reproducible with no API key."

**0:20 – 0:45 · Input and one command** *(terminal)*

```bash
cat config/click.yaml | head -12      # repo, tag 8.5.1, verified hash, image
make all                              # replay mode: no API key
```

> "Everything repo-specific lives in one config file. `make all` runs the whole pipeline
> from cached model responses — every prompt is hashed, so a judge reproduces the exact
> same tasks without a key."

Show the log scrolling: `prepare → baseline 2434 tests ×3 → ideate`.

**0:45 – 1:15 · Ideation and gates** *(log + validation/VALIDATION_REPORT.md funnel)*

> "The model proposes six ideas in each of five categories. Automatic gates reject anything
> that already exists — we grep the release, upstream main and the changelog — anything
> needing the network, bug fixes, and ideas built on deprecated APIs. Here,
> `isolated_filesystem` seeding is rejected because click deprecated that API, and
> `show_default` because it already exists."

Show the funnel chart in `validation/dashboard.html`: 30 ideas → 18 → 5.

**1:15 – 1:55 · Validation loop** *(VALIDATION_REPORT.md, one task section)*

> "Each candidate gets a spec, a reference patch and a hidden test suite. In Docker we
> prove the new tests fail on unmodified click and pass with the patch, while all 2,434
> existing tests stay green. Then we attack the tests: twelve automatically broken
> solutions per task — flipped comparisons, removed branches, off-by-ones, a missing
> hunk. The tests must catch at least 90 %."

Point at the mutant table; highlight a partial reward like 0.55:

> "Partial solutions earn partial credit, exactly as the reward rule says."

> "When something fails, the error goes back to the model. The env-var task needed two
> repairs — one test was not fail-to-pass, and mutation testing exposed dead code in the
> reference itself — and the hardened Duration task was repaired after the alignment
> reviewer caught a test contradicting the spec."

**1:55 – 2:25 · Anti-cheat and alignment** *(report)*

> "A red-team model writes the laziest solution that hard-codes the examples in the issue.
> It scores between 0.0 and 0.53 — never 1.0 — because most tests use held-out inputs. An
> LLM reviewer checks every hidden assertion against the spec, and a leakage check makes
> sure the spec doesn't contain the solution."

**2:25 – 3:00 · Real Harbor** *(terminal)*

```bash
harbor run -p tasks/click-duration-type-with-iso-and-formatting -a nop    -k 1 -o jobs --no-delete -y
harbor run -p tasks/click-duration-type-with-iso-and-formatting -a oracle -k 1 -o jobs --no-delete -y
```

> "Grading is real Harbor 0.25: a separate, network-less verifier container that only sees
> the agent's diff of `src/`. Nop scores 0.0, oracle 1.0 — and the oracle gives identical
> results three times for every task."

Show `validation/harbor_results.json` summary.

**3:00 – 3:25 · Difficulty calibration** *(dashboard, agents table)*

> "We then hand each instruction to real Claude coding agents — Sonnet and Haiku, three
> blind attempts each — and grade their patches through Harbor. Our first five tasks were
> solved every time, so the harden stage asked for deeper variants and re-ran every gate.
> Duration dropped to three of six solved; the other four are still easy — we report that
> as it is."

**3:25 – 3:40 · Close** *(dashboard tiles)*

> "Five diverse, validated feature tasks, reproducible byte-for-byte with one command, for about a
> dollar of model time per task. That's Crucible."
