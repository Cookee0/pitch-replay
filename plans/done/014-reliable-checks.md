# 014: Reliable tests and automatic checks

- Status: done
- Depends on: none. Finish it before starting further feature plans.
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

A normal test run is green on Windows, so a red test always means a real problem. Forgotten updates of
the index or of a finished plan make a test fail instead of relying on an agent's memory.

## Not included

- Making the renderer or the statistics faster (plan 002).
- Tests with real footage (plan 015).

## Background

- Two tests in `tests/test_export.py` write a `#!/bin/sh` script and run it as FFmpeg. Windows cannot
  execute it: `test_ffmpeg_failure_has_stderr_and_no_partial_file` and
  `test_ffmpeg_override_uses_x264_without_licence_probe`.
- Five cases check a time limit: `test_frame_time_budget` (three failing cases) in
  `tests/test_renderer.py`, `test_summary_sixty_seconds_under_two_seconds` in `tests/test_stats.py`
  and `test_position_series_summary_and_budget` in `tests/test_position_stats.py`. Their result
  depends on what else the PC is doing.
- The marker `slow` exists in `pyproject.toml`. Only `test_frame_time_budget` uses it, and it still
  runs by default.
- There is no CI. Plan status is stored both in the plan and in `INDEX.md`, so the two can differ.

## Files

- Change: `pyproject.toml` (pytest section only), `tests/test_export.py`, `tests/test_renderer.py`,
  `tests/test_stats.py`, `tests/test_position_stats.py`, `README.md`, `CONTRIBUTING.md`,
  `AGENTS.md`, `INDEX.md`, `plans/000-template.md`.
- Create: `tools/plans.py`, `tests/test_project_docs.py`, `.github/workflows/tests.yml`.
- Leave alone: everything in `src/`, the dependencies in `pyproject.toml`, `uv.lock`.

## Definitions

- Plan status line: `- Status: <word>`, optionally followed by `;` or `.` and an explanation. The word
  is one of `not started`, `in progress`, `blocked`, `done`.
- Plan file name: `NNN-words-with-hyphens.md`, with a unique number. `000` is the template.

## Check this plan first

Do this before changing any code, and write the result here.

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [x] The files and functions named in this plan exist and work as described in "Background".
- [x] No other agent is changing the same files.
- [x] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17, 41c14da
- Corrections made to this plan: none before the start

## Steps

1. Shell-script tests: add a helper in `tests/test_export.py` that writes the fake FFmpeg as a Python
   script plus a starter: a `.cmd` file on Windows, an executable `sh` file elsewhere. Both tests must
   check the same things as before. Do not skip them.
2. Time limits: mark all five cases `slow`, and add `and not slow` to the default `-m` expression.
   `test_position_series_summary_and_budget` also checks results: split it, so that only its time check
   is `slow`. Do not change any limit. Correct the README sentence saying that the renderer budget test
   runs by default, and document `pytest -m slow`.
3. Write `tools/plans.py`, standard library only. It prints number, title, status and dependencies of
   every plan. An invalid status, name or duplicate number gives an error and exit code 1.
4. Remove the status and dependency columns from `INDEX.md` and point to `python tools/plans.py`. Remove
   "in INDEX.md" from the status rules in `AGENTS.md`. Status then exists only in the plan.
5. Write `tests/test_project_docs.py`, with a message in each test that says what to do:
   - every file in `plans/`, every document in `docs/` and every module in `src/` is in `INDEX.md`;
   - every relative link in `AGENTS.md`, `INDEX.md`, `docs/` and `plans/` points to an existing file;
   - all plans are valid according to `tools/plans.py`;
   - a plan with the status `done` has no empty line in its outcomes section and has a `Review:` line;
   - numbers in `docs/decisions.md` and `docs/mistakes.md` are unique.
   Confirm that each test can fail: break the thing once, see it fail, restore it.
6. Ask the user whether GitHub Actions may be used. If yes, create a workflow for pushes and pull
   requests, on Windows and Ubuntu, Python 3.12, with `.[dev]` only. Tests in `tests/extract/` are
   skipped automatically without OpenCV; say in the README that CI does not cover them.
7. Replace the section "Known failing tests" in `AGENTS.md` with the new baseline. Set mistake M-005
   to fixed.

## Acceptance checks

- [x] `.\.venv\Scripts\python.exe -m pytest -q` on Windows: no failures. Write the numbers here.
- [x] `.\.venv\Scripts\python.exe -m pytest -q -m slow` runs exactly the time checks. Write the numbers here;
      failures are allowed and belong to plan 002.
- [x] `python tools/plans.py` lists all plans.
- [x] Removing one plan from `INDEX.md` makes a test fail with a helpful message.
- [x] If CI was approved: the first run on GitHub is green.

## Stop and ask the user if

- A test fails that is not named in the background.
- Another agent is changing one of these test files.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / 2026-12-17
- What was built: `tools/plans.py`, `tests/test_project_docs.py`, `.github/workflows/tests.yml`, a fake
  FFmpeg that runs on Windows, opt-in time limits, and an index without status and dependencies.
- Differences from the plan, and why: the index lost its dependency column too, because it duplicated the
  plans in the same way. Step 6: the user approved CI on
  2026-12-17 with "I wanted you to do all your recommendations"; CI was one of them. The Linux job also
  installs graphics libraries, because skia needs them. The branch contains the reset of plan 001 as a
  separate commit (d3ba690), which the user had requested ("reset the plan"). `AGENTS.md` also says how to
  name the worktree to the reviewer, because the first review was started from the main folder.
- Real results of the acceptance checks:
  - Normal run in this worktree's own `.venv`: 370 passed, 0 failed, 7 deselected.
  - `-m slow`: 4 failed, 1 passed, 372 deselected. The PC was not idle.
  - `tools/plans.py` lists 15 plans, exit code 0.
  - Each document check was broken once on purpose and failed with its message.
  - A new environment with `.[dev]` only, as on GitHub: 225 passed, 6 deselected on Windows.
  - GitHub: the first run was green; the user checked it.
- Review: round 1, Haiku, CHANGES NEEDED. Fixed: the checks were repeated in the worktree's own
  environment, the plan 001 reset is recorded, and the encoding in `fake_ffmpeg` was added. Rejected:
  nothing. Ruff is outside this plan and belongs to plan 016. Round 2: not recorded; the user accepted the plan as done after the green GitHub run.
- Decisions added to docs/decisions.md: D-010, D-011
- Mistakes added to docs/mistakes.md: M-008; M-005 is fixed
- INDEX.md updated: yes
- Left open: the four time limits (plan 002)
