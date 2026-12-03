"""Single LLM client for every pipeline stage.

* Every request is keyed by a SHA-256 of (stage, model, system, prompt).
* ``replay`` mode (default) only reads ``cache/llm/<stage>/<key>.json``; a miss is
  a hard, clearly explained error. No API key, no network.
* ``live`` mode calls the Anthropic Messages API (key from ``ANTHROPIC_API_KEY``
  or any credential the SDK resolves), with retries + exponential backoff, and
  writes the response to the cache so the run becomes replayable.
* ``session`` mode is for building the cache without an API key: a miss writes
  the exact prompt to ``cache/pending/`` and stops, so an operator (or an
  agentic coding session acting as the model) can supply the response with
  ``python -m crucible answer``. Provenance is recorded in every cache entry.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import log
from .log import StageError

# USD per 1M tokens (input, output) - Anthropic first-party list prices.
PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


class PendingResponse(StageError):
    """Raised in session mode when a prompt has no cached response yet."""


@dataclass
class LLMResult:
    text: str
    key: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    cached: bool

    def json(self) -> Any:
        return extract_json(self.text)


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token) used when no usage is recorded."""
    return max(1, len(text) // 4)


def extract_json(text: str) -> Any:
    """Parse a JSON object/array from a model response (fenced or bare)."""
    m = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.S)
    body = m.group(1) if m else text
    body = body.strip()
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        start = min([i for i in (body.find("{"), body.find("[")) if i >= 0], default=-1)
        if start < 0:
            raise
        return json.loads(body[start:])


def extract_block(text: str, lang: str) -> str:
    """Return the first fenced code block of the given language."""
    # The closing fence must use the same number of backticks as the opening one,
    # so a ````markdown block may contain ``` code fences.
    m = re.search(rf"^(`{{3,}}){lang}[ \t]*\n(.*?)\n\1[ \t]*$", text, re.S | re.M)
    if not m:
        raise ValueError(f"no ```{lang} block in response")
    return m.group(2).rstrip("\n") + "\n"


