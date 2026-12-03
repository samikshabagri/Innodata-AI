"""Documentation constraints that judges/portals rely on."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _block(name: str) -> str:
    text = (ROOT / "docs" / "SUBMISSION_TEXT.md").read_text(encoding="utf-8")
    return re.search(rf"<!-- {name}:start -->\n(.*?)\n<!-- {name}:end -->", text, re.S).group(1).strip()


def test_submission_blocks_fit_portal_limit():
    for name in ("brief", "stack"):
        assert 200 < len(_block(name)) < 1000, (name, len(_block(name)))


def test_required_docs_exist():
    for rel in (
        "README.md",
        "docs/TECHNICAL.md",
        "docs/DEMO_SCRIPT.md",
        "docs/SUBMISSION_TEXT.md",
        "docs/DECK_OUTLINE.md",
        "docs/harbor_notes.md",
    ):
        assert (ROOT / rel).stat().st_size > 500, rel


def test_no_secrets_committed():
    """Scan every file tracked by git (what judges receive), not local venvs or caches."""
    import subprocess

    pattern = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}|ANTHROPIC_API_KEY\s*=\s*['\"]?sk-")
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    for rel in tracked.splitlines():
        path = ROOT / rel
        if path.is_file() and path.name != "test_docs.py":
            assert not pattern.search(path.read_text(encoding="utf-8", errors="ignore")), rel
