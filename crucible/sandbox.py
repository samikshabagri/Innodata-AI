"""Process, git and Docker helpers (all subprocess-based, no extra deps)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from . import log
from .log import StageError

TEMPLATES = Path(__file__).resolve().parent / "templates"


def run(
    cmd: list[str],
    cwd: Path | None = None,
    check: bool = True,
    timeout: int | None = None,
    input: str | None = None,
    retries: int = 0,
) -> subprocess.CompletedProcess[str]:
    """Run ``cmd``; a timeout becomes a StageError (never a raw traceback).

    ``docker run`` commands get a unique ``--name`` so that on timeout the container itself
    is removed - killing the docker client alone would leave it running and eating CPU.
    """
    orig, name = cmd, None
    if cmd[:2] == ["docker", "run"] and "--name" not in cmd:
        name = f"crucible-{uuid.uuid4().hex[:12]}"
        cmd = [*cmd[:2], "--name", name, *cmd[2:]]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            input=input,
        )
    except subprocess.TimeoutExpired as exc:
        if name:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=120, check=False)
        if retries > 0:
            log.event(
                "exec", f"timed out after {timeout}s; retrying ({retries} left)", level="warn", cmd=" ".join(cmd[:6])
            )
            return run(orig, cwd, check, timeout, input, retries - 1)
        raise StageError(
            "exec",
            f"command timed out after {timeout}s: {' '.join(cmd)[:400]}",
            hint="Docker is overloaded or stuck: give Docker Desktop more CPU/RAM, stop other containers, "
            "run `python -m crucible doctor`, then re-run (finished stages are reused)",
        ) from exc
    if check and proc.returncode != 0:
        raise StageError(
            "exec",
            f"command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stdout[-2000:]}\n{proc.stderr[-2000:]}",
        )
    return proc


def render(template: str, **values: Any) -> str:
    """Replace ``{name}`` placeholders for the given names only (safe for code)."""
    out = template
    for k, v in values.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def template(name: str, **values: Any) -> str:
    return render((TEMPLATES / name).read_text(encoding="utf-8"), **values)


# ---------------------------------------------------------------------- git
def git(repo: Path, *args: str, check: bool = True) -> str:
    return run(["git", "-c", "core.autocrlf=false", *args], cwd=repo, check=check).stdout


def fresh_checkout(src_repo: Path, dest: Path, commit: str) -> Path:
    """Clean working copy of ``commit`` at ``dest`` (shared object store)."""
    if dest.exists():
        shutil.rmtree(dest, onerror=_force_remove)
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "-c", "core.autocrlf=false", "clone", "-q", "--shared", "--no-checkout", str(src_repo), str(dest)])
    git(dest, "config", "core.autocrlf", "false")
    git(dest, "checkout", "-q", commit)
    return dest


def diff(repo: Path, base: str, paths: list[str]) -> str:
    git(repo, "add", "-A")
    return git(repo, "diff", "--cached", "--binary", base, "--", *paths)


def _force_remove(func: Any, path: str, _exc: Any) -> None:
    Path(path).chmod(0o700)
    func(path)


# ------------------------------------------------------------------- docker
def docker_available() -> bool:
    try:
        return run(["docker", "info", "--format", "{{.ServerVersion}}"], check=False, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def require_docker(stage: str) -> None:
    if not docker_available():
        raise StageError(stage, "Docker daemon is not reachable", hint="start Docker Desktop / dockerd and retry")


def docker_build(context: Path, tag: str, timeout: int = 1800) -> None:
    run(["docker", "build", "-q", "-t", tag, str(context)], timeout=timeout)


def image_exists(tag: str) -> bool:
    return run(["docker", "image", "inspect", tag], check=False).returncode == 0


def hand_back(*container_paths: str) -> str:
    """Shell suffix that gives files a container wrote into bind mounts back to the host user.

    Test containers run as root. On a Linux host the files they create in mounted folders are
    then owned by root, and the pipeline (a normal user) cannot overwrite or delete them on the
    next run (PermissionError). Docker Desktop (Windows/macOS) maps ownership, so it is a no-op
    there; on Windows hosts os.getuid does not exist and nothing is added.
    """
    if not hasattr(os, "getuid"):
        return ""
    return f"; chown -R {os.getuid()}:{os.getgid()} {' '.join(container_paths)} 2>/dev/null || true"


def run_grader(image: str, tests_dir: Path, patch: str | None, out_dir: Path, timeout: int = 900) -> dict[str, Any]:
    """Run tests/test.sh exactly as Harbor's verifier would (offline container).

    ``patch`` is the agent-side diff (None/empty = unmodified repo).
    Returns grading.json plus wall time.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="crucible-patch-") as tmp:
        pdir = Path(tmp)
        (pdir / "agent.patch").write_text(patch or "", encoding="utf-8", newline="\n")
        t0 = time.time()
        proc = run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "-v",
                f"{tests_dir.resolve()}:/tests:ro",
                "-v",
                f"{pdir.resolve()}:/tmp/agent_patch:ro",
                "-v",
                f"{out_dir.resolve()}:/logs/verifier",
                image,
                "bash",
                "-c",
                "bash /tests/test.sh; rc=$?" + hand_back("/logs/verifier") + "; exit $rc",
            ],
            check=False,
            timeout=timeout,
            retries=1,
        )
        wall = round(time.time() - t0, 2)
    (out_dir / "container.log").write_text(proc.stdout + proc.stderr, encoding="utf-8", newline="\n")
    reward_txt = out_dir / "reward.txt"
    grading_path = out_dir / "grading.json"
    grading: dict[str, Any] = json.loads(grading_path.read_text()) if grading_path.exists() else {}
    grading["reward"] = float(reward_txt.read_text().strip()) if reward_txt.exists() else None
    grading["wall_sec"] = wall
    return grading


def run_pytest_report(
    image: str,
    plugin_dir: Path,
    out_dir: Path,
    pytest_args: list[str],
    extra_file: Path | None = None,
    dest: str | None = None,
    patch: str | None = None,
) -> dict[str, str]:
    """Run pytest in the base image with the crucible_report plugin; return node outcomes."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="crucible-run-") as tmp:
        t = Path(tmp)
        shutil.copy(plugin_dir / "crucible_report.py", t / "crucible_report.py")
        (t / "agent.patch").write_text(patch or "", encoding="utf-8", newline="\n")
        script = "set -e; cd /app; if [ -s /x/agent.patch ]; then git apply /x/agent.patch; fi; "
        if extra_file is not None and dest:
            shutil.copy(extra_file, t / extra_file.name)
            script += f"cp /x/{extra_file.name} {dest}; "
        script += (
            "PYTHONPATH=/x CRUCIBLE_REPORT=/out/test_results.json PYTHONDONTWRITEBYTECODE=1 python -m pytest -p crucible_report "
            + " ".join(pytest_args)
            + " > /out/pytest.log 2>&1 || true"
            + hand_back("/out")
        )
        run(
            [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "-v",
                f"{t.resolve()}:/x:ro",
                "-v",
                f"{out_dir.resolve()}:/out",
                image,
                "bash",
                "-c",
                script,
            ],
            timeout=900,
            retries=1,
        )
    path = out_dir / "test_results.json"
    if not path.exists():
        raise StageError("pytest", f"no test report produced; see {out_dir / 'pytest.log'}")
    return json.loads(path.read_text())
