# Crucible — technical documentation

> Crucible is a production line for AI coding-agent evaluation data: validated,
> mutation-tested, cheat-resistant, difficulty-calibrated, and reproducible with no
> API key.

Numbers quoted here come from [`validation/results.json`](../validation/results.json);
the human-readable version is [`validation/VALIDATION_REPORT.md`](../validation/VALIDATION_REPORT.md).

## Why this matters for Innodata

High-quality evaluation data for coding agents is scarce because each task needs an
engineer to write a realistic issue, a correct patch, discriminating tests and a working
environment, and then to prove all four agree. Crucible automates that proof: every
shipped task is shown valid by real Harbor runs, its tests are attacked by automatically
broken solutions and a red-team cheater, an independent reviewer checks the spec against
the tests, and the whole run is reproducible from committed artifacts without an API key.
That turns task creation into a production line with measurable quality (kill rate,
cheater reward, alignment verdict, solve rate) at well under a dollar of model time per
validated task, and it adapts to a new repository through one config file.

## 1. What the pipeline does

`python -m crucible all` runs ten stages. Every stage is a small module under
`crucible/stages/`, reads its inputs from disk, and writes JSON outputs, so each stage can
be re-run on its own and re-runs are idempotent.

| # | Stage | Module | Output |
|---|---|---|---|
| 1 | prepare | `prepare.py` | clone, verify `git rev-parse 8.5.1^{commit}` equals the configured hash, build `crucible/click-base:8.5.1`, run the full suite 3× in Docker with `--network none`; tests passing in all 3 runs become PASS_TO_PASS (`build/baseline.json`) |
| 2 | analyse | `analyse.py` | AST map of modules, classes, public methods, exports, ParamTypes, test files (`build/repo_map.json`) |
| 3 | ideate | `ideate.py` | 6 LLM ideas × 5 categories, filtered by automatic gates (below) |
| 4 | specify | `author.py` | `instruction.md` in GitHub-issue style |
| 5 | implement | `author.py` | SEARCH/REPLACE edit blocks applied to a clean checkout → `git diff` → `solution.patch` |
| 6 | test-gen | `author.py` | one new pytest module (existing tests are never touched) |
| 7 | validate | `validate.py` | Docker fast loop + repair, mutation, anti-cheat, alignment |
| — | diversity | `diversity.py` | pairwise similarity; regenerate from the next idea if too similar |
| — | harden | `harden.py` | tasks solved in every calibration attempt get a deeper variant that re-runs every gate and replaces the original |
| 8 | package | `package.py` | Harbor task folder |
| 9 | harbor | `harbor_run.py` | official `harbor run` nop ×1, oracle ×3 per task |
| 10 | report | `report.py`, `dashboard.py` | `results.json`, `VALIDATION_REPORT.md`, scorecards, `dashboard.html` |
| D1 | calibrate | `calibrate.py`, `harbor_agents.py` | real coding-agent attempts graded by Harbor |

### Gates in ideation (all automatic, each rejection recorded in `validation/funnel.json`)

- **bug fix** — `kind == "bugfix"` or bug-fix phrasing in the title;
- **network** — `needs_network` or network vocabulary (http, url, socket, …);
- **scope** — estimated change outside 30–200 lines;
- **deprecated API** — builds on a name the base changelog deprecates (extracted from
  "Deprecate `X`" / "`X` is deprecated"), e.g. `CliRunner.isolated_filesystem`;
- **novelty** — each idea lists the identifiers that would exist if it were already
  implemented; `git grep -w -F` searches the base source, **upstream `main`** source and
  upstream `CHANGES.md`. Any hit rejects the idea. The evidence for the five final tasks
  is in `validation/novelty.json`.

### Validation (stage 7)

For each candidate, in Docker, with the exact base image:

1. **Gold run**: solution patch + new test module → every new test passes and all 2,434
   PASS_TO_PASS tests still pass.
2. **Clean run**: unmodified repo + new test module → every new test fails (the passing
   new tests define FAIL_TO_PASS; a test that already passes is rejected).
3. **Local grader**: the generated `tests/test.sh` runs exactly as Harbor's verifier will
   (patch at `/tmp/agent_patch/agent.patch`, `--network none`): nop must give 0.0, oracle 1.0.
4. **Mutation testing** (`crucible/mutate.py`, no LLM): AST mutants restricted to lines the
   solution adds — comparison flips, `and`/`or` swaps, dropped `not`, off-by-one constants,
   `True`/`False`/`None` flips, altered string literals (messages, defaults), arithmetic
   swaps, negated `if`, removed branch, `return None`, removed statement — plus
   **partial-solution** mutants that omit one hunk of the patch. 12 per task, chosen
   round-robin across operators with a fixed seed. Mutants inside type annotations, and
   mutants whose AST (docstrings removed) equals the solution's — e.g. a partial mutant that
   only drops a docstring hunk, or a string literal that only changes quote style — are
   discarded as trivially equivalent. A mutant is killed when the real grader
   gives reward < 1.0; ≥ 90 % must be killed. Partial rewards (e.g. 0.55) show the
   fractional reward rule working.
