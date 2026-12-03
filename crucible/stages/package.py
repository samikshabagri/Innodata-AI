"""Stage 8 - package: emit a Harbor v0.25 task folder."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .. import __version__, log
from ..config import Config
from ..sandbox import TEMPLATES, template
from .prepare import dockerfile

STAGE = "package"


def write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    if executable:
        path.chmod(0o755)


def assemble_tests_dir(
    cfg: Config, dest: Path, test_source: str, test_dest: str, f2p: list[str], p2p: list[str]
) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    wd = cfg.docker["workdir"]
    graded = " ".join(cfg.repo["graded_paths"])
    write(dest / "test.sh", template("test.sh", workdir=wd, graded_paths=graded), executable=True)
    write(dest / "grade.py", template("grade.py", workdir=wd))
    shutil.copy(TEMPLATES / "crucible_report.py", dest / "crucible_report.py")
    name = Path(test_dest).name
    write(dest / name, test_source)
    meta = {
        "feature_test_file": name,
        "feature_test_dest": test_dest,
        "pytest_args": cfg.test["args"],
        "timeout_sec": 900,
    }
    write(dest / "crucible.json", json.dumps(meta, indent=1) + "\n")
    write(dest / "fail_to_pass.json", json.dumps(sorted(f2p), indent=1) + "\n")
    write(dest / "pass_to_pass.json", json.dumps(sorted(p2p), indent=1) + "\n")


def toml_list(items: list[str]) -> str:
    return "[" + ", ".join(json.dumps(i) for i in items) + "]"


def package_task(cfg: Config, cand: dict[str, Any], out_root: Path) -> Path:
    idea = cand["idea"]
    task_dir = out_root / cand["task_id"]
    if task_dir.exists():
        shutil.rmtree(task_dir)
    wd = cfg.docker["workdir"]
    write(task_dir / "instruction.md", cand["instruction"])
    write(task_dir / "environment" / "Dockerfile", dockerfile(cfg))
    write(task_dir / "solution" / "solve.sh", template("solve.sh", workdir=wd), executable=True)
    write(task_dir / "solution" / "solution.patch", cand["patch"])
    assemble_tests_dir(cfg, task_dir / "tests", cand["tests"], cand["test_dest"], cand["f2p"], cand["p2p"])
    cat = next(c for c in cfg.categories if c["id"] == idea["category"])
    files = sorted({ln[6:] for ln in cand["patch"].splitlines() if ln.startswith("+++ b/")})
    changed = sum(
        1
        for ln in cand["patch"].splitlines()
        if (ln.startswith("+") or ln.startswith("-")) and not ln.startswith(("+++", "---"))
    )
    toml = template(
        "task.toml.tmpl",
        task_id=cand["task_id"],
        description=idea["title"].replace('"', "'"),
        keywords=toml_list(["click", "python", "feature", idea["category"]]),
        repo_name=cfg.repo["name"],
        repo_url=cfg.repo["url"],
        base_tag=cfg.repo["tag"],
        base_commit=cfg.base_commit,
        license=cfg.repo["license"],
        language=cfg.repo["language"],
        category=idea["category"],
        category_title=cat["title"],
        difficulty=cand.get("difficulty", "medium"),
        version=__version__,
        model=cfg.model,
        feature_test_dest=cand["test_dest"],
        n_f2p=len(cand["f2p"]),
        n_p2p=len(cand["p2p"]),
        solution_files=toml_list(files),
        lines_changed=changed,
        workdir=wd,
        graded_paths=" ".join(cfg.repo["graded_paths"]),
    )
    write(task_dir / "task.toml", toml)
    log.event(STAGE, "task packaged", task=cand["task_id"], f2p=len(cand["f2p"]), lines=changed)
    return task_dir
