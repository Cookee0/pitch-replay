"""List all plans with their status. The status is stored only in the plan itself.

Usage: python tools/plans.py
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

STATUSES = ("not started", "in progress", "blocked", "done")
PLANS = Path(__file__).resolve().parents[1] / "plans"


@dataclass(frozen=True)
class Plan:
    path: Path
    number: str
    title: str
    status: str
    depends_on: str


def _field(text: str, name: str) -> str | None:
    """A '- Name: value' line from the plan's head, with indented continuation lines."""
    head = text.split("\n## ", 1)[0]
    match = re.search(rf"^- {name}:[ ]*(.*(?:\n  .*)*)", head, re.MULTILINE)
    return " ".join(match[1].split()) if match else None


def read_plans(folder: Path = PLANS) -> tuple[list[Plan], list[str]]:
    """Return every plan except the template, and a list of readable problems."""
    plans, problems, seen = [], [], {}
    for path in sorted(folder.glob("*.md")):
        name = re.fullmatch(r"(\d{3})(?:-[a-z0-9]+)+\.md", path.name)
        if not name:
            problems.append(
                f"{path.name}: name must look like 001-short-description.md"
            )
            continue
        number = name[1]
        if number in seen:
            problems.append(
                f"{path.name}: number {number} is already used by {seen[number]}"
            )
        seen.setdefault(number, path.name)
        if number == "000":
            continue
        text = path.read_text(encoding="utf-8")
        title = re.match(rf"# {number}: (.+)", text)
        if not title:
            problems.append(f"{path.name}: first line must be '# {number}: Title'")
        line = _field(text, "Status") or ""
        status = re.split(r"[;.]", line, maxsplit=1)[0].strip()
        if status not in STATUSES:
            problems.append(
                f"{path.name}: status '{status}' must be one of: {', '.join(STATUSES)}"
            )
        depends_on = _field(text, "Depends on")
        if depends_on is None:
            problems.append(f"{path.name}: the line '- Depends on:' is missing")
        plans.append(
            Plan(
                path,
                number,
                title[1].strip() if title else "?",
                status,
                depends_on or "?",
            )
        )
    return plans, problems


def main() -> int:
    plans, problems = read_plans()
    for plan in plans:
        print(
            f"{plan.number}  {plan.status:<12} {plan.title}  (depends on: {plan.depends_on})"
        )
    for problem in problems:
        print(f"ERROR {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
