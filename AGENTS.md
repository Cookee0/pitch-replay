# How AI agents develop in this project

Read this file completely before changing anything. Then read [INDEX.md](INDEX.md),
[docs/decisions.md](docs/decisions.md) and [docs/mistakes.md](docs/mistakes.md).

## Rule 1: three files must ALWAYS be up to date

This is mandatory, not optional clean-up. Work is not finished while any of these is stale.

- **[INDEX.md](INDEX.md)**: update it in the same change whenever you add, move, rename
  or delete a document, folder, module or plan.
- **[docs/decisions.md](docs/decisions.md)**: add an entry as soon as a decision is made
  that a later developer could question or undo. Do not wait until the end.
- **[docs/mistakes.md](docs/mistakes.md)**: add an entry as soon as you understand a mistake
  (wrong assumption, broken approach, bug you introduced, misleading test).

If you notice that one of them is already wrong, correct it now, even if you did not cause it.
If you had nothing to record, say so in your final message.

Keep the two logs short. When one has more than 40 entries, move those marked `fixed` or `replaced` to
`docs/archive/`, keep their numbers, and add the archive to INDEX.md.

## What the project does

pitch-replay turns football video or open tracking data into a replay with statistics.

1. A producer creates a `Clip`: an importer, the synthetic demo, or video extraction.
2. `tracking.py` validates it, and saves or loads it as a folder.
3. `stats.py` calculates numbers from the `Clip`.
4. `renderer.py` draws one frame. `viewer.py` shows it, `export.py` writes it to MP4.

Extraction stages in `extract/pipeline.py`, in order: shot segments, detections, people
tracks, pitch mapping, visible area, projection, kit colours, roles, stitching, clean-up,
ball, assemble.

## Setup and commands

Run everything from the repository root. Python 3.12 is the tested version.

```powershell
uv venv --python 3.12
uv pip install -e ".[dev,extract]"
$env:SDL_VIDEODRIVER = 'dummy'
.\.venv\Scripts\python.exe -m pytest -q tests/test_stats.py   # one file
.\.venv\Scripts\python.exe -m pytest -q                       # everything
```

On macOS or Linux: `SDL_VIDEODRIVER=dummy uv run --no-editable --extra extract pytest -q`.

A quick test clip without video, network or GPU:

```sh
uv run --no-editable pitch-replay demo --offline --no-view -o build/demo
uv run --no-editable pitch-replay stats build/demo
```

### One command for all checks

```powershell
.\.venv\Scripts\python.exe tools/check.py          # lint, format, plans, lock file, tests
.\.venv\Scripts\python.exe tools/check.py --fix    # also repairs what Ruff can
```

GitHub runs the same checks for every push. Ruff formats the code and finds likely errors; its rules are in
`pyproject.toml`. Do not switch off a rule or add `# noqa` without a reason in the same line or plan.

### Test baseline

Windows development PC, 2026-12-17: **484 passed, 0 failed**, 7 deselected (before plan 004). A red test is a real problem.

Time limits are not part of the normal run. `pytest -m slow` runs them; use an idle PC. On the same day
4 of 5 failed: three `test_frame_time_budget` cases and
`test_summary_sixty_seconds_under_two_seconds`. The cause is not established and belongs to plan 002.

Run the suite before you start and compare afterwards. Any failure is yours until you have shown
otherwise. Never weaken, skip or delete a test to make it pass. Update this section when it changes.

`tests/test_project_docs.py` checks the index, links, plans and log numbers. Its messages say what to do.

## Plan or small fix?

A **small fix** needs no plan, no worktree and no reviewer. All of these must be true:

- It changes at most two source files plus their tests, or only documentation.
- It does not change the saved data format, the meaning of a statistic, a command or a dependency.
- No other agent is working on the same files.

It still needs a test for changed behaviour, a run of the related tests, and rule 1. If it grows
beyond these limits, stop and write a plan. Everything else needs a plan.

## One worktree per plan

Never work on a plan in the main folder, because other agents use it too. Each plan gets its own
branch and folder next to the repository:

```powershell
git worktree add ..\pitch-replay-worktrees\014-reliable-checks -b plan/014-reliable-checks
cd ..\pitch-replay-worktrees\014-reliable-checks
uv venv --python 3.12
uv pip install --python .\.venv\Scripts\python.exe -e ".[dev,extract]"
```

- Give `uv pip` the worktree's Python explicitly. If the shell has `VIRTUAL_ENV` set, a plain `uv pip install`
  changes the main folder's environment instead (M-009).
- The new folder contains **only committed files**. If the main folder has uncommitted changes that
  your plan needs, stop and ask the user to commit them first.
- Ignored files such as footage, weights and `build/` are missing there. Use their full path in the
  main folder, read-only. Use the `.venv` of your own worktree.
- You may commit on your own `plan/...` branch. Merging, pushing, and committing on any other branch
  need the user's approval.
- Two agents may have used the same new number for a plan, decision or mistake. Before asking for the
  merge, compare with the target branch and renumber **your** entry.
- After the merge, remove the folder with `git worktree remove PATH`. Never use `--force`: it would
  delete unsaved work.

## Workflow

1. Open the plan you were given in `plans/open/`. If there is none, copy
   [plans/000-template.md](plans/000-template.md) to the next free number first.
