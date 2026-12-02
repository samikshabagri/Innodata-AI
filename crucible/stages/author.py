"""Stages 4-6 - specify, implement, test-gen (+ repair) for one candidate idea."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..config import Config
from ..llm import LLMClient, extract_block
from ..log import StageError
from ..sandbox import diff, fresh_checkout, git

SYSTEM_MAINTAINER = (
    "You are a meticulous senior maintainer of pallets/click. You write precise, "
    "idiomatic code and documentation in click's existing style. You follow the "
    "requested output format exactly."
)

SPECIFY = """Write the GitHub feature request (instruction.md) for the click feature below.
It is the ONLY thing an AI coding agent will see, and hidden tests will check it.

Rules:
- Read like a well-written GitHub issue: a title, Motivation, Proposed behaviour,
  Public API (exact names, signatures, defaults, where it is exported), error
  messages and exit codes verbatim, edge cases, and a few short usage examples.
- Specify EVERY behaviour a test could check. No hidden requirements.
- Do NOT include the implementation, and do NOT include test code.
- Examples may show inputs/outputs, but tests will also use other inputs, so
  describe the general rule, not just examples.
- Say that the change must be made in `src/click/` (only changes there are graded)
  and that existing behaviour and tests must keep working.

Repository: pallets/click at {tag} ({base_commit})
Category: {category}
Feature idea (from ideation):
{idea}

Answer with the complete file in a single ```markdown fenced block.
"""

IMPLEMENT = """Implement the feature request below in click as a reviewed, merge-ready change.

Constraints:
- Only edit files under src/click/. Do not touch tests.
- Follow click's style: type hints, docstrings with `.. versionadded:: 8.6` notes,
  export new public names from `click/__init__.py`.
- Do not change what existing classes return from `to_info_dict` (existing tests
  compare it exactly); a NEW class may define its own `to_info_dict`.
- Behaviour must match the request exactly (messages verbatim).

Output format: one or more edit blocks, each exactly:

<<<<<<< SEARCH path/relative/to/repo
lines copied verbatim from the current file (must match exactly once)
=======
replacement lines
>>>>>>> REPLACE

# Feature request
{instruction}

# Current source of the files you will most likely need
{sources}
"""

TESTGEN = """Write the hidden pytest test module for the feature request below.

Rules:
- One new module, saved as `{dest}`. Never modify existing tests.
- Deterministic and offline: no network, no sleeping, no wall-clock reads, no
  real credentials; use `tmp_path` / `monkeypatch` for files and env vars.
- Each test must FAIL on unmodified click and PASS with a correct implementation.
  Access new APIs inside test functions (never at import time) so that a partial
  implementation earns partial credit test-by-test.
- Every assertion must follow from a statement in the feature request. Assert
  exact messages/exit codes only where the request gives them verbatim.
- At least a third of the tests must use inputs that do NOT appear in the
  request's examples (held-out cases), so special-casing examples cannot pass.
- Use the existing `runner` fixture (a `click.testing.CliRunner`) from
  tests/conftest.py where a CLI invocation is needed.
- 10-20 focused tests, descriptive names, no parametrize ids that contain spaces.

# Feature request
{instruction}

Answer with the complete module in a single ```python fenced block.
"""

REPAIR = """A candidate task failed automatic validation. Fix it.

# Feature request (instruction.md)
{instruction}

# Current reference implementation (diff against base)
```diff
{patch}
```

# Current test module ({dest})
```python
{tests}
```

# Validation failure
{failure}

