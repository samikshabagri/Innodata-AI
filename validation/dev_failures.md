# Development failures and how the pipeline was fixed

Honest log of problems hit while building Crucible. Every fix was made in the
pipeline code and the outputs were regenerated; no generated task was edited by hand.

| # | Stage | What went wrong | Pipeline fix |
|---|-------|-----------------|--------------|
| 1 | environment | Harbor 0.25 requires Python >= 3.12; the machine default was 3.11. | Pinned Python 3.12 venv; documented in README. |
| 2 | prepare | 24 existing click tests (`test_echo_via_pager`) failed in `python:3.12-slim` because `less` is missing, so pass_to_pass would have been incomplete. | `less` added to `docker.apt_packages` in `config/click.yaml`; baseline is now 2434/2434 stable over 3 runs. |
| 3 | ideate | Deprecated-API gate extracted every backticked name on a changelog line mentioning "deprecat", flagging `Command`, `Group`, `deprecated` itself. | Only the *subject* of "Deprecate X" / "X is deprecated" is extracted (6 names, incl. `isolated_filesystem`). |
| 4 | ideate | Bug-fix gate matched the verb "fix" in "Let CliRunner fix the terminal width" (a feature). | Regex now requires bug-fix phrasing ("fix a bug", "crash", "regression"); the idea is now rejected correctly by the novelty gate instead (`terminal_width` exists). |
