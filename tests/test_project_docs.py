"""Keep the documents that agents rely on complete. Each message says what to do."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load_plans_tool():
    spec = importlib.util.spec_from_file_location("plans_tool", ROOT / "tools/plans.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


plans_tool = _load_plans_tool()


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def unfinished_outcomes(text):
    """Empty entries in the outcomes section, plus 'Review' if it is missing."""
    section = text.partition("## Outcomes and decisions")[2]
    empty = re.findall(r"^- ([^:\n]+):[ ]*$(?!\n[ ]+\S)", section, re.MULTILINE)
    if not re.search(r"^- Review:", section, re.MULTILINE):
        empty.append("Review")
    return empty


def duplicates(text, letter):
    numbers = re.findall(rf"^## ({letter}-\d{{3}}):", text, re.MULTILINE)
    return sorted({n for n in numbers if numbers.count(n) > 1})


def test_index_lists_every_plan_document_module_and_tool():
    index = read("INDEX.md")
    linked = [*plans_tool.plan_files(ROOT / "plans"), *(ROOT / "docs").rglob("*.md")]
    missing = [
        p.relative_to(ROOT).as_posix()
        for p in linked
        if f"]({p.relative_to(ROOT).as_posix()})" not in index
    ]
    code = [*(ROOT / "src").rglob("*.py"), *(ROOT / "tools").glob("*.py")]
    missing += [
        p.relative_to(ROOT).as_posix()
        for p in code
        if p.name != "__init__.py"
        and not re.search(rf"[`/]{re.escape(p.name)}`", index)
    ]
    assert not missing, f"Add these to INDEX.md with one sentence each: {missing}"


def test_relative_links_in_agent_documents_exist():
    files = [ROOT / "AGENTS.md", ROOT / "INDEX.md"]
    files += [*(ROOT / "docs").rglob("*.md"), *plans_tool.plan_files(ROOT / "plans")]
    broken = [
        f"{path.relative_to(ROOT).as_posix()} -> {link}"
        for path in files
        for link in re.findall(r"\]\(([^)#\s]+)", path.read_text(encoding="utf-8"))
        if "://" not in link and not (path.parent / link).exists()
    ]
    assert not broken, f"Correct these links: {broken}"


def test_plans_are_valid():
    plans, problems = plans_tool.read_plans()
    assert plans and not problems, f"Correct these plans: {problems}"


def test_finished_plans_have_outcomes_and_review():
    plans, _ = plans_tool.read_plans()
    unfinished = {
        plan.path.name: empty
        for plan in plans
        if plan.status == "done"
        and (empty := unfinished_outcomes(plan.path.read_text(encoding="utf-8")))
    }
    assert not unfinished, f"Fill in these lines before setting 'done': {unfinished}"


@pytest.mark.parametrize(
    "path,letter", [("docs/decisions.md", "D"), ("docs/mistakes.md", "M")]
)
def test_log_numbers_are_unique(path, letter):
    repeated = duplicates(read(path), letter)
    assert not repeated, f"Renumber your own new entry in {path}: {repeated}"


def test_plan_reader_reports_each_kind_of_problem(tmp_path):
    good = "# 001: Title\n\n- Status: in progress; half\n- Depends on: 002,\n  003\n\n## Goal\n"
    (tmp_path / "001-good.md").write_text(good, encoding="utf-8")
    plans, problems = plans_tool.read_plans(tmp_path)
    assert (plans[0].status, plans[0].depends_on, problems) == (
        "in progress",
        "002, 003",
        [],
    )
    (tmp_path / "001-twice.md").write_text(good, encoding="utf-8")
    (tmp_path / "2-name.md").write_text(good, encoding="utf-8")
    (tmp_path / "003-bad.md").write_text(
        "# 003: T\n\n- Status: finished\n", encoding="utf-8"
    )
    text = " | ".join(plans_tool.read_plans(tmp_path)[1])
    assert "already used" in text and "must look like" in text
    assert "status 'finished'" in text and "Depends on" in text


def test_plan_folder_must_match_status_and_checks(tmp_path):
    (tmp_path / "open").mkdir()
    (tmp_path / "done").mkdir()
    body = "# 001: T\n\n- Status: {}\n- Depends on: none\n\n## Acceptance checks\n\n- [{}] x\n"
    (tmp_path / "done" / "001-a.md").write_text(
        body.format("in progress", "x"), "utf-8"
    )
    (tmp_path / "open" / "002-b.md").write_text(
        body.format("done", "x").replace("001", "002"), "utf-8"
    )
    (tmp_path / "done" / "003-c.md").write_text(
        body.format("done", " ").replace("001", "003"), "utf-8"
    )
    (tmp_path / "done" / "004-d.md").write_text(
        body.format("done", "x").replace("001", "004"), "utf-8"
    )
    text = " | ".join(plans_tool.read_plans(tmp_path)[1])
    assert "001-a.md: status 'in progress' belongs in plans/open/" in text
    assert "002-b.md: status 'done' belongs in plans/done/" in text
    assert "003-c.md: status 'done' but an acceptance check is not ticked" in text
    assert "004-d.md" not in text


def test_outcome_and_number_checks_can_fail():
    head = "## Outcomes and decisions\n\n"
    assert unfinished_outcomes(head + "- Left open:\n- Review: PASS\n") == ["Left open"]
    assert unfinished_outcomes(head + "- Left open: none\n") == ["Review"]
    assert unfinished_outcomes(head + "- Left open:\n  - one\n- Review: PASS\n") == []
    assert duplicates("## D-001: a\n## D-001: b\n", "D") == ["D-001"]
