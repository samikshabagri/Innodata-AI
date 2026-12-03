"""Preflight check: ``python -m crucible doctor``.

Verifies everything a fresh machine needs before ``make all`` / ``run.sh`` / ``run.ps1``
and prints a concrete fix for each problem. Exit code 0 = ready, 1 = a hard requirement
is missing. It changes nothing on the machine.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_FREE_GB = 8


def _run(cmd: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)


def _harbor_cli() -> str | None:
    exe_dir = Path(sys.executable).parent
    for name in ("harbor", "harbor.exe"):
        if (exe_dir / name).exists():
            return str(exe_dir / name)
    return shutil.which("harbor")


def checks() -> list[tuple[str, bool, bool, str, str]]:
    """Return (name, ok, hard, detail, fix) rows."""
    rows: list[tuple[str, bool, bool, str, str]] = []

    def add(name: str, ok: bool, detail: str, fix: str = "", hard: bool = True) -> None:
        rows.append((name, ok, hard, detail, fix))

    v = sys.version_info
    add(
        "python >= 3.12",
        v >= (3, 12),
        platform.python_version(),
        "install Python 3.12 (Harbor 0.25 requires it); on Windows: `py install 3.12` or python.org, "
        "then re-run the entry script",
    )

    code, out = _run(["git", "--version"])
    add("git", code == 0, out.splitlines()[0] if out else "not found", "install git and put it on PATH")

    code, out = _run(["docker", "version", "--format", "{{.Client.Version}}"])
    add(
        "docker CLI",
        code == 0 or "Client" in out or out[:1].isdigit(),
        out.splitlines()[0] if out else "not found",
        "install Docker Desktop (Windows/macOS) or Docker Engine (Linux)",
    )
    code, out = _run(["docker", "info", "--format", "{{.ServerVersion}} {{.OSType}}"])
    running = code == 0 and bool(out)
    add(
        "docker daemon running",
        running,
        out if running else (out.splitlines()[-1] if out else "unreachable"),
        "start Docker Desktop / `sudo systemctl start docker`; on Linux add your user to the docker group",
    )
    if running:
        add(
            "docker uses Linux containers",
            out.endswith("linux"),
            out.split()[-1],
            "Docker Desktop: right-click the tray icon -> 'Switch to Linux containers'",
        )

    try:
        from importlib.metadata import version

        hv = version("harbor")
        add(
            "harbor package 0.25.x",
            hv.startswith("0.25."),
            hv,
            'pip install "harbor==0.25.*" (or `pip install -r requirements.txt`)',
        )
    except Exception:  # noqa: BLE001 - any import/metadata failure means "not installed"
        add("harbor package 0.25.x", False, "not installed", "pip install -r requirements.txt")
    cli = _harbor_cli()
    add(
        "harbor CLI",
        cli is not None,
        cli or "not on PATH",
        "activate the venv or use .venv/bin/harbor (.venv\\Scripts\\harbor.exe)",
    )

    for mod in ("yaml", "anthropic", "pytest"):
        try:
            __import__(mod)
            add(f"python module {mod}", True, "ok")
        except ImportError:
            add(f"python module {mod}", False, "missing", "pip install -r requirements.txt")

    n = len(list((ROOT / "cache" / "llm").rglob("*.json"))) if (ROOT / "cache" / "llm").exists() else 0
    add(
        "replay cache present",
        n > 0,
        f"{n} cached responses in cache/llm",
        "the cache/ directory is part of the repo - re-clone without sparse/partial checkout",
    )

    crlf = [p for p in (ROOT / "tasks").glob("*/tests/*.sh") if b"\r\n" in p.read_bytes()]
    crlf += [p for p in (ROOT / "crucible" / "templates").rglob("*.sh") if b"\r\n" in p.read_bytes()]
    add(
        "shell scripts use LF line endings",
        not crlf,
        "ok" if not crlf else f"{len(crlf)} file(s) with CRLF, e.g. {crlf[0].relative_to(ROOT)}",
        "git config core.autocrlf false && git rm -r --cached -q . && git reset --hard  (the repo's .gitattributes forces LF)",
    )

    free = shutil.disk_usage(ROOT).free / 1e9
    add(
        f"free disk >= {MIN_FREE_GB} GB",
        free >= MIN_FREE_GB,
        f"{free:.1f} GB",
        "free disk space (Docker images ~2 GB)",
        hard=False,
    )

    code, out = _run(["git", "ls-remote", "--heads", "https://github.com/pallets/click.git", "main"], timeout=45)
    add(
        "network to github.com",
        code == 0,
        "ok" if code == 0 else (out.splitlines()[-1] if out else "failed"),
        "needed once, to clone click and build the image (tests themselves run offline); check proxy/firewall",
        hard=False,
    )

    if os.name == "nt":
        utf8 = sys.flags.utf8_mode or os.environ.get("PYTHONUTF8") == "1"
        add(
            "PYTHONUTF8=1 (Windows)",
            bool(utf8),
            "set" if utf8 else "not set",
            "run.ps1 sets it automatically; by hand: $env:PYTHONUTF8 = '1'",
            hard=False,
        )
    return rows


def main() -> int:
    rows = checks()
    width = max(len(r[0]) for r in rows)
    print(f"Crucible doctor  ({platform.system()} {platform.release()}, {sys.executable})\n")
    hard_fail = False
    for name, ok, hard, detail, fix in rows:
        mark = "OK  " if ok else ("FAIL" if hard else "WARN")
        print(f"  [{mark}] {name:<{width}}  {detail}")
        if not ok:
            print(f"         {'':<{width}}  fix: {fix}")
            hard_fail = hard_fail or hard
    print(
        "\nREADY: run `make all` / `./run.sh` / `./run.ps1`"
        if not hard_fail
        else "\nNOT READY: fix the FAIL lines above, then run `python -m crucible doctor` again"
    )
    return 1 if hard_fail else 0
