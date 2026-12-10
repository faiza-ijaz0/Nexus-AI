"""Read-only local environment report for NEXUS AI development.

Reports tool versions and prerequisites without installing, modifying or connecting to
anything. It never opens database connections and never inspects port 5433 or any
PulseDesk resource (ADR-0013). Standard library only.

Usage:
    python scripts/check_env.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REQUIRED_PYTHON = ((3, 12), (3, 14))  # >=3.12,<3.14 (ADR-0010)
REQUIRED_NODE_MAJOR = 24
PG17_BIN_WINDOWS = Path(r"C:\Program Files\PostgreSQL\17\bin")


def _version(command: list[str]) -> str | None:
    exe = shutil.which(command[0])
    if exe is None:
        return None
    try:
        result = subprocess.run(
            [exe, *command[1:]], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    output = (result.stdout or result.stderr).strip()
    return output.splitlines()[0] if output else None


def _uv_version() -> str | None:
    try:
        result = subprocess.run(
            [sys.executable, "-m", "uv", "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def main() -> int:
    problems: list[str] = []
    rows: list[tuple[str, str]] = []

    py = sys.version_info
    py_ok = REQUIRED_PYTHON[0] <= (py.major, py.minor) < REQUIRED_PYTHON[1]
    rows.append(("Python", f"{py.major}.{py.minor}.{py.micro}" + ("" if py_ok else "  (!)")))
    if not py_ok:
        problems.append("Python must be >=3.12,<3.14")

    uv = _uv_version()
    rows.append(("uv (python -m uv)", uv or "missing  (!)"))
    if uv is None:
        problems.append("uv is not importable: python -m pip install --user uv")

    node = _version(["node", "--version"])
    rows.append(("Node.js", node or "missing  (!)"))
    if node is None or not node.lstrip("v").startswith(f"{REQUIRED_NODE_MAJOR}."):
        problems.append(f"Node.js {REQUIRED_NODE_MAJOR}.x is required")

    pnpm = _version(["pnpm", "--version"])
    rows.append(("pnpm", pnpm or "missing  (!)"))
    if pnpm is None:
        problems.append("pnpm is required")

    rows.append(("Git", _version(["git", "--version"]) or "missing"))

    psql = shutil.which("psql") or (
        str(PG17_BIN_WINDOWS / "psql.exe") if (PG17_BIN_WINDOWS / "psql.exe").is_file() else None
    )
    rows.append(("PostgreSQL client (needed from M1)", psql or "not found"))
    rows.append(("Ollama (optional, M6+)", _version(["ollama", "--version"]) or "not installed"))

    width = max(len(name) for name, _ in rows)
    for name, value in rows:
        print(f"{name.ljust(width)}  {value}")

    if problems:
        print("\nProblems:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("\nEnvironment OK for M0.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
