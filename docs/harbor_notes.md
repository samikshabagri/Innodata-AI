# Harbor 0.25 — what we learned and how Crucible matches it

Everything below was read from the installed package (`pip show -f harbor`,
`harbor/models/task/*.py`, `harbor/agents/oracle.py`, `harbor/verifier/verifier.py`,
`harbor/trial/single_step.py`, `harbor/lint/*.py`), the CLI help (`harbor --help`,
`harbor run --help`, `harbor init --help`, `harbor lint --help`) and the template
produced by `harbor init crucible/demo --task --include-standard-metadata`. Then we
built a throwaway probe task and ran `oracle` against it in Docker before writing
the generator.

## Install

- `pip install "harbor==0.25.*"` needs **Python >= 3.12** (every 0.x release declares
  `Requires-Python >=3.12`). We pin `harbor==0.25.0`.
- On Windows, set `PYTHONUTF8=1`: Harbor prints `✓`, which the default cp1252 console
  cannot encode (`harbor init` crashed with `UnicodeEncodeError` without it).

## Task layout (`harbor/models/task/paths.py`)

```
instruction.md        the only thing the agent sees
task.toml             config (schema_version "1.4")
environment/          Dockerfile (or docker-compose.yaml) for the agent container
solution/solve.sh     run by the oracle agent (solve.sh preferred over solve.bat)
tests/test.sh         run by the verifier; must write /logs/verifier/reward.txt or reward.json
```

## task.toml schema (from `harbor/models/task/config.py`)

- `[task]` name/version/description/keywords/authors (package info).
- `[metadata]` is a free-form `dict[str, Any]` — we put `repo`, `base_commit`,
  `license`, `category`, F2P/P2P counts etc. there.
- `[verifier]`: `timeout_sec`, `env`, `user`, `environment_mode` (`shared`|`separate`),
  `environment`, `network_mode`, `allowed_hosts`, and `[[verifier.collect]]` hooks.
- `[agent]`: `timeout_sec`, `user`, network policy.
- `[environment]`: `build_timeout_sec`, `cpus`, `memory_mb`, `network_mode`
  (`public` default, `no-network`, `allowlist`), `docker_image`, `os`.
- top-level `artifacts = [...]`: container paths collected after the agent phase.

## How the oracle applies `solution/`

`OracleAgent.run` uploads `solution/` to `/solution` in the agent container and runs
`solve.sh` (chmod'ed if needed), logging to `/logs/agent/oracle.txt`. Our `solve.sh`
is just `cd /app && git apply /solution/solution.patch`.

## How tests run and how the reward is read

`Verifier.verify` uploads `tests/` to `/tests`, runs `tests/test.sh`, then reads
`/logs/verifier/reward.json` (dict of floats) or `reward.txt` (one float). A missing or
empty reward file raises `RewardFileNotFoundError`/`RewardFileEmptyError`, which shows up
as a **null reward** — so our grader always writes a number (0.0 on any crash).

## Verifier modes — why we use `separate`

`harbor lint` flags `shared-verifier` and `root-agent` by default: running tests in the
agent's own sandbox lets an agent tamper with the grader. In `separate` mode
(`trial/single_step.py`) the agent container is stopped after artifact collection and
the verifier runs in a **fresh container built from `environment/`**; collected
artifacts are re-materialised at their original paths (`trial/artifact_handler.py`).

Crucible therefore:

1. runs the agent as the non-root user `agent` (`[agent] user = "agent"`);
2. uses a `[[verifier.collect]]` hook to snapshot the agent's work as
   `git diff --cached --binary <base_commit> -- src` into `/tmp/agent_patch/agent.patch`
   (declared in `artifacts`);
3. in the clean verifier container, `tests/test.sh` applies that patch and runs the
   grader. Only changes under `src/` count, so an agent cannot edit existing tests,
   conftest, or the grader;
4. sets `[verifier] network_mode = "no-network"` — tests are provably offline.

The probe task confirmed all of this end-to-end (oracle → 1.0; the patch arrived in the
verifier container; an outbound HTTPS request from `test.sh` failed).

## Reward rule implemented in `tests/grade.py`

```
any PASS_TO_PASS test not passing  -> 0.0
otherwise                          -> passed(FAIL_TO_PASS) / len(FAIL_TO_PASS)
```

Per-test outcomes come from a 30-line stdlib pytest plugin (`tests/crucible_report.py`,
loaded with `-p crucible_report`) so node ids match `fail_to_pass.json` /
`pass_to_pass.json` exactly — no third-party pytest plugins and no network at test time.

## Results on disk

`harbor run ... -o <jobs> --job-name <name>` writes `<jobs>/<name>/result.json` (job
summary) and `<jobs>/<name>/<trial>/result.json` whose `verifier_result.rewards.reward`
is the reward; `exception_info` is set when the environment crashed. Crucible copies these
plus `trial.log` and the verifier's `reward.txt`/`grading.json` to `validation/harbor/`.

## Built-in agents

`harbor run --help` lists `nop`, `oracle` and many real agents (`claude-code`, `codex`,
`aider`, `openhands`, `mini-swe-agent`, `terminus-2`, ...) plus custom import paths
(`module:Class`). Crucible adds `crucible.harbor_agents:PatchReplayAgent` to grade
recorded attempts of external coding agents through the same verifier.

## Lint

`harbor lint tasks/*` passes for all generated tasks (rules: invalid config, unknown
fields, shared verifier, root agent, unpinned Python deps, verifier runtime installs,
verifier network downloads, agent-image test leaks, ...). The base image is pinned by tag
(`python:3.12.8-slim-bookworm`) and `pytest==8.4.1` is pinned and installed at build time.
