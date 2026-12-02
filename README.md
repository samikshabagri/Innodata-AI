# Crucible

**A production line for AI coding-agent evaluation data: validated, mutation-tested,
cheat-resistant, difficulty-calibrated, and reproducible with no API key.**

Team **Crucible** — Innodata AI Hackathon, Track 1 (Coding Task Factory).

Crucible reads a local clone of [`pallets/click`](https://github.com/pallets/click) at
the **8.5.1** release (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and automatically
produces realistic **feature-development** tasks in the exact
[Harbor 0.25](https://pypi.org/project/harbor/) format. Every task is proven valid by
real `harbor run` (nop → 0.0, oracle → 1.0, three identical oracle runs), and every
test suite is attacked by automatically generated broken solutions before it is
accepted.

| Task | Category | What the agent must build |
|---|---|---|
| [`click-duration-param-type`](tasks/click-duration-param-type/instruction.md) | new parameter type | `click.Duration` → `timedelta` (`1h30m`, units, bounds, exact errors) |
| [`click-option-help-groups`](tasks/click-option-help-groups/instruction.md) | help formatting | `Option(help_group=...)` renders options under custom `--help` sections |
| [`click-option-conflicts-and-dependencies`](tasks/click-option-conflicts-and-dependencies/instruction.md) | option interactions | `conflicts_with=` / `depends_on=` constraints checked after parsing |
| [`click-envvar-file-indirection`](tasks/click-envvar-file-indirection/instruction.md) | env-var / default resolution | `envvar_file_suffix="_FILE"` reads values from files (Docker-secrets convention) |
| [`click-completion-skip-deprecated`](tasks/click-completion-skip-deprecated/instruction.md) | shell completion | deprecated options/commands become a completion *fallback* |

### Results at a glance

| Task | F2P tests | Harbor nop | Harbor oracle ×3 | Mutants killed | Cheater reward | Agent solve rate (Sonnet/Haiku, k=3) |
|---|---|---|---|---|---|---|
| click-duration-param-type | 47 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92 %) | 0.57 | 6/6 |
| click-option-help-groups | 13 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92 %) | 0.31 | 6/6 |
| click-option-conflicts-and-dependencies | 18 | 0.0 | 1.0, 1.0, 1.0 | 12/12 (100 %) | 0.61 | 6/6 |
| click-envvar-file-indirection | 19 | 0.0 | 1.0, 1.0, 1.0 | 12/12 (100 %) | 0.63 | 6/6 |
| click-completion-skip-deprecated | 14 | 0.0 | 1.0, 1.0, 1.0 | 12/12 (100 %) | 0.07 | 6/6 |

Every task keeps all **2,434** existing click tests as pass-to-pass. 30 ideas → 18 passed the
automatic gates → 5 validated tasks (4 automatic repairs on 2 tasks), all pairwise diverse.
Honest caveat: both Claude agents solved every task in every attempt, so the tasks are
*valid and well specified* but **easy for current frontier agents** — see
[docs/TECHNICAL.md §8](docs/TECHNICAL.md#8-limitations-and-future-work).

Full details: **[validation/VALIDATION_REPORT.md](validation/VALIDATION_REPORT.md)**, the
machine-readable [validation/results.json](validation/results.json) and the
self-contained [validation/dashboard.html](validation/dashboard.html).

## Architecture

```mermaid
flowchart LR
    subgraph inputs[Inputs]
      R[(click @ 8.5.1<br/>local clone)]
      C[config/click.yaml<br/>repo adapter]
      K[(cache/llm<br/>replayable LLM responses)]
    end
    R --> P1[1 prepare<br/>verify tag hash, build image,<br/>baseline suite x3]
    C --> P1
    P1 --> P2[2 analyse<br/>AST repo map]
    P2 --> P3[3 ideate<br/>6 ideas x 5 categories]
    K -.-> P3
    P3 --> G{gates<br/>bug-fix, network, scope,<br/>deprecated API, novelty}
    G --> P4[4 specify<br/>instruction.md]
    P4 --> P5[5 implement<br/>edit blocks -> solution.patch]
    P4 --> P6[6 test-gen<br/>new pytest module]
    P5 --> V[7 validate in Docker<br/>clean fails / gold passes,<br/>local grader nop/oracle]
    P6 --> V
    V -->|failure| RP[repair loop<br/>LLM gets the error]
    RP --> V
    V --> M[mutation + partial credit<br/>>= 90% kill]
    M --> AC[anti-cheat<br/>cheater solution, held-out,<br/>leakage, integrity]
    AC --> AL[LLM spec-test<br/>alignment review]
    AL --> D{diversity<br/>TF-IDF + symbols + LLM}
    D -->|too similar| P4
    D --> P8[8 package<br/>Harbor task folder]
    P8 --> H[9 harbor run<br/>nop x1, oracle x3]
    P8 --> CAL[D1 calibrate<br/>real coding agents, k=3]
    H --> REP[10 report<br/>results.json, report,<br/>scorecards, dashboard]
    CAL --> REP
```

## Quick start (judges: replay mode, no API key)

Requirements: Docker (daemon running), Python **3.12** (Harbor 0.25 needs ≥ 3.12), git,
make. Network is needed once, to clone click and build the image; the tests themselves run
offline.

```bash
git clone <this repo> crucible && cd crucible
make all          # setup + regenerate the 5 tasks from cache/ + report  (~15-25 min, mostly Docker)
make harbor       # official Harbor runs: nop once + oracle 3x per task   (~20 min)
make reproducible # git diff --exit-code tasks/  -> regenerated tasks are byte-identical
```

`./run.sh` does all of the above in one go (`SKIP_HARBOR=1 ./run.sh` skips Harbor).
Replay mode is the default: every LLM call is looked up by the SHA-256 of its prompt in
`cache/llm/`; a missing entry is a hard, clearly explained error — never a silent API
call.

### Run the official Harbor checks by hand

```bash
pip install "harbor==0.25.*"   # or use .venv from `make setup`
export PYTHONUTF8=1             # Windows consoles only
for t in tasks/*/; do
  harbor run -p "$t" -a nop    -k 1 -o jobs --no-delete -y   # reward must be 0.0
  harbor run -p "$t" -a oracle -k 1 -o jobs --no-delete -y   # reward must be 1.0
done
harbor lint tasks/*
```

## Live mode (regenerate with a model)

```bash
export ANTHROPIC_API_KEY=...          # read only from the environment, never committed
python -m crucible all --live         # cache misses go to the Anthropic API (claude-opus-5-5)
CRUCIBLE_MODEL=claude-sonnet-5-5 python -m crucible all --live   # any model
```

Live calls stream through the official `anthropic` SDK with retries and exponential
backoff with jitter, and every response is written to `cache/llm/` so the run becomes
replayable. A third mode, `--session`, writes cache misses to `cache/pending/` for an
external model to answer (`python -m crucible answer --pending-file ... --response-file ...`);
it is how this submission's cache was built — see
[docs/TECHNICAL.md](docs/TECHNICAL.md#model-choices).

## Difficulty calibration with real agents

```bash
python -m crucible calibrate                       # replays recorded agent attempts through Harbor
CRUCIBLE_LIVE_AGENTS=claude-code:claude-sonnet-5-5 python -m crucible calibrate   # live Harbor agents (needs keys)
```

## Repository layout

```
crucible/                 the pipeline (python -m crucible ...)
  stages/                 prepare, analyse, ideate, author (specify/implement/test-gen/repair),
                          validate, diversity, package, harbor_run, calibrate, report, dashboard
  templates/              Dockerfile, solve.sh, test.sh, grade.py, pytest reporter, task.toml
  mutate.py               AST mutation engine (12 operators + partial-hunk mutants)
  llm.py                  single LLM client: cache, replay/live/session, retries
  harbor_agents.py        PatchReplayAgent (grades recorded agent attempts in Harbor)
config/click.yaml         repo adapter: tag, hash, image, test command, categories
cache/llm/                committed LLM responses (replay mode)
tasks/                    the 5 generated Harbor tasks (committed, inspectable)
validation/               results.json, VALIDATION_REPORT.md, dashboard.html, harbor/ raw logs,
                          agent_runs/, scorecards/, funnel.json, novelty.json, logs/
docs/                     TECHNICAL.md, harbor_notes.md, DEMO_SCRIPT.md, SUBMISSION_TEXT.md, DECK_OUTLINE.md
tests_pipeline/           unit tests for the pipeline itself
```

## Why this matters for Innodata

Evaluation data for coding agents is only valuable if it is *correct*, *hard to game* and
*cheap to reproduce*. Crucible turns those properties into automated gates: a task ships
only if the reference passes and the unmodified repo fails, if ≥ 90 % of deliberately
broken solutions are caught, if a hard-coding "cheater" cannot score 1.0, if an LLM
reviewer finds no hidden requirement, and if real Harbor agrees. Each validated task costs
cents of model time, and anyone can regenerate the exact same bytes without an API key.

## Team

Team **Crucible** — members: _add names and roles here before submitting_.
Built with Claude Code (Claude Opus 5.5) as the engineering assistant; all models and
tools are declared in [docs/TECHNICAL.md](docs/TECHNICAL.md).

## License

Pipeline code: MIT. Generated tasks contain patches against click (BSD-3-Clause).
