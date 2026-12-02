"""Custom Harbor agents used by Crucible.

PatchReplayAgent re-plays a recorded attempt by a real coding agent: it uploads a
patch file and applies it inside the task container with `git apply`. This lets an
attempt that was produced elsewhere (e.g. a Claude Code session that only saw
instruction.md and a clean checkout) be graded by the real Harbor verifier.

Usage:
    harbor run -p tasks/<id> -a crucible.harbor_agents:PatchReplayAgent \
        --ak patch=validation/agent_runs/<id>/<agent>/attempt-1.patch ...
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from harbor.agents.base import BaseAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext


class PatchReplayAgent(BaseAgent):
    def __init__(self, *args: Any, patch: str | None = None, workdir: str = "/app", **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if not patch:
            raise ValueError("PatchReplayAgent needs --ak patch=<path to .patch file>")
        self._patch = Path(patch).resolve()
        self._workdir = workdir

    @staticmethod
    def name() -> str:
        return "crucible-patch-replay"

    def version(self) -> str:
        return "1.0.0"

    async def setup(self, environment: BaseEnvironment) -> None:
        return

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        if self._patch.stat().st_size == 0:
            return  # the recorded attempt made no change
        await environment.upload_file(self._patch, "/tmp/replay.patch")
        await environment.exec(command=f"cd {self._workdir} && git apply --whitespace=nowarn /tmp/replay.patch")