Decide whether the implementation, the tests, or both are wrong with respect to the
feature request (the request is authoritative). Answer with:
1. a short ```text block explaining the diagnosis,
2. if the implementation must change: edit blocks (same SEARCH/REPLACE format, applied
   to the ORIGINAL base files, i.e. the complete set of edits from scratch),
3. if the tests must change: the complete new module in a ```python block.
"""

EDIT_RE = re.compile(
    r"<<<<<<< SEARCH ([^\n]+)\n(.*?)\n?=======\n(.*?)\n?>>>>>>> REPLACE", re.S
)


def parse_edits(text: str) -> list[tuple[str, str, str]]:
    return [(m.group(1).strip(), m.group(2), m.group(3)) for m in EDIT_RE.finditer(text)]


def apply_edits(repo: Path, edits: list[tuple[str, str, str]], allowed: list[str]) -> None:
    if not edits:
        raise StageError("implement", "response contained no edit blocks")
    for path, search, replace in edits:
        if not any(path.startswith(a + "/") for a in allowed) or "/tests/" in f"/{path}":
            raise StageError("implement", f"edit outside graded paths: {path}")
        f = repo / path
        if not search.strip():
            if f.exists():
                raise StageError("implement", f"empty SEARCH for existing file {path}")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(replace + "\n", encoding="utf-8", newline="\n")
            continue
        if not f.exists():
            raise StageError("implement", f"edit targets missing file {path}")
        src = f.read_text(encoding="utf-8")
        n = src.count(search)
        if n != 1:
            raise StageError("implement", f"SEARCH block matches {n} times in {path}:\n{search[:300]}")
        f.write_text(src.replace(search, replace, 1), encoding="utf-8", newline="\n")


def build_patch(cfg: Config, workdir: Path, edits: list[tuple[str, str, str]]) -> str:
    fresh_checkout(cfg.paths.repo, workdir, cfg.base_commit)
    apply_edits(workdir, edits, cfg.repo["graded_paths"])
    return diff(workdir, cfg.base_commit, cfg.repo["graded_paths"])


def sources_for(cfg: Config, files: list[str]) -> str:
    parts = []
    for f in files:
        body = git(cfg.paths.repo, "show", f"{cfg.base_commit}:{f}", check=False)
        if body:
            parts.append(f"## {f}\n```python\n{body}```")
    return "\n\n".join(parts)


def feature_dest(idea: dict[str, Any]) -> str:
    return f"tests/test_feature_{idea['slug'].replace('-', '_')}.py"


def specify(cfg: Config, llm: LLMClient, idea: dict[str, Any]) -> str:
    public = {k: idea[k] for k in ("title", "summary", "public_api", "touches")}
    prompt = SPECIFY.format(tag=cfg.repo["tag"], base_commit=cfg.base_commit,
                            category=idea["category"], idea=json.dumps(public, indent=1))
    return extract_block(llm.complete("specify", SYSTEM_MAINTAINER, prompt).text, "markdown")


def implement(cfg: Config, llm: LLMClient, idea: dict[str, Any], instruction: str) -> list[tuple[str, str, str]]:
    files = sorted(set(idea["touches"]) | {f"{cfg.repo['source_dir']}/__init__.py"})
    prompt = IMPLEMENT.format(instruction=instruction, sources=sources_for(cfg, files))
    return parse_edits(llm.complete("implement", SYSTEM_MAINTAINER, prompt).text)


def testgen(llm: LLMClient, idea: dict[str, Any], instruction: str) -> str:
    prompt = TESTGEN.format(dest=feature_dest(idea), instruction=instruction)
    return extract_block(llm.complete("testgen", SYSTEM_MAINTAINER, prompt).text, "python")


def repair(llm: LLMClient, idea: dict[str, Any], instruction: str, patch: str, tests: str,
           failure: str) -> tuple[list[tuple[str, str, str]] | None, str | None, str]:
    prompt = REPAIR.format(instruction=instruction, patch=patch, dest=feature_dest(idea),
                           tests=tests, failure=failure[-6000:])
    text = llm.complete("repair", SYSTEM_MAINTAINER, prompt).text
    edits = parse_edits(text) or None
    try:
        new_tests: str | None = extract_block(text, "python")
    except ValueError:
        new_tests = None
    try:
        why = extract_block(text, "text").strip()
    except ValueError:
        why = ""
    return edits, new_tests, why
