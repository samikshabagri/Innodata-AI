# Hack2skill submission text

Each block below is under 1000 characters (portal limit 1024). Character counts are
checked by `tests_pipeline/test_docs.py`.

## Prototype Brief

<!-- brief:start -->
Crucible is a production line for AI coding-agent evaluation data: validated, mutation-tested, cheat-resistant, difficulty-calibrated, and reproducible with no API key. It reads pallets/click at release 8.5.1 and automatically turns ranked feature ideas into Harbor 0.25 tasks: issue-style instruction.md, reference patch, hidden pytest suite with SWE-bench fail_to_pass/pass_to_pass lists, and a Dockerfile pinned to the release hash. Every task must pass gates: novelty against upstream main, unmodified repo fails and reference passes, at least 90% of auto-generated broken solutions caught, a hard-coding cheater cannot score 1.0, an LLM reviewer finds no hidden requirement, and real harbor run gives nop 0.0 and oracle 1.0 three times. 30 ideas became 5 diverse tasks; tasks that 30 blind Claude-agent attempts all solved were automatically hardened and re-validated. One command (make all) regenerates identical tasks from cached model responses.
<!-- brief:end -->

## Technology Stack

<!-- stack:start -->
Python 3.12 pipeline (stdlib ast, subprocess, hashlib, tomllib) with pinned deps: harbor 0.25.0, anthropic 2.16.0, PyYAML, pytest, ruff. Docker (python:3.12.8-slim-bookworm, pinned) builds click 8.5.1 at a verified commit; tests run offline with Harbor's separate verifier and no-network mode. Model: Claude Opus 5.5 (claude-opus-5-5) for ideation, specs, implementation, tests, repair, cheater, alignment, diversity and scorecard judging; Claude Sonnet and Haiku agents for difficulty calibration. Content-addressed caches (SHA-256 of prompt) give replay mode with no API key; live mode streams through the Anthropic SDK with retries and backoff. Custom AST mutation engine, stdlib pytest reporter plugin, TF-IDF diversity, Harbor PatchReplayAgent, self-contained HTML dashboard, GitHub Actions CI. Built with Claude Code.
<!-- stack:end -->
