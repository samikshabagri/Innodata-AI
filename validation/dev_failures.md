# Development failures and how the pipeline was fixed

Honest log of problems hit while building Crucible. Every fix was made in the
pipeline code and the outputs were regenerated; no generated task was edited by hand.

| # | Stage | What went wrong | Pipeline fix |
|---|-------|-----------------|--------------|
| 1 | environment | Harbor 0.25 requires Python >= 3.12; the machine default was 3.11. | Pinned Python 3.12 venv; documented in README. |
| 2 | prepare | 24 existing click tests (`test_echo_via_pager`) failed in `python:3.12-slim` because `less` is missing, so pass_to_pass would have been incomplete. | `less` added to `docker.apt_packages` in `config/click.yaml`; baseline is now 2434/2434 stable over 3 runs. |
| 3 | ideate | Deprecated-API gate extracted every backticked name on a changelog line mentioning "deprecat", flagging `Command`, `Group`, `deprecated` itself. | Only the *subject* of "Deprecate X" / "X is deprecated" is extracted (6 names, incl. `isolated_filesystem`). |
| 4 | ideate | Bug-fix gate matched the verb "fix" in "Let CliRunner fix the terminal width" (a feature). | Regex now requires bug-fix phrasing ("fix a bug", "crash", "regression"); the idea is now rejected correctly by the novelty gate instead (`terminal_width` exists). |
| 5 | implement | Prototyping the three new `Option` arguments with the original implement prompt ("keep `to_info_dict` in sync") broke 6 existing tests in `tests/test_info_dict.py`, which compare `Option.to_info_dict()` exactly. Existing tests may never change, so this would have produced P2P failures under the oracle. | Implement prompt now forbids changing existing classes' `to_info_dict`; specs state introspection output is unchanged. The P2P gate in `validate` would have rejected such a solution anyway. |
| 6 | validate/mutation | First mutation run on `click-duration-param-type` scored 10/12 (83% < 90%) and triggered a test-repair request. Both survivors were **equivalent mutants**: M04 rewrote the return annotation `-> timedelta \| None` to `-> timedelta \| 0` (annotations are never evaluated under `from __future__ import annotations`), M09 changed the sentinel `last = -1` to `-2`. | The mutator now skips every node inside a type annotation (and value-less class-body annotations). Remaining equivalent mutants are reported honestly as survivors rather than hidden. |
