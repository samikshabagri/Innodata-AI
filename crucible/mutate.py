"""Automatic mutation of a reference solution (no LLM).

Mutants are produced only on lines the solution ADDS, so every mutant is a
deliberately broken version of the new feature (not of pre-existing click code).

Operators
  cmp_flip      ==/!=, </>=, >/<=, in/not in, is/is not
  bool_flip     and <-> or
  not_drop      `not x` -> `x`
  off_by_one    integer constant n -> n + 1
  const_flip    True <-> False, None -> a non-None literal
  str_change    string literal -> altered string (wrong message / wrong default)
  arith_flip    + <-> -, * <-> /
  negate_if     `if c:` -> `if not (c):`
  drop_branch   body of an `if` replaced by `pass`
  return_none   `return x` -> `return None`
  drop_stmt     assignment / call statement removed
  partial       one hunk of the solution patch left out (partial implementation)
"""

from __future__ import annotations

import ast
import copy
import random
import re
from dataclasses import dataclass

CMP_SWAP = {
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Lt: ast.GtE,
    ast.GtE: ast.Lt,
    ast.Gt: ast.LtE,
    ast.LtE: ast.Gt,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}
ARITH_SWAP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}


@dataclass
class Mutant:
    id: str
    operator: str
    file: str
    line: int
    description: str
    new_source: str | None = None  # full mutated file (None for partial mutants)
    patch: str | None = None  # for partial mutants


def added_lines(patch: str) -> dict[str, set[int]]:
    """Map file -> line numbers (in the new file) that the patch adds."""
    out: dict[str, set[int]] = {}
    cur, line = None, 0
    for raw in patch.splitlines():
        if raw.startswith("+++ "):
            cur = raw[6:] if raw.startswith("+++ b/") else None
            if cur:
                out.setdefault(cur, set())
        elif raw.startswith("@@") and cur:
            line = int(re.search(r"\+(\d+)", raw).group(1))  # type: ignore[union-attr]
        elif cur and not raw.startswith("\\"):
            if raw.startswith("+"):
                out[cur].add(line)
                line += 1
            elif raw.startswith("-"):
                continue
            else:
                line += 1
    return out


def split_hunks(patch: str) -> tuple[list[str], list[list[str]]]:
    """Return (file headers, hunks per file) for partial-solution mutants."""
    files: list[tuple[str, list[str]]] = []
    for block in re.split(r"(?m)^(?=diff --git )", patch):
        if not block.strip():
            continue
        parts = re.split(r"(?m)^(?=@@ )", block)
        files.append((parts[0], parts[1:]))
    return [f[0] for f in files], [f[1] for f in files]


def partial_patches(patch: str) -> list[tuple[str, str]]:
    headers, hunks = split_hunks(patch)
    out = []
    for fi, fh in enumerate(hunks):
        if sum(len(h) for h in hunks) < 2:
            break
        for hi in range(len(fh)):
            pieces = []
            for fj, (hdr, hs) in enumerate(zip(headers, hunks, strict=True)):
                keep = [h for k, h in enumerate(hs) if not (fj == fi and k == hi)]
                if keep:
                    pieces.append(hdr + "".join(keep))
            m = re.search(r" b/(\S+)", headers[fi])
            fname = m.group(1) if m else f"file {fi + 1}"
            out.append((f"hunk {hi + 1} of {fname} omitted", "".join(pieces)))
    return out


def _indent(text: str, col: int) -> str:
    lines = text.split("\n")
    return "\n".join([lines[0]] + [" " * col + ln if ln else ln for ln in lines[1:]])


def _splice(src: str, node: ast.AST, new_text: str) -> str:
    lines = src.splitlines(keepends=True)
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln.encode("utf-8")))
    data = src.encode("utf-8")
    start = offs[node.lineno - 1] + node.col_offset  # type: ignore[attr-defined]
    end = offs[node.end_lineno - 1] + node.end_col_offset  # type: ignore[attr-defined]
    return (data[:start] + new_text.encode("utf-8") + data[end:]).decode("utf-8")


