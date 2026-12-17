# How AI agents develop in this project

Read this file completely before changing anything. Then read [INDEX.md](INDEX.md),
[docs/decisions.md](docs/decisions.md) and [docs/mistakes.md](docs/mistakes.md).

## Rule 1: three files must ALWAYS be up to date

This is mandatory, not optional clean-up. Work is not finished while any of these is stale.

- **[INDEX.md](INDEX.md)**: update it in the same change whenever you add, move, rename
  or delete a document, folder, module or plan, or change a plan's status.
- **[docs/decisions.md](docs/decisions.md)**: add an entry as soon as a decision is made
  that a later developer could question or undo. Do not wait until the end.
- **[docs/mistakes.md](docs/mistakes.md)**: add an entry as soon as you understand a mistake
  (wrong assumption, broken approach, bug you introduced, misleading test).

If you notice that one of them is already wrong, correct it now, even if you did not cause it.
If you had nothing to record, say so in your final message.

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

### Known failing tests

Baseline on the Windows development PC, 2026-12-17, with other work in progress in the
tree: 356 passed, 7 failed. Do not "fix" these by weakening the tests.

- Two fail on Windows because they run a `#!/bin/sh` script as a fake FFmpeg:
  `test_ffmpeg_failure_has_stderr_and_no_partial_file` and
  `test_ffmpeg_override_uses_x264_without_licence_probe`, both in `tests/test_export.py`.
- Five miss a time limit: three `test_frame_time_budget` cases in `tests/test_renderer.py`,
  `test_summary_sixty_seconds_under_two_seconds` in `tests/test_stats.py`, and
  `test_position_series_summary_and_budget` in `tests/test_position_stats.py`. The last one
  passed on a second run, so timing varies. The cause is not yet established; see plan 002.

Run the suite before you start and compare afterwards. Any additional failure is yours.
Update this list when the baseline changes.

## Workflow

1. Open the plan you were given in `plans/`. If there is none, copy
   [plans/000-template.md](plans/000-template.md) to the next free number first.
2. Check that the plans it depends on have the status `done`.
3. Run `git status`. Other agents may be working here. Never revert, overwrite, stage or
   reformat changes you did not make. If the files you need are being changed, stop and ask.
4. Run the tests and note the result.
5. Set the plan's status to `in progress`, in the plan and in INDEX.md.
6. Do one step at a time. Write a failing test, see it fail for the expected reason, write
   the smallest code that passes, then run the related test file.
7. Record decisions and mistakes while you work (rule 1).
8. If reality differs from the plan, do not improvise silently. For a small difference,
   record it in the plan. If a "Stop and ask" condition applies, stop.
9. Go through the definition of done.

Commit or push only when the user asks. Do not add dependencies without asking.

## Definition of done

- [ ] Every acceptance check in the plan was run, and its real result is in the plan.
- [ ] The whole test suite shows no new failures.
- [ ] User-facing documentation matches the behaviour: README.md, `docs/`.
- [ ] The plan's outcomes section is filled in and its status is `done`.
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

- No imported Python dependency under GPL or AGPL, including optional ones. Never add
  `ultralytics` to `pyproject.toml` or `uv.lock`; it is a user-installed opt-in.
- Check the licences of code, model weights and training data separately.
- Never commit footage, frames, model weights or data derived from them. Local experiments go
  into the ignored `build/` folder.
- Never store or print stream keys or passphrases from stream URLs.
