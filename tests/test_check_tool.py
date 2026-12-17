"""The local check must run every step, and must fail if any step fails."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parents[1] / "tools/check.py"


@pytest.fixture
def check(monkeypatch):
    spec = importlib.util.spec_from_file_location("check_tool", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.shutil, "which", lambda name: name)
    return module


def run_with(check, monkeypatch, failing, argv):
    seen = []

    def fake_run(command, **kwargs):
        seen.append(" ".join(command[1:]))
        return subprocess.CompletedProcess(command, int(failing in seen[-1]))

    monkeypatch.setattr(check.subprocess, "run", fake_run)
    return check.main(argv), seen


@pytest.mark.parametrize(
    "failing", ["ruff check", "ruff format", "plans.py", "lock --check", "pytest"]
)
def test_one_failing_step_fails_the_check_but_all_steps_run(
    check, monkeypatch, failing
):
    code, seen = run_with(check, monkeypatch, failing, [])
    assert code == 1 and len(seen) == 5


def test_success_and_options(check, monkeypatch):
    code, seen = run_with(check, monkeypatch, "nothing", ["--no-tests"])
    assert code == 0 and len(seen) == 4 and "-m ruff format --check ." in seen
    _, seen = run_with(check, monkeypatch, "nothing", ["--fix", "--no-tests"])
    assert "-m ruff check --fix ." in seen and "-m ruff format ." in seen


def test_missing_program_is_a_failure(check, monkeypatch):
    monkeypatch.setattr(check.shutil, "which", lambda name: None)
    assert check.main(["--no-tests"]) == 1
