"""Pipeline configuration and well-known paths."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Paths:
    root: Path = ROOT
    work: Path = ROOT / "work"
    build: Path = ROOT / "build"
    cache: Path = ROOT / "cache"
    tasks: Path = ROOT / "tasks"
    validation: Path = ROOT / "validation"
    templates: Path = ROOT / "crucible" / "templates"
    prompts: Path = ROOT / "crucible" / "prompts"

    @property
    def repo(self) -> Path:
        return self.work / "repo"

    @property
    def llm_cache(self) -> Path:
        return self.cache / "llm"

    @property
    def pending(self) -> Path:
        return self.cache / "pending"


@dataclass
class Config:
    raw: dict[str, Any]
    path: Path
    paths: Paths = field(default_factory=Paths)

    # convenience accessors -------------------------------------------------
    @property
    def repo(self) -> dict[str, Any]:
        return self.raw["repo"]

    @property
    def docker(self) -> dict[str, Any]:
        return self.raw["docker"]

    @property
    def test(self) -> dict[str, Any]:
        return self.raw["test"]

    @property
    def gen(self) -> dict[str, Any]:
        return self.raw["generation"]

    @property
    def categories(self) -> list[dict[str, str]]:
        return self.raw["categories"]

    @property
    def base_commit(self) -> str:
        return self.repo["base_commit"]

    @property
    def model(self) -> str:
        return os.environ.get("CRUCIBLE_MODEL", self.gen["model"])


def load_config(path: str | Path | None = None) -> Config:
    p = Path(path) if path else ROOT / "config" / "click.yaml"
    with p.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    for key in ("repo", "docker", "test", "generation", "categories"):
        if key not in raw:
            raise ValueError(f"config {p} is missing required section '{key}'")
    return Config(raw=raw, path=p)
