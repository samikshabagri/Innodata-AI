import sys

import pytest

from crucible.log import StageError
from crucible.sandbox import run


def test_timeout_becomes_stage_error_not_traceback():
    with pytest.raises(StageError, match="timed out after 1s"):
        run([sys.executable, "-c", "import time; time.sleep(30)"], timeout=1)


def test_timeout_retries_then_fails(monkeypatch):
    calls = []
    import crucible.sandbox as sb

    real = sb.subprocess.run
    monkeypatch.setattr(sb.subprocess, "run", lambda *a, **k: (calls.append(a[0]), real(*a, **k))[1])
    with pytest.raises(StageError):
        run([sys.executable, "-c", "import time; time.sleep(30)"], timeout=1, retries=1)
    assert len(calls) == 2
