"""Structured logging: human-readable console lines + JSON-lines file."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

_LOG_FILE: Path | None = None


def configure(log_file: Path) -> None:
    global _LOG_FILE
    log_file.parent.mkdir(parents=True, exist_ok=True)
    _LOG_FILE = log_file


def event(stage: str, msg: str, level: str = "info", **fields: Any) -> None:
    """Emit one structured log record."""
    rec = {"ts": round(time.time(), 3), "level": level, "stage": stage, "msg": msg}
    rec.update(fields)
    extra = " ".join(f"{k}={v}" for k, v in fields.items() if not isinstance(v, (dict, list)))
    line = f"[{level.upper():5}] {stage:10} {msg}" + (f"  ({extra})" if extra else "")
    print(line, file=sys.stderr if level in ("error", "warn") else sys.stdout, flush=True)
    if _LOG_FILE is not None:
        with _LOG_FILE.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")


class StageError(RuntimeError):
    """A clear, user-facing pipeline failure."""

    def __init__(self, stage: str, msg: str, hint: str | None = None) -> None:
        self.stage = stage
        self.hint = hint
        super().__init__(f"[{stage}] {msg}" + (f"\n  hint: {hint}" if hint else ""))
