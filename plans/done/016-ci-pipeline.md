# 016: CI pipeline

- Status: done
- Depends on: 014
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

Every push is checked on GitHub for formatting, likely errors, document rules and all tests. The same
checks run locally with one command, so a push does not fail by surprise.

## Not included

- Type checking, test coverage, releases and automatic deployment.
- GPU, model download, network and time-limit tests.
- Branch protection on GitHub. That is a setting only the user should change.

## Background

- The code was formatted with Ruff once (commit 20b7ec3), but there was no configuration, dependency or
  check. Six of 94 files had drifted.
- Plan 014 added a workflow with the base tests only.
- `require_extract` needs torch even for side-by-side export, so 4 tests fail without it.
- `detect.py` and other extraction files are part of the cache keys in `extract/pipeline.py`. Any change to
  them, even formatting, makes the next extraction of a video start from the beginning once.

## Files

- Change: `pyproject.toml`, `uv.lock` (only Ruff), `.github/workflows/tests.yml`, the documents, and Python files
  by automatic import sorting and formatting.
- Change by hand: `extract/cleanup.py`, `extract/calibration.py`, `tests/extract/synthetic_broadcast.py`,
  `tests/extract/test_view.py`.
- Create: `tools/check.py`, `tests/test_check_tool.py`.
- Leave alone: the behaviour of everything in `src/`.

## Definitions

- Lint rules: E4, E7, E9, F, W, I, B and PLW1514, without E741 and B905.
- The job `CI passed` succeeds only if all other jobs succeeded. A skipped job counts as a failure.

## Check this plan first

Do this before changing any code, and write the result here.

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [x] The files and functions named in this plan exist and work as described in "Background".
- [x] No other agent is changing the same files.
- [x] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17, d4716d0
- Corrections made to this plan: 014 is finished except for its review and first GitHub run, which this plan
  shares

## Steps

1. Add Ruff to the `dev` extra and configure the rules.
2. Apply the safe automatic fixes and the format. Fix the rest by hand without changing behaviour.
3. Write `tools/check.py` with tests: one failing step fails the result, but all steps run.
4. Extend the workflow: checks, base tests on Windows and Ubuntu, all tests on Ubuntu with CPU torch, and
   one final job.
5. Update the documents.

## Acceptance checks

- [x] `python tools/check.py` ends with "All checks passed."
- [x] A badly formatted file and an unused import each make it fail.
- [x] The lock file changed only by adding Ruff.
- [x] The first run on GitHub is green.

## Stop and ask the user if

- A lint fix would change behaviour.
- GitHub needs a paid feature or a secret.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / 2026-12-17
- What was built: see steps 1 to 5
- Differences from the plan, and why: none
- Real results of the acceptance checks: 
  - `tools/check.py` on Windows: all five steps pass, 377 tests passed, 7 deselected.
  - A file with an unused import failed `lint` and `format`; a file with `x=1` failed `format`.
  - `uv.lock`: only the package `ruff` 0.17.7 was added.
  - The Linux installation with CPU torch resolves without CUDA packages. It was not installed or run.
  - GitHub: the branch was merged into `main` (cc2a485) and the workflow `CI` was green on that push
    (run 49955322630). It was green again on the later pushes to `main`, for example 71aba5b
    (run 50164417294). So the Linux jobs did run on GitHub after all.
- Review: none. The `plan-reviewer` was never run. On 2026-12-17 the user said the pipeline is live and
  asked to close the plan as done without a review.
- Decisions added to docs/decisions.md: D-013
- Mistakes added to docs/mistakes.md: none
- INDEX.md updated: yes
- Left open: nothing. The Linux jobs could not be tried on the development PC, but GitHub ran them.
