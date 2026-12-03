"""Stage 2 - analyse: AST map of the repository at the base commit (for prompting)."""

from __future__ import annotations

import ast
import json
from typing import Any

from .. import log
from ..config import Config
from ..sandbox import git

STAGE = "analyse"


def _sig(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    a = fn.args
    names = [x.arg for x in a.posonlyargs + a.args]
    if a.vararg:
        names.append("*" + a.vararg.arg)
    elif a.kwonlyargs:
        names.append("*")
    names += [x.arg for x in a.kwonlyargs]
    if a.kwarg:
        names.append("**" + a.kwarg.arg)
    return f"{fn.name}({', '.join(n for n in names if n not in ('self', 'cls'))})"


def map_module(src: str) -> dict[str, Any]:
    tree = ast.parse(src)
    classes, funcs = [], []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = [_sig(m) for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            classes.append(
                {
                    "name": node.name,
                    "bases": [ast.unparse(b) for b in node.bases],
                    "public_methods": [m for m in methods if not m.startswith("_") or m.startswith("__init__")],
                    "doc": (ast.get_docstring(node) or "").split("\n")[0][:160],
                }
            )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            funcs.append({"sig": _sig(node), "doc": (ast.get_docstring(node) or "").split("\n")[0][:160]})
    return {"classes": classes, "functions": funcs, "lines": src.count("\n")}


def build_map(cfg: Config) -> dict[str, Any]:
    repo, base = cfg.paths.repo, cfg.base_commit
    files = git(repo, "ls-tree", "-r", "--name-only", base).split()
    src_files = [f for f in files if f.startswith(cfg.repo["source_dir"]) and f.endswith(".py")]
    test_files = [f for f in files if f.startswith(cfg.repo["tests_dir"] + "/") and f.endswith(".py")]
    modules = {f: map_module(git(repo, "show", f"{base}:{f}")) for f in src_files}
    param_types = sorted(
        c["name"]
        for m in modules.values()
        for c in m["classes"]
        if any("ParamType" in b for b in c["bases"]) or c["name"].endswith("ParamType")
    )
    exports = []
    init = git(repo, "show", f"{base}:{cfg.repo['source_dir']}/__init__.py")
    for node in ast.parse(init).body:
        if isinstance(node, ast.ImportFrom):
            exports += [a.asname or a.name for a in node.names]
    tests = {}
    for f in test_files:
        tree = ast.parse(git(repo, "show", f"{base}:{f}"))
        tests[f] = sum(isinstance(n, ast.FunctionDef) and n.name.startswith("test") for n in ast.walk(tree))
    return {
        "repo": cfg.repo["name"],
        "base_commit": base,
        "modules": modules,
        "public_exports": sorted(set(exports)),
        "param_types": param_types,
        "test_files": tests,
    }


def compact(repo_map: dict[str, Any], max_methods: int = 14) -> str:
    """Prompt-sized text rendering of the repo map."""
    lines = [
        f"Repository {repo_map['repo']} @ {repo_map['base_commit'][:12]}",
        "Public exports: " + ", ".join(repo_map["public_exports"]),
        "Parameter types: " + ", ".join(repo_map["param_types"]),
        "",
    ]
    for path, mod in repo_map["modules"].items():
        if mod["lines"] < 40:
            continue
        lines.append(f"## {path} ({mod['lines']} lines)")
        for c in mod["classes"]:
            meths = c["public_methods"][:max_methods]
            lines.append(f"- class {c['name']}({', '.join(c['bases'])}): {'; '.join(meths)}")
        for f in mod["functions"][:20]:
            lines.append(f"- def {f['sig']}")
    lines.append("")
    lines.append("Existing test files: " + ", ".join(f"{k} ({v})" for k, v in repo_map["test_files"].items()))
    return "\n".join(lines)


def main(cfg: Config) -> dict[str, Any]:
    repo_map = build_map(cfg)
    out = cfg.paths.build / "repo_map.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(repo_map, indent=1), encoding="utf-8", newline="\n")
    log.event(STAGE, "repo map written", modules=len(repo_map["modules"]), exports=len(repo_map["public_exports"]))
    return repo_map