class LLMClient:
    def __init__(
        self,
        cache_dir: Path,
        pending_dir: Path,
        model: str,
        mode: str = "replay",
        max_retries: int = 5,
        seed: int = 1729,
    ) -> None:
        if mode not in ("replay", "live", "session"):
            raise ValueError(f"unknown LLM mode {mode!r}")
        self.cache_dir = cache_dir
        self.pending_dir = pending_dir
        self.model = model
        self.mode = mode
        self.max_retries = max_retries
        self._rng = random.Random(seed)
        self.usage: list[dict[str, Any]] = []
        self.context: str | None = None  # e.g. candidate id, for cost attribution

    # ------------------------------------------------------------------ keys
    @staticmethod
    def key_for(stage: str, model: str, system: str, prompt: str) -> str:
        blob = json.dumps(
            {"stage": stage, "model": model, "system": system, "prompt": prompt},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:24]

    def _path(self, stage: str, key: str) -> Path:
        return self.cache_dir / stage / f"{key}.json"

    # ------------------------------------------------------------------ call
    def complete(self, stage: str, system: str, prompt: str, max_tokens: int = 16000) -> LLMResult:
        key = self.key_for(stage, self.model, system, prompt)
        path = self._path(stage, key)
        if path.exists():
            entry = json.loads(path.read_text(encoding="utf-8"))
            res = self._result(entry, key, cached=True)
            self._record(stage, res, entry.get("provenance", "cache"))
            return res
        if self.mode == "replay":
            raise StageError(
                stage,
                f"no cached LLM response for key {key} (cache/llm/{stage}/{key}.json)",
                hint="replay mode only uses committed responses; run with --live and "
                "ANTHROPIC_API_KEY set to regenerate, or restore the cache/ directory.",
            )
        if self.mode == "session":
            self.pending_dir.mkdir(parents=True, exist_ok=True)
            (self.pending_dir / f"{stage}__{key}.md").write_text(
                f"<!-- stage={stage} key={key} model={self.model} -->\n# SYSTEM\n\n{system}\n\n# PROMPT\n\n{prompt}\n",
                encoding="utf-8",
                newline="\n",
            )
            raise PendingResponse(stage, f"prompt written to cache/pending/{stage}__{key}.md")
        entry = self._call_live(stage, system, prompt, max_tokens)
        self._store(stage, key, system, prompt, entry)
        res = self._result(entry, key, cached=False)
        self._record(stage, res, entry["provenance"])
        return res

    def answer(self, stage: str, key: str, text: str, provenance: str) -> Path:
        """Store an externally produced response for a pending prompt."""
        pend = self.pending_dir / f"{stage}__{key}.md"
        if not pend.exists():
            raise StageError(stage, f"no pending prompt {pend.name}")
        if not text.strip():
            raise StageError(stage, "refusing to store an empty response")
        raw = pend.read_text(encoding="utf-8")
        system = raw.split("# SYSTEM\n\n", 1)[1].split("\n\n# PROMPT\n\n", 1)[0]
        prompt = raw.split("\n\n# PROMPT\n\n", 1)[1][:-1]
        if self.key_for(stage, self.model, system, prompt) != key:
            raise StageError(stage, "pending prompt does not hash to its key")
        entry = {
            "text": text,
            "input_tokens": estimate_tokens(system + prompt),
            "output_tokens": estimate_tokens(text),
            "usage_estimated": True,
            "provenance": provenance,
        }
        path = self._store(stage, key, system, prompt, entry)
        pend.unlink()
        return path

    # ------------------------------------------------------------- internals
    def _store(self, stage: str, key: str, system: str, prompt: str, entry: dict[str, Any]) -> Path:
        path = self._path(stage, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        full = {
            "key": key,
            "stage": stage,
            "model": self.model,
            "prompt_sha256": hashlib.sha256((system + prompt).encode()).hexdigest(),
            "system": system,
            "prompt": prompt,
            **entry,
        }
        path.write_text(json.dumps(full, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return path

    def _result(self, entry: dict[str, Any], key: str, cached: bool) -> LLMResult:
        it, ot = int(entry.get("input_tokens", 0)), int(entry.get("output_tokens", 0))
        pin, pout = PRICES.get(entry.get("model", self.model), PRICES["claude-opus-5-5"])
        return LLMResult(entry["text"], key, it, ot, round(it * pin / 1e6 + ot * pout / 1e6, 5), cached)

    def _record(self, stage: str, res: LLMResult, provenance: str) -> None:
        self.usage.append(
            {
                "stage": stage,
                "candidate": self.context,
                "key": res.key,
                "input_tokens": res.input_tokens,
                "output_tokens": res.output_tokens,
                "cost_usd": res.cost_usd,
                "cached": res.cached,
                "provenance": provenance,
            }
        )

    def _call_live(self, stage: str, system: str, prompt: str, max_tokens: int) -> dict[str, Any]:
        import anthropic  # imported lazily: replay mode never needs it

        client = anthropic.Anthropic(max_retries=0)
        delay = 2.0
        for attempt in range(1, self.max_retries + 1):
            try:
                log.event(stage, "LLM call", model=self.model, attempt=attempt)
                with client.messages.stream(
                    model=self.model,
                    max_tokens=max_tokens,
                    system=system,
                    output_config={"effort": "high"},
                    messages=[{"role": "user", "content": prompt}],
                ) as stream:
                    msg = stream.get_final_message()
                if msg.stop_reason == "refusal":
                    raise StageError(stage, "model refused the request")
                text = "".join(b.text for b in msg.content if b.type == "text")
                return {
                    "text": text,
                    "input_tokens": msg.usage.input_tokens,
                    "output_tokens": msg.usage.output_tokens,
                    "usage_estimated": False,
                    "provenance": f"anthropic-api:{self.model}",
                    "request_id": getattr(msg, "_request_id", None),
                }
            except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.InternalServerError) as exc:
                if attempt == self.max_retries:
                    raise StageError(stage, f"LLM call failed after {attempt} attempts: {exc}") from exc
                sleep = min(delay * 2 ** (attempt - 1), 60) + self._rng.uniform(0, 1)
                log.event(
                    stage, "LLM retry", level="warn", attempt=attempt, sleep=round(sleep, 1), error=type(exc).__name__
                )
                time.sleep(sleep)
            except anthropic.AuthenticationError as exc:
                raise StageError(stage, "Anthropic authentication failed", hint="set ANTHROPIC_API_KEY") from exc
        raise AssertionError("unreachable")


def make_client(cfg: Any, mode: str) -> LLMClient:
    if mode == "live" and not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        log.event("llm", "no ANTHROPIC_API_KEY found; the SDK will try other credential sources", level="warn")
    return LLMClient(cfg.paths.llm_cache, cfg.paths.pending, cfg.model, mode=mode, seed=int(cfg.gen["seed"]))
