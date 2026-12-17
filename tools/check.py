"""Run the same checks as GitHub. Use it before asking for a review or a merge.

Usage: python tools/check.py [--fix] [--no-tests]
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def commands(fix: bool, tests: bool) -> list[tuple[str, list[str]]]:
    ruff = [sys.executable, "-m", "ruff"]
    result = [
        ("lint", [*ruff, "check", *(["--fix"] if fix else []), "."]),
        ("format", [*ruff, "format", *([] if fix else ["--check"]), "."]),
        ("plans", [sys.executable, "tools/plans.py"]),
        ("lock file", ["uv", "lock", "--check"]),
    ]
    if tests:
        result.append(("tests", [sys.executable, "-m", "pytest", "-q"]))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fix", action="store_true", help="repair what Ruff can")
    parser.add_argument("--no-tests", action="store_true")
    args = parser.parse_args(argv)
    failed = []
    for name, command in commands(args.fix, not args.no_tests):
        print(f"== {name}", flush=True)
        if shutil.which(command[0]) is None:
            print(f"{command[0]} is not installed")
            failed.append(name)
            continue
        environment = {"SDL_VIDEODRIVER": "dummy", **os.environ}
        if subprocess.run(command, cwd=ROOT, env=environment).returncode:
            failed.append(name)
    print(f"FAILED: {', '.join(failed)}" if failed else "All checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
