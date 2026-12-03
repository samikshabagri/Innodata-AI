"""Stage 1 - prepare: clone, verify the release commit, build the image, baseline tests."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from .. import log
from ..config import Config
from ..log import StageError
from ..sandbox import TEMPLATES, docker_build, git, image_exists, require_docker, run, run_pytest_report, template

STAGE = "prepare"


def ensure_clone(cfg: Config) -> Path:
    repo = cfg.paths.repo
    if not (repo / ".git").exists():
        log.event(STAGE, "cloning", url=cfg.repo["url"])
        repo.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "-c", "core.autocrlf=false", "clone", "-q", cfg.repo["url"], str(repo)], timeout=900)
    git(repo, "config", "core.autocrlf", "false")
    git(repo, "fetch", "-q", "--tags", "origin", check=False)
    return repo


def verify_commit(cfg: Config, repo: Path) -> str:
    tag = cfg.repo["tag"]
    resolved = git(repo, "rev-parse", f"{tag}^{{commit}}").strip()
    if resolved != cfg.base_commit:
        raise StageError(
            STAGE,
            f"tag {tag} resolves to {resolved}, config says {cfg.base_commit}",
            hint="update repo.base_commit in the config only after re-validating",
        )
    log.event(STAGE, "base commit verified", tag=tag, commit=resolved)
    return resolved


def dockerfile(cfg: Config) -> str:
    d = cfg.docker
    return template(
        "Dockerfile.tmpl",
        repo_name=cfg.repo["name"],
        base_image=d["base_image"],
        apt_packages=" ".join(d["apt_packages"]),
        workdir=d["workdir"],
        repo_url=cfg.repo["url"],
        base_commit=cfg.base_commit,
        pip_packages=" ".join(d["pip_packages"]),
        install_cmd=d["install_cmd"],
    )


def build_image(cfg: Config, force: bool = False) -> str:
    tag = cfg.docker["image_tag"]
    ctx = cfg.paths.build / "env"
    ctx.mkdir(parents=True, exist_ok=True)
    (ctx / "Dockerfile").write_text(dockerfile(cfg), encoding="utf-8", newline="\n")
    if force or not image_exists(tag):
        log.event(STAGE, "building docker image", tag=tag)
        docker_build(ctx, tag)
    return tag


def baseline(cfg: Config, image: str, force: bool = False) -> dict[str, Any]:
    out = cfg.paths.build / "baseline.json"
    if out.exists() and not force:
        data = json.loads(out.read_text())
        if data.get("base_commit") == cfg.base_commit:
            log.event(STAGE, "baseline cached", passing=len(data["pass_to_pass"]))
            return data
    runs: list[dict[str, str]] = []
    durations = []
    for i in range(int(cfg.test["baseline_runs"])):
        t0 = time.time()
        res = run_pytest_report(image, TEMPLATES, cfg.paths.build / f"baseline_run{i}", cfg.test["args"])
        durations.append(round(time.time() - t0, 1))
        runs.append(res)
        log.event(STAGE, "baseline run", run=i, tests=len(res), passed=sum(v == "passed" for v in res.values()))
    all_ids = sorted(set().union(*runs))
    stable = [t for t in all_ids if all(r.get(t) == "passed" for r in runs)]
    flaky = [t for t in all_ids if len({r.get(t) for r in runs}) > 1]
    not_passing = {t: runs[0].get(t) for t in all_ids if t not in stable and t not in flaky}
    failing = {t: s for t, s in not_passing.items() if s in ("failed", "error", "collection-error")}
    if failing:
        raise StageError(
            STAGE,
            f"{len(failing)} existing tests fail at base commit: {list(failing)[:5]}",
            hint="pick a release tag where the suite is green, or add missing system packages",
        )
    data = {
        "base_commit": cfg.base_commit,
        "tag": cfg.repo["tag"],
        "image": image,
        "runs": len(runs),
        "durations_sec": durations,
        "collected": len(all_ids),
        "pass_to_pass": stable,
        "flaky_excluded": flaky,
        "skipped_or_xfail": len(not_passing),
    }
    out.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    summary = {k: v for k, v in data.items() if k != "pass_to_pass"} | {"n_pass_to_pass": len(stable)}
    cfg.paths.validation.mkdir(parents=True, exist_ok=True)
    (cfg.paths.validation / "baseline.json").write_text(
        json.dumps(summary, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    log.event(STAGE, "baseline recorded", pass_to_pass=len(stable), flaky=len(flaky))
    return data


def main(cfg: Config, force: bool = False) -> dict[str, Any]:
    require_docker(STAGE)
    repo = ensure_clone(cfg)
    verify_commit(cfg, repo)
    image = build_image(cfg, force)
    return baseline(cfg, image, force)
