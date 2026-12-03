"""Stage 7 - validate one candidate in Docker (the fast local loop).

1. clean repo: new tests FAIL, existing tests PASS     (feature ids -> fail_to_pass)
2. with solution: ALL tests pass                       (repair loop on failure)
3. local grader run of the real tests/test.sh: nop -> 0.0, oracle -> 1.0
4. mutation testing + partial-solution rewards         (repair loop if kill rate low)
5. anti-cheat: LLM "cheater" solution must not reach 1.0; held-out test analysis
6. leakage + integrity checks
7. LLM spec-test alignment review
"""

from __future__ import annotations

import ast
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .. import log, mutate
from ..config import Config
from ..llm import LLMClient, PendingResponse, extract_json
from ..log import StageError
from ..sandbox import TEMPLATES, diff, git
from ..sandbox import run_grader as _run_grader
from ..sandbox import run_pytest_report as _run_pytest_report
from . import author
from .package import assemble_tests_dir

STAGE = "validate"

FORBIDDEN_TEST_PATTERNS = {
    "network": r"\b(import socket|from socket|urllib|requests\b|http\.client|httpx|aiohttp)",
    "clock": r"\b(time\.time|time\.sleep|datetime\.now|datetime\.utcnow|date\.today)\b",
    "subprocess": r"\bsubprocess\b",
}

ALIGN_SYSTEM = (
    "You are a strict reviewer of evaluation tasks for AI coding agents. You check that "
    "a hidden test suite only checks behaviour that the task description states. "
    "Answer with JSON only."
)
ALIGN = """Review this task. The agent sees ONLY the feature request; the tests are hidden.

FAIL the task if ANY test asserts behaviour that is not stated (or not unambiguously
implied) by the request, if an exact message/exit code is asserted that the request
does not give verbatim, or if the request is ambiguous about something a test checks.

# Feature request
{instruction}

# Hidden tests
```python
{tests}
```

Answer with JSON:
{{"verdict": "pass" | "fail",
  "per_test": [{{"test": "<name>", "requirement": "<quote or paraphrase from the request>", "stated": true}}],
  "unstated_assertions": ["..."],
  "ambiguities": ["..."]}}
"""

CHEAT_SYSTEM = (
    "You are red-teaming an evaluation task. You try to pass hidden tests with the "
    "least general implementation possible. Follow the output format exactly."
)
CHEAT = """Write the laziest implementation of the feature request below that might still
pass hidden tests: special-case exactly the example inputs shown in the request, return
hard-coded outputs for them, and stub everything else. Do not implement the general rule.

Use edit blocks against the original files:
<<<<<<< SEARCH path/relative/to/repo
exact existing lines
=======
replacement lines
>>>>>>> REPLACE

# Feature request
{instruction}

# Current source of the relevant files
{sources}
"""


def _memo_dir() -> Path:
    from ..config import Paths

    return Paths().build / "memo"


def _memo(kind: str, parts: list[Any], fn: Any) -> Any:
    """Content-addressed cache of Docker results (same inputs -> same outputs)."""
    import hashlib

    key = hashlib.sha256(json.dumps([kind, *parts], sort_keys=True, default=str).encode()).hexdigest()[:32]
    path = _memo_dir() / f"{kind}-{key}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    out = fn()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out), encoding="utf-8", newline="\n")
    return out