5. **Repair loop**: any failure (edit block does not apply, a test fails with the
   solution, a test passes without it, existing tests break, kill rate < 90 %, or the
   alignment reviewer rejects the tests) is sent back to the LLM with the error output (the
   feature request itself is authoritative and never changes); up to 3 repairs; every
   attempt is logged in the candidate record and the report. Failure text is normalised
   (wall-clock times removed) so repair prompts are byte-identical across machines.
6. **Anti-cheat**: an LLM is asked to write the laziest solution that special-cases the
   examples in `instruction.md`; it must **not** reach 1.0. Tests are analysed for
   held-out inputs (literals that never appear in the instruction). A leakage check looks
   for solution lines (≥ 30 chars) or test code inside `instruction.md`. Integrity: the
   solution touches only `src/`, tests import no network/clock/subprocess APIs.
7. **Spec–test alignment**: an LLM reviewer reads `instruction.md` + the hidden tests and
   fails the task if any assertion is not stated in the instruction or the instruction is
   ambiguous.

### Diversity

Each task comes from a different category by construction (one ranked queue per
category). Then, for every pair: TF-IDF cosine of the instructions (pure Python, no
dependencies), Jaccard overlap of touched functions (parsed from diff hunk headers;
constructor/`to_info_dict` plumbing excluded because every new keyword argument touches
it), and an LLM similarity judgement. A pair over threshold (0.5 / 0.5 / 0.6) rejects the
later task and the next idea of its category is generated.

## 2. Harbor format and grading

See [`docs/harbor_notes.md`](harbor_notes.md) for what we read in Harbor's source.
Key decisions:

- **Separate verifier.** The agent runs as non-root user `agent`; after it finishes,
  `[[verifier.collect]]` stores `git diff <base_commit> -- src` as an artifact; the
  verifier container is rebuilt from `environment/Dockerfile`, applies that diff and runs
  the tests with `network_mode = "no-network"`. Agents cannot edit tests, conftest or the
  grader, and `harbor lint` reports no findings.
- **SWE-bench style JSON.** `tests/fail_to_pass.json` (new test ids) and
  `tests/pass_to_pass.json` (all 2,434 existing test ids that pass at base).
- **Reward.** Any P2P failure → 0.0; else fraction of F2P passing. `grade.py` always
  writes a number, so a crash is 0.0, never null.
- **Image.** `python:3.12.8-slim-bookworm` (pinned tag) + `git`, `less` (needed by click's
  pager tests); click fetched at exactly one commit (`git fetch --depth 1 origin <hash>`,
  verified with `git rev-parse`), so no future history is visible; `pytest==8.4.1` and
  `pip install -e .` at build time.

## 3. Design decisions and core assumptions

- **Release:** click 8.5.1 is the newest stable tag (released 2026-11-09). Its suite is
  green in our image (2434 passed, 24 skipped, 1 xfailed, 0 flaky over 3 runs).
- **Features must be new upstream too.** We check upstream `main` (28 commits ahead of
  8.5.1 when generated) and its changelog, not just the base commit.
- **Existing tests are sacred.** We never edit them; this forced a real design change:
  click's `test_info_dict.py` compares `Option.to_info_dict()` exactly, so the three new
  `Option` keyword arguments are deliberately *not* added to `to_info_dict` (stated in each
  spec).
- **Edit blocks, not diffs, from the LLM.** Models are unreliable at producing applicable
  unified diffs; SEARCH/REPLACE blocks that must match exactly once are robust, and the
  pipeline derives the canonical `solution.patch` with git.
- **Mutation without an LLM.** Deterministic AST mutation is cheap, reproducible and
  unbiased; LLM-generated "broken" solutions are used only for the cheater check.
- **Determinism.** Fixed seed (1729) for mutant sampling and retry jitter, sorted
  JSON, LF line endings everywhere (`.gitattributes`), content-addressed caches for LLM
  responses and Docker results. Regenerating in replay mode reproduces `tasks/`
  byte-for-byte (`make reproducible`).

## 4. Reused components

- **Harbor 0.25.0** — task format, `harbor run`, `harbor lint`, nop/oracle agents.
- **pallets/click 8.5.1** — the repository under test, its pytest suite and `conftest.py`
  (`runner` fixture).
- **Docker** — `python:3.12.8-slim-bookworm` base image.
- **Python stdlib** (`ast`, `json`, `subprocess`, `hashlib`, `tomllib`) for everything else;
  only third-party deps: `anthropic`, `PyYAML`, `pytest`, `ruff` (pinned in
  `requirements.txt`).

