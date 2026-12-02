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
    for rel in ("README.md", "docs/TECHNICAL.md", "docs/DEMO_SCRIPT.md", "docs/SUBMISSION_TEXT.md",
                "docs/DECK_OUTLINE.md", "docs/harbor_notes.md"):
        assert (ROOT / rel).stat().st_size > 500, rel


def test_no_secrets_committed():
    pattern = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}|ANTHROPIC_API_KEY\s*=\s*['\"]?sk-")
    for path in ROOT.rglob("*"):
        if path.is_file() and ".git" not in path.parts and ".venv" not in path.parts \
                and "work" not in path.parts and "build" not in path.parts and "jobs" not in path.parts \
                and path.suffix in {".py", ".md", ".json", ".toml", ".yaml", ".yml", ".sh", ".txt", ".html"}:
            assert not pattern.search(path.read_text(encoding="utf-8", errors="ignore")), path
