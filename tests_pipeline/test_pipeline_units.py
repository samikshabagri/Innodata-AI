"""Unit tests for Crucible itself (no Docker, no network, no API key)."""

from __future__ import annotations

import ast
import json
import tomllib
from pathlib import Path

import pytest

from crucible import mutate
from crucible.config import load_config
from crucible.llm import LLMClient, PendingResponse, extract_block, extract_json
from crucible.log import StageError
from crucible.sandbox import render, template
from crucible.stages import author, diversity, ideate

ROOT = Path(__file__).resolve().parent.parent

SRC = """def f(x, limit=3):
    if x > limit and x != 0:
        return x + 1
    y = not x
    return "big"
"""
PATCH = """diff --git a/m.py b/m.py
--- a/m.py
+++ b/m.py
@@ -1,0 +1,5 @@
+def f(x, limit=3):
+    if x > limit and x != 0:
+        return x + 1
+    y = not x
+    return "big"
"""


def test_cache_key_is_stable_and_sensitive():
    k1 = LLMClient.key_for("s", "m", "sys", "p")
    assert k1 == LLMClient.key_for("s", "m", "sys", "p")
    assert k1 != LLMClient.key_for("s", "m", "sys", "p2")
    assert k1 != LLMClient.key_for("s2", "m", "sys", "p")


def test_replay_miss_is_a_clear_error(tmp_path):
    llm = LLMClient(tmp_path / "c", tmp_path / "p", "claude-opus-5-5", mode="replay")
    with pytest.raises(StageError, match="replay mode"):
        llm.complete("ideate", "sys", "prompt")


def test_session_mode_roundtrip(tmp_path):
    llm = LLMClient(tmp_path / "c", tmp_path / "p", "claude-opus-5-5", mode="session")
    with pytest.raises(PendingResponse):
        llm.complete("stage", "system text", "prompt text\nline 2")
    pending = next((tmp_path / "p").glob("*.md"))
    stage, key = pending.stem.split("__")
    llm.answer(stage, key, '```json\n{"ok": 1}\n```', "test")
    replay = LLMClient(tmp_path / "c", tmp_path / "p", "claude-opus-5-5", mode="replay")
    res = replay.complete("stage", "system text", "prompt text\nline 2")
    assert res.json() == {"ok": 1}
    assert replay.usage[0]["provenance"] == "test"


def test_extract_helpers_support_nested_fences():
    text = "intro\n````markdown\n# T\n```python\nx = 1\n```\nend\n````\n"
    assert extract_block(text, "markdown") == "# T\n```python\nx = 1\n```\nend\n"
    assert extract_json('noise ```json\n{"a": [1]}\n```') == {"a": [1]}


def test_edit_blocks_parse_and_apply(tmp_path):
    (tmp_path / "src" / "pkg").mkdir(parents=True)
    f = tmp_path / "src" / "pkg" / "a.py"
    f.write_text("x = 1\ny = 2\n")
    edits = author.parse_edits("<<<<<<< SEARCH src/pkg/a.py\ny = 2\n=======\ny = 3\n>>>>>>> REPLACE\n")
    author.apply_edits(tmp_path, edits, ["src"])
    assert f.read_text() == "x = 1\ny = 3\n"
    with pytest.raises(StageError, match="outside graded paths"):
        author.apply_edits(tmp_path, [("tests/t.py", "", "x")], ["src"])
    with pytest.raises(StageError, match="matches 0 times"):
        author.apply_edits(tmp_path, [("src/pkg/a.py", "nope", "x")], ["src"])


def test_added_lines():
    assert mutate.added_lines(PATCH) == {"m.py": {1, 2, 3, 4, 5}}


def test_mutants_compile_differ_and_are_deterministic():
    a = mutate.generate({"m.py": SRC}, PATCH, 10, seed=7)
    b = mutate.generate({"m.py": SRC}, PATCH, 10, seed=7)
    assert [m.new_source for m in a] == [m.new_source for m in b]
    assert len({m.operator for m in a}) >= 5
    for m in a:
        assert m.new_source != SRC
        ast.parse(m.new_source)


def test_partial_patches_drop_one_hunk():
    two = PATCH + "@@ -9,0 +10,1 @@\n+z = 1\n"
    parts = mutate.partial_patches(two)
    assert len(parts) == 2
    assert all(p.count("@@ -") == 1 for _, p in parts)


@pytest.mark.parametrize(
    ("title", "is_bug"),
    [
        ("Let CliRunner fix the terminal width", False),
        ("Fix a crash in Choice", True),
        ("Regression in help output", True),
        ("Add a Duration type", False),
    ],
)
def test_bugfix_gate(title, is_bug):
    assert bool(ideate.BUGFIX_RE.search(title)) is is_bug


def test_tfidf_and_symbols():
    sims = diversity.tfidf_cosine(
        {
            "a": "duration timedelta parse units",
            "b": "duration timedelta parse units",
            "c": "completion deprecated commands",
        }
    )
    assert sims[("a", "b")] == 1.0
    assert sims[("a", "c")] == 0.0
    patch = "+++ b/src/click/core.py\n@@ -1 +1 @@ def format_options(self):\n+    def helper():\n"
    assert diversity.touched_symbols(patch) == {
        "src/click/core.py",
        "src/click/core.py:format_options",
        "src/click/core.py:helper",
    }


def test_templates_render_valid_toml_and_python():
    cfg = load_config(ROOT / "config" / "click.yaml")
    toml = template(
        "task.toml.tmpl",
        task_id="t",
        description="d",
        keywords='["k"]',
        repo_name="r",
        repo_url="u",
        base_tag="1",
        base_commit="c",
        license="l",
        language="python",
        category="x",
        category_title="X",
        difficulty="medium",
        version="1",
        model="m",
        feature_test_dest="tests/t.py",
        n_f2p=1,
        n_p2p=2,
        solution_files='["a"]',
        lines_changed=3,
        workdir="/app",
        graded_paths="src",
    )
    data = tomllib.loads(toml)
    assert data["verifier"]["environment_mode"] == "separate"
    assert data["verifier"]["network_mode"] == "no-network"
    assert data["agent"]["user"] == "agent"
    ast.parse(template("grade.py", workdir=cfg.docker["workdir"]))
    assert render("{a}{b}", a=1) == "1{b}"


def test_committed_tasks_are_well_formed():
    tasks = [d for d in (ROOT / "tasks").iterdir() if (d / "task.toml").exists()]
    for d in tasks:
        for rel in (
            "instruction.md",
            "environment/Dockerfile",
            "solution/solve.sh",
            "solution/solution.patch",
            "tests/test.sh",
            "tests/grade.py",
            "tests/fail_to_pass.json",
            "tests/pass_to_pass.json",
        ):
            assert (d / rel).exists(), f"{d.name}: missing {rel}"
        f2p = json.loads((d / "tests" / "fail_to_pass.json").read_text())
        p2p = json.loads((d / "tests" / "pass_to_pass.json").read_text())
        assert f2p and p2p and not set(f2p) & set(p2p)
        meta = tomllib.loads((d / "task.toml").read_text())["metadata"]
        assert len(meta["base_commit"]) == 40
        assert all(not f.startswith("tests/") for f in meta["solution_files"])


def test_semantic_key_ignores_docstrings_and_quote_style():
    a = 'def f():\n    """Doc."""\n    return ", ".join(x)\n'
    b = "def f():\n    return ', '.join(x)\n"
    c = "def f():\n    return '; '.join(x)\n"
    assert mutate.semantic_key(a) == mutate.semantic_key(b)
    assert mutate.semantic_key(a) != mutate.semantic_key(c)