## 5. Model choices

| Use | Model / tool | Notes |
|---|---|---|
| All generation stages (ideate, specify, implement, test-gen, repair, cheater, alignment, diversity judge, scorecard judge) | **Claude Opus 5.5** (`claude-opus-5-5`) | default in `config/click.yaml`; override with `CRUCIBLE_MODEL` |
| Engineering assistant that built Crucible | **Claude Code** (Claude Opus 5.5) | |
| Difficulty calibration agents | **Claude Sonnet** and **Claude Haiku** as Claude Code subagents (aliases `sonnet` / `haiku`) | blind: only `instruction.md` + clean checkout |
| Live calibration (optional) | any Harbor built-in agent, e.g. `claude-code` with `claude-sonnet-5-5` | needs API keys |

**How this submission's LLM cache was produced (honest disclosure).** The build machine had
no Anthropic API key, so `--live` could not be used. We ran the pipeline in `--session`
mode: every prompt the pipeline generated was written to `cache/pending/`, answered by
Claude Opus 5.5 running inside the Claude Code session that built Crucible, and stored
with `python -m crucible answer` (each cache entry records this `provenance`). The prompts
and every downstream step — gates, Docker validation, repairs, mutation, Harbor — are the
real, automated pipeline; only the transport to the model differed. Token counts for these
entries are estimated (characters / 4) and priced at Opus 5.5 list price ($4 / $20 per
million tokens). With `ANTHROPIC_API_KEY` set, `--live` sends the identical prompts to the
API.

## 6. Task-variation strategy

1. **Category slots.** Five fixed categories in the config (parameter type, help
   formatting, option interactions, env/default resolution, completion/testing). Ideation
   runs once per category; selection takes the best surviving idea of each category.
2. **Behavioural distance.** The five tasks touch different machinery: `types.py`
   conversion; `Command.format_options`; `Command.parse_args` post-processing;
   `Option.resolve_envvar_value`; `Command/Group.shell_complete`.
3. **Measured diversity.** TF-IDF, symbol overlap and an LLM judge must all stay under
   threshold for every pair (`validation/diversity.json`); otherwise the pipeline
   regenerates.

## 7. Costs and speed

For this submission, generation made **68 distinct LLM calls** (ideation, 10 specs, implementations
and test modules, 6 repairs, 10 cheaters, 11 alignment reviews, 5 hardening proposals, 2
diversity judges) totalling ≈ 926 k input / 85 k output tokens, **≈ $5.39 at Opus 5.5 list
price, i.e. ≈ $1.08 per validated task** (token counts estimated, see §5; the five original
tasks that were later hardened are included in that cost). Wall time is dominated by Docker: the
baseline (3 full suites) plus validation of five candidates — gold, clean, local nop/oracle,
12 mutants, cheater — took **38 minutes** (including the hardening round) in a from-scratch replay on a fresh clone (22-core
laptop, base image already pulled; building it adds ~2–3 minutes); the official Harbor runs
add ~10 minutes (3 trials in parallel, ~75 s each). Per-task tokens, USD and minutes are
in `validation/scorecards/`.

## 8. Limitations and future work

- **Difficulty target only partly met.** Calibration graded 30 blind attempts per task set
  (Claude Sonnet and Claude Haiku, 3 each per task) through real Harbor. The first five
  tasks were solved in every attempt, so the harden stage replaced each with a deeper
  variant and calibration was repeated (another 30 attempts). After one round, the Duration
  task is "hard but solvable" (3/6 solved; Sonnet 1/3, Haiku 2/3; failures were genuine
  edge-case misses and one attempt that broke existing tests), while the other four are
  still solved every time. They remain valid, well-specified tasks, but they are easy for
  frontier agents that can run the repository's tests while working. Next steps: run more
  hardening rounds automatically until a target solve band is reached, rank ideas by
  predicted difficulty during ideation, and calibrate with weaker agents too.
- The cache was authored in session mode (see §5); a live API rerun would produce
  different (but equally validated) tasks. The cache also contains a few superseded
  responses from development (e.g. repair prompts keyed before failure text was normalised);
  they are never read in replay mode.
- Equivalent mutants are reported as survivors, not filtered; a future version could use
  trivial-compiler-equivalence checks.
- Blindness of the calibration agents is enforced by instructions and workspace
  placement, not by a sandbox. Live Harbor agents (`CRUCIBLE_LIVE_AGENTS`) are fully
  sandboxed.
- Only the click adapter is exercised end-to-end. The repo-specific parts are isolated in
  `config/click.yaml` (URL, tag, hash, image, test command, categories); a zod/vitest
  adapter would also need a JavaScript test reporter in place of `crucible_report.py`
  (stretch goal D7, not done).
- The bug-fix and network gates are keyword-based; an LLM classifier would catch subtler
  cases.