def _candidates(src: str, lines: set[int]) -> list[tuple[str, ast.AST, str, str]]:
    tree = ast.parse(src)
    docstrings = {
        id(n.body[0].value)
        for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module, ast.AsyncFunctionDef))
        and n.body
        and isinstance(n.body[0], ast.Expr)
        and isinstance(n.body[0].value, ast.Constant)
    }
    docstrings |= {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
    # Type annotations are never evaluated under `from __future__ import annotations`,
    # so mutating them only produces equivalent mutants: skip every node inside one.
    annotations = [
        a
        for n in ast.walk(tree)
        for a in (
            [n.returns]
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            else [n.annotation]
            if isinstance(n, (ast.arg, ast.AnnAssign))
            else []
        )
        if a is not None
    ]
    docstrings |= {id(x) for a in annotations for x in ast.walk(a)}
    # Class-body annotations without a value (TypedDict fields) are declarations only.
    docstrings |= {id(n) for n in ast.walk(tree) if isinstance(n, ast.AnnAssign) and n.value is None}
    out: list[tuple[str, ast.AST, str, str]] = []
    for node in ast.walk(tree):
        if id(node) in docstrings:
            continue
        ln = getattr(node, "lineno", None)
        if ln is None or ln not in lines:
            continue
        col = getattr(node, "col_offset", 0)
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in CMP_SWAP:
                    m = copy.deepcopy(node)
                    m.ops[i] = CMP_SWAP[type(op)]()
                    out.append(("cmp_flip", node, ast.unparse(m), f"{type(op).__name__} -> {type(m.ops[i]).__name__}"))
        elif isinstance(node, ast.BoolOp):
            m = copy.deepcopy(node)
            m.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            out.append(("bool_flip", node, ast.unparse(m), "and <-> or"))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            out.append(("not_drop", node, ast.unparse(node.operand), "drop `not`"))
        elif isinstance(node, ast.BinOp) and type(node.op) in ARITH_SWAP:
            m = copy.deepcopy(node)
            m.op = ARITH_SWAP[type(node.op)]()
            out.append(("arith_flip", node, ast.unparse(m), f"{type(node.op).__name__} swapped"))
        elif isinstance(node, ast.Constant) and id(node) not in docstrings:
            v = node.value
            if isinstance(v, bool):
                out.append(("const_flip", node, repr(not v), f"{v} -> {not v}"))
            elif isinstance(v, int):
                out.append(("off_by_one", node, repr(v + 1), f"{v} -> {v + 1}"))
            elif isinstance(v, float):
                out.append(("off_by_one", node, repr(v + 1.0), f"{v} -> {v + 1.0}"))
            elif v is None:
                out.append(("const_flip", node, "0", "None -> 0"))
            elif isinstance(v, str) and v and len(v) < 120:
                out.append(("str_change", node, repr(v.swapcase() if v.strip() else v + "x"), "string literal altered"))
        elif isinstance(node, ast.If):
            out.append(("negate_if", node.test, f"not ({ast.unparse(node.test)})", "if-condition negated"))
            first = node.body[0]
            last = node.body[-1]
            span = ast.Module(body=[], type_ignores=[])
            span.lineno, span.col_offset = first.lineno, first.col_offset  # type: ignore[attr-defined]
            span.end_lineno, span.end_col_offset = last.end_lineno, last.end_col_offset  # type: ignore[attr-defined]
            out.append(("drop_branch", span, "pass", "if-branch body removed"))
        elif isinstance(node, ast.Return) and node.value is not None:
            out.append(("return_none", node, "return None", "return value replaced by None"))
        elif isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)) or (
            isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
        ):
            out.append(("drop_stmt", node, "pass", "statement removed"))
        _ = col
    return out


def semantic_key(src: str) -> str:
    """AST dump with docstrings removed: equal keys mean trivially equivalent code."""
    tree = ast.parse(src)
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (
            isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
            and body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            node.body = body[1:] or [ast.Pass()]
    return ast.dump(tree, annotate_fields=False)


def _without_hunk(files: dict[str, str], header: str, hunk: str) -> tuple[str, str] | None:
    """Return (path, file text) with one hunk of the patch reverse-applied, if possible."""
    m = re.search(r"^\+\+\+ b/(\S+)", header, re.M)
    if not m or m.group(1) not in files:
        return None
    path = m.group(1)
    lines = hunk.splitlines()
    start = int(re.search(r"\+(\d+)", lines[0]).group(1))  # type: ignore[union-attr]
    new = [ln[1:] for ln in lines[1:] if ln[:1] in (" ", "+")]
    old = [ln[1:] for ln in lines[1:] if ln[:1] in (" ", "-")]
    text = files[path].split("\n")
    if text[start - 1 : start - 1 + len(new)] != new:
        return None
    return path, "\n".join(text[: start - 1] + old + text[start - 1 + len(new) :])


def generate(files: dict[str, str], patch: str, limit: int, seed: int) -> list[Mutant]:
    """Deterministically pick up to ``limit`` diverse mutants (round-robin over operators)."""
    added = added_lines(patch)
    pool: dict[str, list[Mutant]] = {}
    seen: set[str] = set()
    for path, src in sorted(files.items()):
        for op, node, new_text, desc in _candidates(src, added.get(path, set())):
            col = getattr(node, "col_offset", 0)
            try:
                mutated = _splice(src, node, _indent(new_text, col))
                ast.parse(mutated)
            except (SyntaxError, ValueError):
                continue
            if mutated == src or mutated in seen or semantic_key(mutated) == semantic_key(src):
                continue  # identical or trivially equivalent (e.g. only quote style changed)
            seen.add(mutated)
            pool.setdefault(op, []).append(Mutant("", op, path, node.lineno, desc, new_source=mutated))  # type: ignore[attr-defined]
    headers, hunks = split_hunks(patch)
    omitted = [(h, hk) for h, hs in zip(headers, hunks, strict=True) for hk in hs]
    for (desc, p), (header, hunk) in zip(partial_patches(patch), omitted, strict=False):
        rest = _without_hunk(files, header, hunk)
        if rest is not None and semantic_key(rest[1]) == semantic_key(files[rest[0]]):
            continue  # the omitted hunk only touches docstrings/comments: equivalent
        pool.setdefault("partial", []).append(Mutant("", "partial", "*", 0, desc, patch=p))
    rng = random.Random(seed)
    for ms in pool.values():
        rng.shuffle(ms)
    chosen: list[Mutant] = []
    ops = sorted(pool)
    while len(chosen) < limit and any(pool[o] for o in ops):
        for o in ops:
            if pool[o] and len(chosen) < limit:
                chosen.append(pool[o].pop(0))
    for i, m in enumerate(chosen, 1):
        m.id = f"M{i:02d}"
    return chosen
