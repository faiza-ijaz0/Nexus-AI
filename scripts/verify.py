"""Run every repository quality gate, identically on Windows and in Linux CI.

Usage:
    python scripts/verify.py                # all checks
    python scripts/verify.py --only python  # Python checks only
    python scripts/verify.py --only js      # JavaScript/TypeScript checks only

uv is always invoked as ``python -m uv`` (ADR-0009). Standard library only.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
UV = [sys.executable, "-m", "uv"]


@dataclass(frozen=True)
class Check:
    group: str
    name: str
    command: list[str]


def _pnpm() -> list[str]:
    exe = shutil.which("pnpm")
    if exe is None:
        sys.exit("pnpm not found on PATH; install dependencies first (see docs/runbooks).")
    return [exe]


def build_checks(groups: set[str]) -> list[Check]:
    checks: list[Check] = []
    if "python" in groups:
        run = [*UV, "run", "--frozen"]
        checks += [
            Check("python", "uv lockfile is up to date", [*UV, "lock", "--check"]),
            Check("python", "ruff format", [*run, "ruff", "format", "--check", "."]),
            Check("python", "ruff lint", [*run, "ruff", "check", "."]),
            Check("python", "mypy (strict)", [*run, "mypy"]),
            Check("python", "import-linter", [*run, "lint-imports"]),
            Check(
                "python",
                "pytest + coverage",
                [*run, "pytest", "--cov", "--cov-report=term-missing"],
            ),
        ]
    if "js" in groups:
        pnpm = _pnpm()
        checks += [
            Check("js", "prettier", [*pnpm, "exec", "prettier", "--check", "."]),
            Check("js", "eslint", [*pnpm, "exec", "eslint", "--max-warnings=0", "."]),
        ]
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", choices=["python", "js"], help="run a single check group")
    args = parser.parse_args()
    groups = {args.only} if args.only else {"python", "js"}

    results: list[tuple[Check, bool, float]] = []
    for check in build_checks(groups):
        print(f"\n=== [{check.group}] {check.name} ===", flush=True)
        started = time.perf_counter()
        ok = subprocess.run(check.command, cwd=REPO_ROOT, check=False).returncode == 0
        results.append((check, ok, time.perf_counter() - started))

    print("\n=== Summary ===")
    for check, ok, seconds in results:
        print(f"{'PASS' if ok else 'FAIL'}  [{check.group}] {check.name}  ({seconds:.1f}s)")
    failed = [c for c, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