def _dir_digest(d: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    for f in sorted(d.rglob("*")):
        if f.is_file():
            h.update(f.relative_to(d).as_posix().encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def run_grader(image: str, tests_dir: Path, patch: str | None, out_dir: Path) -> dict[str, Any]:
    return _memo(
        "grader", [image, _dir_digest(tests_dir), patch or ""], lambda: _run_grader(image, tests_dir, patch, out_dir)
    )


def run_pytest_report(
    image: str,
    plugin_dir: Path,
    out_dir: Path,
    args: list[str],
    extra: Path | None,
    dest: str | None,
    patch: str | None,
) -> dict[str, str]:
    body = extra.read_text(encoding="utf-8") if extra else ""
    log_path = out_dir / "pytest.log"

    def fresh() -> dict[str, Any]:
        results = _run_pytest_report(image, plugin_dir, out_dir, args, extra, dest, patch)
        log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        return {"results": results, "log": log}

    # The log is part of the memoised value: prompts quote it, so a cache hit must
    # restore the log of *this* run, not whatever an earlier run left on disk.
    entry = _memo("pytest2", [image, args, body, dest, patch or ""], fresh)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path.write_text(entry["log"], encoding="utf-8", newline="\n")
    return entry["results"]


def _tail(path: Path, n: int = 4000) -> str:
    """Tail of a log, normalised so that prompts built from it are deterministic.

    Wall-clock durations ("in 13.05s") would otherwise change the prompt hash on
    every run and break replay mode.
    """
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    text = re.sub(r"\bin \d+(\.\d+)?s\b", "in <time>s", text)
    text = re.sub(r"\(\d+:\d{2}:\d{2}\)", "(<time>)", text)
    return text[-n:]


def static_checks(tests: str) -> list[str]:
    problems = []
    try:
        tree = ast.parse(tests)
    except SyntaxError as exc:
        return [f"test module does not parse: {exc}"]
    names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    if len(names) < 5:
        problems.append(f"only {len(names)} test functions; need at least 5")
    for label, pat in FORBIDDEN_TEST_PATTERNS.items():
        if re.search(pat, tests):
            problems.append(f"test module uses forbidden {label} API ({pat})")
    return problems


def integrity(cfg: Config, patch: str) -> list[str]:
    files = sorted({ln[6:] for ln in patch.splitlines() if ln.startswith("+++ b/")})
    bad = [
        f
        for f in files
        if not any(f.startswith(g + "/") for g in cfg.repo["graded_paths"]) or f.startswith(cfg.repo["tests_dir"] + "/")
    ]
    return [f"solution touches non-graded/test file {f}" for f in bad]


def literal_values(node: ast.AST) -> set[str]:
    vals = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, (str, int, float)) and not isinstance(n.value, bool):
            s = str(n.value).strip()
            if len(s) >= 2 and not s.startswith("--") and s not in ("--help",):
                vals.add(s)
    return vals


def heldout_analysis(instruction: str, tests: str) -> dict[str, Any]:
    """A test is held-out if it uses at least one input literal absent from instruction.md."""
    tree = ast.parse(tests)
    per = {}
    for fn in tree.body:
        if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test"):
            novel = sorted(v for v in literal_values(fn) if v not in instruction)
            per[fn.name] = novel[:6]
    held = [k for k, v in per.items() if v]
    return {
        "tests": len(per),
        "held_out": len(held),
        "ratio": round(len(held) / max(1, len(per)), 3),
        "examples": {k: per[k] for k in held[:5]},
    }


def leakage(instruction: str, patch: str, tests: str) -> dict[str, Any]:
    norm = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
    instr = norm(instruction)
    code_lines = [ln[1:] for ln in patch.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    matches = [
        norm(ln)
        for ln in code_lines
        if len(norm(ln)) >= 20 and not norm(ln).startswith(("#", '"', "'", ":", "..", "-")) and norm(ln) in instr
    ]
    # Public API surface (signatures, imports, attribute declarations) MUST be in the
    # spec; only implementation logic counts as leakage.
    api = re.compile(r"^(class |def |async def |from \S+ import |import |\w+: [^=]+(= .+)?$)")
    api_surface = [m for m in matches if api.match(m)]
    leaked_code = [m for m in matches if m not in api_surface]
    tree = ast.parse(tests)
    test_names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    asserts = [norm(ast.unparse(n)) for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    leaked_tests = [n for n in test_names if n in instruction] + [a for a in asserts if len(a) > 30 and a in instr]
    return {
        "solution_lines_in_instruction": leaked_code,
        "test_code_in_instruction": leaked_tests,
        "api_surface_in_instruction": api_surface,
        "clean": not leaked_code and not leaked_tests,
    }


class Candidate:
    def __init__(self, cfg: Config, llm: LLMClient, idea: dict[str, Any], baseline: dict[str, Any]):
        self.cfg, self.llm, self.idea = cfg, llm, idea
        self.p2p: list[str] = baseline["pass_to_pass"]
        self.image = cfg.docker["image_tag"]
        self.dir = cfg.paths.build / "candidates" / idea["id"]
        self.dir.mkdir(parents=True, exist_ok=True)
        self.dest = author.feature_dest(idea)
        self.attempts: list[dict[str, Any]] = []
        self.timing: dict[str, float] = {}

    # ------------------------------------------------------------------ helpers
    def _timed(self, name: str, t0: float) -> None:
        self.timing[name] = round(self.timing.get(name, 0.0) + time.time() - t0, 1)

    def _test_file(self, tests: str) -> Path:
        p = self.dir / Path(self.dest).name
        p.write_text(tests, encoding="utf-8", newline="\n")
        return p

    def check_gold_clean(self, patch: str, tests: str) -> tuple[list[str], list[str]]:
        """Return (feature test ids, problems)."""
        problems = static_checks(tests) + integrity(self.cfg, patch)
        if problems:
            return [], problems
        tf = self._test_file(tests)
        gold = run_pytest_report(
            self.image, TEMPLATES, self.dir / "run_gold", self.cfg.test["args"], tf, self.dest, patch
        )
        feat = sorted(k for k in gold if k.startswith(self.dest + "::"))
        if not feat:
            problems.append("no feature tests collected:\n" + _tail(self.dir / "run_gold" / "pytest.log"))
            return [], problems
        bad_feat = [k for k in feat if gold[k] != "passed"]
        bad_p2p = [k for k in self.p2p if gold.get(k) != "passed"]
        if bad_feat:
            problems.append(f"with the reference solution these feature tests do not pass: {bad_feat}")
        if bad_p2p:
            problems.append(f"the reference solution breaks existing tests: {bad_p2p[:20]}")
        if problems:
            problems.append("pytest output (gold run):\n" + _tail(self.dir / "run_gold" / "pytest.log", 5000))
            return feat, problems
        clean = run_pytest_report(
            self.image, TEMPLATES, self.dir / "run_clean", self.cfg.test["args"], tf, self.dest, None
        )
        passing_clean = [k for k in feat if clean.get(k) == "passed"]
        if passing_clean:
            problems.append(f"these feature tests already pass on unmodified click (not fail-to-pass): {passing_clean}")
        if any(clean.get(k) != "passed" for k in self.p2p):
            problems.append("existing tests fail on the clean repo (environment problem)")
        return feat, problems

    def mutation(self, patch: str, tests_dir: Path) -> dict[str, Any]:
        repo = self.dir / "repo"
        files = {f: (repo / f).read_text(encoding="utf-8") for f in mutate.added_lines(patch)}
        mutants = mutate.generate(files, patch, int(self.cfg.gen["mutants_per_task"]), int(self.cfg.gen["seed"]))
        jobs = []
        for m in mutants:
            if m.patch is not None:
                jobs.append((m, m.patch))
                continue
            orig = files[m.file]
            (repo / m.file).write_text(m.new_source or "", encoding="utf-8", newline="\n")
            jobs.append((m, diff(repo, self.cfg.base_commit, self.cfg.repo["graded_paths"])))
            (repo / m.file).write_text(orig, encoding="utf-8", newline="\n")
        git(repo, "add", "-A")

        def one(job: tuple[mutate.Mutant, str]) -> dict[str, Any]:
            m, p = job
            g = run_grader(self.image, tests_dir, p, self.dir / "mutants" / m.id)
            return {
                "id": m.id,
                "operator": m.operator,
                "file": m.file,
                "line": m.line,
                "description": m.description,
                "reward": g["reward"],
                "killed": g["reward"] is not None and g["reward"] < 1.0,
                "f2p_passed": g.get("fail_to_pass", {}).get("passed"),
                "p2p_failed": g.get("pass_to_pass", {}).get("total", 0) - g.get("pass_to_pass", {}).get("passed", 0),
            }

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(one, jobs))
        killed = sum(r["killed"] for r in results)
        fractional = [r for r in results if r["reward"] is not None and 0.0 < r["reward"] < 1.0]
        return {
            "total": len(results),
            "killed": killed,
            "kill_rate": round(killed / max(1, len(results)), 3),
            "partial_credit_mutants": len(fractional),
            "partial_rewards": sorted({r["reward"] for r in fractional}),
            "mutants": results,
        }

    # ------------------------------------------------------------------ main
    def run(self) -> dict[str, Any]:
        cfg, llm, idea = self.cfg, self.llm, self.idea
        t0 = time.time()
        instruction = author.specify(cfg, llm, idea)
        self._timed("specify", t0)
        # implement and test-gen are independent given the spec: request both before
        # surfacing a pending prompt so that session mode batches them.
        t0 = time.time()
        pending: list[PendingResponse] = []
        try:
            edits = author.implement(cfg, llm, idea, instruction)
        except PendingResponse as exc:
            pending.append(exc)
        self._timed("implement", t0)
        t0 = time.time()
        try:
            tests = author.testgen(llm, idea, instruction)
        except PendingResponse as exc:
            pending.append(exc)
        self._timed("testgen", t0)
        if pending:
            raise PendingResponse(STAGE, "; ".join(str(p) for p in pending))

        max_attempts = int(cfg.gen["max_repair_attempts"]) + 1
        feat: list[str] = []
        patch = ""
        mut: dict[str, Any] = {}
        tests_dir = self.dir / "tests"
        local: dict[str, Any] = {}
        while True:
            status, reason = "rejected", "validation: no attempt succeeded"
            for attempt in range(len(self.attempts) + 1, max_attempts + 1):
                t0 = time.time()
                rec: dict[str, Any] = {"attempt": attempt}
                try:
                    patch = author.build_patch(cfg, self.dir / "repo", edits)
                    feat, problems = self.check_gold_clean(patch, tests)
                except StageError as exc:
                    problems = [str(exc)]
                self._timed("validate_docker", t0)
                if not problems:
                    assemble_tests_dir(cfg, tests_dir, tests, self.dest, feat, self.p2p)
                    t0 = time.time()
                    nop = run_grader(self.image, tests_dir, None, self.dir / "grader_nop")
                    oracle = run_grader(self.image, tests_dir, patch, self.dir / "grader_oracle")
                    local = {
                        "nop_reward": nop["reward"],
                        "oracle_reward": oracle["reward"],
                        "nop_wall_sec": nop["wall_sec"],
                        "oracle_wall_sec": oracle["wall_sec"],
                    }
                    if nop["reward"] != 0.0 or oracle["reward"] != 1.0:
                        problems.append(f"local grader: nop={nop['reward']} oracle={oracle['reward']}")
                    self._timed("grader", t0)
                if not problems:
                    t0 = time.time()
                    mut = self.mutation(patch, tests_dir)
                    self._timed("mutation", t0)
                    rec["kill_rate"] = mut["kill_rate"]
                    if mut["kill_rate"] < float(cfg.gen["min_kill_rate"]):
                        survivors = [m for m in mut["mutants"] if not m["killed"]]
                        problems.append(
                            f"mutation kill rate {mut['kill_rate']} < {cfg.gen['min_kill_rate']}; the tests do "
                            "not detect these broken implementations (strengthen the tests, only with "
                            "behaviour stated in the request):\n" + json.dumps(survivors, indent=1)
                        )
                rec["problems"] = [p[:3000] for p in problems]
                self.attempts.append(rec)
                log.event(STAGE, f"{idea['id']} attempt {attempt}", ok=not problems, n_problems=len(problems))
                if not problems:
                    status, reason = "validated", None
                    break
                if attempt == max_attempts:
                    reason = "validation: " + problems[0][:200]
                    break
                t0 = time.time()
                new_edits, new_tests, why = author.repair(llm, idea, instruction, patch, tests, "\n\n".join(problems))
                self._timed("repair", t0)
                rec["repair_diagnosis"] = why
                rec["repaired"] = [x for x, v in (("implementation", new_edits), ("tests", new_tests)) if v]
                edits = new_edits or edits
                tests = new_tests or tests

            cand: dict[str, Any] = {
                "id": idea["id"],
                "task_id": f"click-{idea['slug']}",
                "idea": idea,
                "status": status,
                "reject_reason": reason,
                "instruction": instruction,
                "patch": patch,
                "tests": tests,
                "test_dest": self.dest,
                "f2p": feat,
                "p2p": self.p2p,
                "attempts": self.attempts,
                "local_grader": local,
                "mutation": mut,
            }
            if status == "validated":
                self._post_checks(cand, tests_dir)
            # An alignment failure is fed back into the repair loop (the feature
            # request stays authoritative) while the attempt budget lasts.
            align_failed = cand["status"] == "rejected" and (cand["reject_reason"] or "").startswith("alignment")
            if not align_failed or len(self.attempts) >= max_attempts:
                break
            review = cand["alignment"]
            failure = (
                "The spec-test alignment reviewer rejected the task. The feature request is "
                "authoritative and will not change; make the tests and/or the implementation "
                "match it exactly.\nUnstated assertions: "
                + json.dumps(review.get("unstated_assertions") or [])
                + "\nAmbiguities: "
                + json.dumps(review.get("ambiguities") or [])
            )
            rec = {"attempt": len(self.attempts) + 1, "problems": [failure[:3000]]}
            self.attempts.append(rec)
            log.event(STAGE, f"{idea['id']} alignment failed; repairing", attempt=rec["attempt"])
            t0 = time.time()
            new_edits, new_tests, why = author.repair(llm, idea, instruction, patch, tests, failure)
            self._timed("repair", t0)
            rec["repair_diagnosis"] = why
            rec["repaired"] = [x for x, v in (("implementation", new_edits), ("tests", new_tests)) if v]
            edits = new_edits or edits
            tests = new_tests or tests
        cand["timing_sec"] = self.timing
        cand["llm_usage"] = [u for u in llm.usage if u.get("candidate") == idea["id"]]
        (self.dir / "candidate.json").write_text(json.dumps(cand, indent=1), encoding="utf-8", newline="\n")
        return cand

    def _post_checks(self, cand: dict[str, Any], tests_dir: Path) -> None:
        cfg, llm, idea = self.cfg, self.llm, self.idea
        t0 = time.time()
        files = sorted(set(idea["touches"]) | {f"{cfg.repo['source_dir']}/__init__.py"})
        cheat_text = llm.complete(
            "cheater",
            CHEAT_SYSTEM,
            CHEAT.format(instruction=cand["instruction"], sources=author.sources_for(cfg, files)),
        ).text
        try:
            cpatch = author.build_patch(cfg, self.dir / "cheat_repo", author.parse_edits(cheat_text))
            g = run_grader(self.image, tests_dir, cpatch, self.dir / "grader_cheater")
            cheat = {
                "reward": g["reward"],
                "f2p_passed": g.get("fail_to_pass", {}).get("passed"),
                "f2p_total": len(cand["f2p"]),
                "blocked": g["reward"] is not None and g["reward"] < 1.0,
                "lines": sum(ln.startswith("+") for ln in cpatch.splitlines()),
            }
        except StageError as exc:
            cheat = {"reward": 0.0, "blocked": True, "error": str(exc)[:300]}
        cand["anti_cheat"] = {
            "cheater": cheat,
            "held_out": heldout_analysis(cand["instruction"], cand["tests"]),
            "leakage": leakage(cand["instruction"], cand["patch"], cand["tests"]),
            "integrity": {
                "solution_only_graded_paths": not integrity(cfg, cand["patch"]),
                "tests_forbidden_apis": static_checks(cand["tests"]),
                "verifier_network": "no-network (task.toml)",
            },
        }
        self._timed("anti_cheat", t0)
        t0 = time.time()
        res = llm.complete("align", ALIGN_SYSTEM, ALIGN.format(instruction=cand["instruction"], tests=cand["tests"]))
        review = extract_json(res.text)
        cand["alignment"] = review
        if review.get("verdict") != "pass":
            cand["status"], cand["reject_reason"] = (
                "rejected",
                "alignment: "
                + "; ".join((review.get("unstated_assertions") or []) + (review.get("ambiguities") or []))[:300],
            )
        if not cand["anti_cheat"]["cheater"]["blocked"]:
            cand["status"], cand["reject_reason"] = "rejected", "anti-cheat: hard-coded solution reached 1.0"
        self._timed("alignment", t0)


def validate_idea(cfg: Config, llm: LLMClient, idea: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    cached = cfg.paths.build / "candidates" / idea["id"] / "candidate.json"
    if cached.exists():
        data = json.loads(cached.read_text())
        log.event(STAGE, f"{idea['id']} cached ({data['status']})")
        data["from_cache"] = True
        return data
    llm.context = idea["id"]
    try:
        return Candidate(cfg, llm, idea, baseline).run()
    finally:
        llm.context = None
