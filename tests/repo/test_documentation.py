"""Repository hygiene checks for documentation (M0).

Keeps the ADR index, ADR files and relative Markdown links consistent so documentation
cannot silently drift.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ADR_DIR = REPO_ROOT / "docs" / "adr"
ADR_FILE = re.compile(r"^(\d{4})-[a-z0-9-]+\.md$")
MD_LINK = re.compile(r"\]\(([^)#\s]+\.md)(?:#[^)]*)?\)")
SKIP_DIRS = {".git", ".venv", "node_modules", ".cache", ".pnpm-store"}


def _adr_files() -> list[Path]:
    return sorted(p for p in ADR_DIR.iterdir() if ADR_FILE.match(p.name) and p.stem[:4] != "0000")


def _markdown_files() -> list[Path]:
    return sorted(p for p in REPO_ROOT.rglob("*.md") if not SKIP_DIRS.intersection(p.parts))


def test_adr_numbers_are_sequential_and_unique() -> None:
    numbers = [int(p.name[:4]) for p in _adr_files()]
    assert numbers == list(range(1, len(numbers) + 1))


def test_every_adr_is_listed_in_the_index() -> None:
    index = (ADR_DIR / "README.md").read_text(encoding="utf-8")
    missing = [p.name for p in _adr_files() if f"]({p.name})" not in index]
    assert missing == []


def test_every_adr_declares_status_and_date() -> None:
    for adr in _adr_files():
        text = adr.read_text(encoding="utf-8")
        assert re.search(r"^- \*\*Status:\*\* \S", text, re.MULTILINE), adr.name
        assert re.search(r"^- \*\*Date:\*\* \d{4}-\d{2}-\d{2}$", text, re.MULTILINE), adr.name


def test_relative_markdown_links_resolve() -> None:
    broken: list[str] = []
    for md in _markdown_files():
        for target in MD_LINK.findall(md.read_text(encoding="utf-8")):
            if "://" in target:
                continue
            if not (md.parent / target).resolve().is_file():
                broken.append(f"{md.relative_to(REPO_ROOT)} -> {target}")
    assert broken == []