2. Create the worktree. Note the base commit: `git rev-parse HEAD`.
3. Fill in the plan's section "Check this plan first" before changing any code. If an older plan has no
   such section, copy it from the template. Stop and ask if the goal, a definition or an acceptance
   check would have to change.
4. Run the tests and note the result.
5. Set the plan's status to `in progress`. It is stored only in the plan, not in INDEX.md.
6. Do one step at a time. Write a failing test, see it fail for the expected reason, write
   the smallest code that passes, then run the related test file.
7. Record decisions and mistakes while you work (rule 1).
8. If reality differs from the plan, do not improvise silently. For a small difference,
   record it in the plan. If a "Stop and ask" condition applies, stop.
9. Fill in the outcomes section, then have the work reviewed (next section).
10. Go through the definition of done.

Never revert, overwrite, stage or reformat changes you did not make. Do not add dependencies
without asking.

## Review before "done"

Every plan is reviewed by an agent that did not write the code. The user has approved starting this
agent; do not ask again.

1. Start the subagent `plan-reviewer`, defined in `.claude/agents/plan-reviewer.md`. It uses Haiku.
   Send only this: `Review plans/open/NNN-name.md against base commit HASH.` Do not add explanations or
   your own opinion, because they would influence the result. Only if your session was not started in the
   worktree, add: `The worktree is PATH. Work only there.`
2. Use the model `sonnet` for this call instead if the plan changes `tracking.py`, `stats.py`,
   `zones.py`, `events.py` or `extract/`. Errors there produce wrong numbers that look right.
3. Check each finding in the code yourself. The reviewer can be wrong. Fix real problems. For each
   finding you reject, write the reason in the plan.
4. After fixing a blocking finding, start a **new** review. After two rounds with blocking findings,
   stop and show the open points to the user.
5. Write in the plan: `- Review:` with model, verdict, number of rounds and rejected findings.

Never run the `slow` tests (`-m slow`) during a review or before a commit or push. They take too long and
only the user runs them (decision D-011).

If the subagent is not available in your tool, do not replace it with your own review. Leave the
status at `in progress` and tell the user that the review is missing.

A passed review does not replace the user's look at pictures, video or statistics from real matches.

## Definition of done

- [ ] The section "Check this plan first" was filled in before the work started.
- [ ] Every acceptance check in the plan was run, and its real result is in the plan.
- [ ] `tools/check.py` ends with "All checks passed."
- [ ] User-facing documentation matches the behaviour: README.md, `docs/`.
- [ ] The independent review has the verdict PASS and is recorded in the plan.
- [ ] The plan's outcomes section is filled in and its status is `done`.
- [ ] Every acceptance check is ticked, and the plan file was moved with `git mv` from `plans/open/` to
      `plans/done/`. Until then it stays in `plans/open/`. Its link in INDEX.md is updated.
- [ ] INDEX.md, docs/decisions.md and docs/mistakes.md are up to date.
- [ ] The final message says what works, what does not, and what was not tested.

## Data rules that must never be broken

The full contract is [docs/tracking-format.md](docs/tracking-format.md).

- Coordinates are metres from the centre spot. +x is right. **+y is down the screen**, the
  near touchline. The default pitch is 105 x 68.
- Use only rows with `observed == True` in frames where `clip.usable(frame)` is true.
  `stats._usable_rows(clip)` does both.
- Unknown is not zero. Use `None` for one value, `NaN` in a series and `null` in JSON.
- `attack_directions(clip)` can return `None`. Anything that depends on direction is then unknown.
- `clip.visible_polygon(frame)` can return `None`: the camera coverage is unknown. Broadcast
  cameras show only part of the pitch, so "no player seen" does not mean "no player there".
- Treat a `Clip` as immutable. Build a new one after changing rows.
- Never connect movement or events across an unusable span or a camera cut.
- A `track_id` is a visible fragment, **not a player**. A 27-second test clip contained 73
  team tracks. Never present per-track numbers as a player's match total.
- The ball has no height. The mapping assumes it is on the ground, so the position of a ball
  in the air is wrong. Do not derive headers or pass height from it.

## Code rules

- The base package (`src/pitch_replay/*.py`) must work without the `extract` extra. Import
  OpenCV, torch and similar packages only in `extract/`, or inside the function needing them.
- Statistics use numpy and pandas only. Drawing belongs in `renderer.py`.
- Think in full matches: 90 minutes at 30 fps is 162,000 frames and about 3 million
  detections. Never filter a whole table once per frame; group it once before the loop.
- Write files to a temporary path, then replace. On Windows an open file can be neither
  renamed nor reopened; use the existing `_replacing` helper in `extract/pipeline.py`.
- Pass `encoding="utf-8"` when reading or writing text.
- Change only what the plan needs. No unrelated refactoring.

## Licence and privacy rules

- GPL and AGPL Python dependencies are allowed (decision D-006), with these conditions:
  - Ask the user before adding any dependency, as always.
  - Declare it in an optional extra, never in the base `dependencies`, so the viewer stays usable
    without it.
  - Add its licence to `docs/dependencies.md` in the same change.
  - Say in your final message that distributing the program with it, or offering it over a
    network (AGPL), brings additional obligations.
- `ultralytics` (AGPL-3.0) may be declared under these conditions. It is not declared today.
- Check the licences of code, model weights and training data separately.
- Never commit footage, frames, model weights or data derived from them. Local experiments go
  into the ignored `build/` folder.
- Never store or print stream keys or passphrases from stream URLs.
