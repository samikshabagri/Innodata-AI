# Crucible — solution deck outline (12 slides)

Numbers come from `validation/results.json`; the dashboard screenshot is
`validation/dashboard.html` opened in a browser.

1. **Title** — "Crucible: a production line for AI coding-agent evaluation data" ·
   validated, mutation-tested, cheat-resistant, difficulty-calibrated, reproducible with no
   API key · Team Crucible · Innodata AI Hackathon, Track 1.

2. **The problem** — Eval tasks are expensive to write and easy to get wrong: tests that
   pass without the feature, hidden requirements, cheatable tests, unreproducible
   generation. One bad task silently skews a benchmark.

3. **Our approach** — Treat task creation as manufacturing: every task passes the same
   automated quality gates before it ships; every model call is cached by prompt hash so
   anyone can rebuild the exact bytes.

4. **Architecture** — The mermaid diagram from the README: config → prepare → analyse →
   ideate → gates → specify / implement / test-gen → validate (repair loop) → mutation →
   anti-cheat → alignment → diversity → package → Harbor → calibrate → report.

5. **Pipeline stages in numbers** — click 8.5.1 (`cf19179e`), 2,434 existing tests ×3
   baseline runs, 0 flaky · 30 ideas → 18 pass gates → 5 final tasks · repairs used: 4
   (2 tasks) · all tests offline.

6. **Sample task** — `click-duration-param-type`: excerpt of instruction.md (grammar table,
   error messages), 47 fail-to-pass tests, reference patch size, Harbor nop 0.0 / oracle 1.0.

7. **Validation results** — table of the 5 tasks: F2P count, Harbor nop, oracle ×3,
   mutation kill, cheater reward, alignment verdict, difficulty.

8. **Mutation testing** — 12 AST mutants per task (comparison flips, removed branches,
   off-by-one, wrong constants, partial hunks); kill rates 92–100 %; partial rewards
   (e.g. 0.55) prove the fractional reward rule; equivalent mutants reported, not hidden.

9. **Cheat resistance** — red-team "laziest solution" scores 0.07–0.63, never 1.0;
   held-out inputs in 76–95 % of tests; leakage and integrity checks; agents can only
   change `src/` (separate, network-less verifier).

10. **Diversity and difficulty** — five categories by construction; pairwise TF-IDF ≤ 0.06,
    LLM similarity ≤ 0.2; Claude Sonnet / Haiku blind attempts (k=3 each) graded through
    Harbor give per-task solve rates.

11. **Repeatability and cost** — `make all` in replay mode, no API key; byte-identical
    `tasks/` (`make reproducible`); pinned image + deps; LLM cost per validated task; CI
    runs replay + lint on every push.

12. **Why it matters for Innodata / team** — high-quality, provably valid eval data at low
    cost, pluggable per repository through one config file; next steps: zod/jsoncpp
    adapters, live API regeneration at scale. Team members.
