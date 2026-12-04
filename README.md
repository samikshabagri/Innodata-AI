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
| [`click-duration-type-with-iso-and-formatting`](tasks/click-duration-type-with-iso-and-formatting/instruction.md) | new parameter type | `click.Duration`: compact (`1h30m`) and ISO 8601 (`PT1H30M`) input, negatives, canonical `Duration.format`, `--help` defaults |
| [`click-help-sections-for-options-and-commands`](tasks/click-help-sections-for-options-and-commands/instruction.md) | help formatting | `help_group` for options *and* subcommands, `help_sections_order`, per-section short-help width |
| [`click-option-constraints-with-required-when`](tasks/click-option-constraints-with-required-when/instruction.md) | option interactions | `conflicts_with` / `depends_on` (provided-ness) and `required_when` (final values incl. defaults) |
| [`click-envvar-files-with-context-default`](tasks/click-envvar-files-with-context-default/instruction.md) | env-var / default resolution | `*_FILE` variables per option and context-wide (`auto_envvar_file_suffix`), line-split multi-values, help listing |
| [`click-deprecated-choices-and-completion`](tasks/click-deprecated-choices-and-completion/instruction.md) | shell completion | `Choice(deprecated_choices=...)` warnings and hiding, deprecated items as completion *fallbacks* |

These are the **hardened** versions: the pipeline's first five tasks were solved by every
calibration agent in every attempt, so its harden stage generated a deeper variant of each
feature and re-ran every gate (the originals are documented in the validation report).

### Results at a glance

| Task | F2P tests | Harbor nop | Harbor oracle ×3 | Mutants killed | Cheater reward | Blind agent solves (Sonnet + Haiku, k=3 each) |
|---|---|---|---|---|---|---|
| click-duration-type-with-iso-and-formatting | 104 | 0.0 | 1.0, 1.0, 1.0 | 12/12 (100 %) | 0.37 | **3/6** (Sonnet 1/3, Haiku 2/3) |
| click-help-sections-for-options-and-commands | 12 | 0.0 | 1.0, 1.0, 1.0 | 12/12 (100 %) | 0.00 | 6/6 |
| click-option-constraints-with-required-when | 30 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92 %) | 0.53 | 6/6 |
| click-envvar-files-with-context-default | 30 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92 %) | 0.43 | 6/6 |
| click-deprecated-choices-and-completion | 27 | 0.0 | 1.0, 1.0, 1.0 | 11/12 (92 %) | 0.11 | 6/6 |

Every task keeps all **2,434** existing click tests as pass-to-pass. 30 ideas → 18 passed the
automatic gates → 5 validated tasks → 5 hardened variants (all re-validated, diverse).
Honest caveat on difficulty: after one hardening round only the Duration task is
"hard but solvable" for current Claude agents; the other four are valid and well specified
but still solved in every attempt — see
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
    D --> HD{harden<br/>always solved by<br/>calibration agents?}
    HD -->|yes: deeper variant,<br/>all gates again| P4
    HD --> P8[8 package<br/>Harbor task folder]
    P8 --> H[9 harbor run<br/>nop x1, oracle x3]
    P8 --> CAL[D1 calibrate<br/>real coding agents, k=3]
    H --> REP[10 report<br/>results.json, report,<br/>scorecards, dashboard]
    CAL --> REP
```

## Quick start (judges: replay mode, no API key)

Requirements: Docker (daemon running, Linux containers), Python **≥ 3.12** (Harbor 0.25
needs it), git. No API key. Network is needed once, to clone click and build the image; the
tests themselves run offline. Pick whichever entry point fits the machine; all of them run
the same preflight check first and stop with a concrete fix if something is missing:

| Machine | One command | Without Harbor (faster) |
|---|---|---|
| Linux / macOS | `./run.sh` | `SKIP_HARBOR=1 ./run.sh` |
| Windows (PowerShell, no make/bash) | `powershell -ExecutionPolicy Bypass -File .\run.ps1` | `... .\run.ps1 -SkipHarbor` |
| Any host with only Docker (no local Python) | `docker/run.sh` (Windows PowerShell: `.\docker\run.ps1`) | `docker/run.sh all` |
| With make | `make verify` | `make all` |

Example on Windows (PowerShell), from nothing to the dashboard:

```powershell
git clone https://github.com/samikshabagri/Innodata-AI.git crucible
cd crucible
powershell -ExecutionPolicy Bypass -File .\run.ps1   # ~55 min with Harbor; ends with "tasks/ reproduced byte-for-byte"
start validation\dashboard.html                       # open the dashboard in the browser
```

On Linux/macOS open it with `xdg-open validation/dashboard.html` (Linux) or
`open validation/dashboard.html` (macOS). The run also writes
`validation/VALIDATION_REPORT.md` and `validation/results.json`.

```bash
python -m crucible doctor   # preflight only: python, docker, harbor, cache, line endings, network
```

Step by step with make:

```bash
git clone <this repo> crucible && cd crucible
make all          # setup + doctor + regenerate the 5 tasks from cache/ + report  (~40 min, mostly Docker)
make harbor       # official Harbor runs: nop once + oracle 3x per task   (~20 min)
make reproducible # git diff --exit-code tasks/  -> regenerated tasks are byte-identical
```

`docker/run.sh` builds `docker/Dockerfile` (Python 3.12, git, Docker CLI + Compose, pinned
deps) and drives the **host** Docker daemon through `/var/run/docker.sock`, mounting the repo
at the same absolute path so the task containers and Harbor see the same files.
Do not regenerate `tasks/` while `harbor`/`calibrate` is running (they read the same folders).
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

### Troubleshooting

- `python -m crucible doctor` checks Python ≥ 3.12, Docker (Linux containers), Harbor and the
  replay cache, and prints a fix for anything missing.
- `[FAIL] docker daemon running`: Docker Desktop is installed but not started. `run.ps1` now
  starts it and waits up to 4 minutes; otherwise start Docker Desktop yourself, wait until it
  says "Engine running", and re-run.
- `EnvironmentStartTimeoutError` from `harbor run` means Docker did not start the container in
  time (seen once after the host had been idle for hours). It is a host problem, not a task
  problem: restart Docker Desktop and re-run the same command.
- `command timed out after 900s` during `generate`: a test container hung (usually an
  overloaded Docker host — e.g. other heavy containers running). The container is removed and
  retried once automatically; if it still fails, give Docker Desktop more CPU/RAM, stop other
  containers and re-run — finished stages are reused.
- Windows PowerShell refuses to run the scripts: use
  `powershell -ExecutionPolicy Bypass -File .\run.ps1`.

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
about a dollar of model time, and anyone can regenerate the exact same bytes without an API key.

## Team

Team **Crucible** — members: Samiksha Bagri and Natik Juyal .All models and
tools are declared in [docs/TECHNICAL.md](docs/TECHNICAL.md).

## License

Pipeline code: MIT. Generated tasks contain patches against click (BSD-3-Clause).
