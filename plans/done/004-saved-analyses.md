# 004: Saved analyses

- Status: done
- Depends on: none
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

The user can save the statistics of a match, list saved analyses, open them later and run them again
with different settings, all without the video.

## Not included

- A database or web interface.
- New statistics. Later plans add them through this module.

## Background

- `save_clip` and `load_clip` already save the tracking data.
- `stats FOLDER` calculates `stats.summary(clip)` every time and only prints the JSON.
- `_publish_artifacts` in `extract/pipeline.py` replaces four named files only, so an additional
  subfolder survives a new extraction. Its contents may then be outdated.

## Files

- Change: `src/pitch_replay/cli.py`, `README.md`, `docs/tracking-format.md`, `tests/test_cli.py`.
- Create: `src/pitch_replay/analysis.py`, `tests/test_analysis.py`.
- Leave alone: everything in `extract/`, `renderer.py`.

## Definitions

```
CLIP_FOLDER/analyses/20261217-203000-first-try/
  analysis.json
  events.parquet
```

- The folder name is UTC time plus a cleaned label: lower case, only `a-z0-9-`, at most 40
  characters. If the folder exists, add `-2`, `-3` and so on. Never overwrite an analysis.
- `analysis.json` has `analysis_version: 1`, `package_version`, `created_at`, `label`,
  `clip_fingerprint`, `parameters` and `results`. Unknown values are `null`, never `NaN`.
- `events.parquet` has the columns `event_id` (int32), `type` (string), `team` (string, nullable),
  `start_frame`, `end_frame` (int32), `x_start`, `y_start`, `x_end`, `y_end` (float32, nullable),
  `outcome` (string, nullable), `source` (`auto` or `manual`) and `confidence` (float32, nullable).
  Zero rows are valid and keep all columns.
- `clip_fingerprint` is the SHA-256 of the bytes of `match.json`, `frames.parquet` and, if present,
  `view.parquet`, including each file name. An analysis is **outdated** if it differs.

## Check this plan first

Do this before changing any code, and write the result here.

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met. (Depends on: none.)
- [x] The files and functions named in this plan exist and work as described in "Background". `save_clip`/`load_clip`
      exist; `stats` prints `summary(clip)` as JSON; `_publish_artifacts` replaces `match.json`, `frames.parquet`,
      `boxes.parquet`, `view.parquet` only, so `analyses/` survives a new extraction.
- [x] No other agent is changing the same files. Open worktrees: 010 (research docs) and 011 (detection, `extract/`).
      None touches `cli.py` or the new modules. Plans 017 to 022 also edit `cli.py`; they are not started.
- [x] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17, base commit 950afe038cacb0d2163c4a9c37fd5de655854e9e
- Corrections made to this plan: none to goal, definitions or checks. Test baseline in the worktree before any change:
  484 passed, 7 deselected (AGENTS.md still says 377; stale, fixed in this change).

## Steps

1. In `analysis.py` add `EVENT_COLUMNS`, `empty_events()`, `validate_events(df, meta)` and
   `clip_fingerprint(folder)`. Raise `AnalysisFormatError(ValueError)` on invalid data.
2. Add a dataclass `Analysis` and `run_analysis(clip, parameters=None, label="")`. For now
   `results` is `{"summary": stats.summary(clip)}` and the events are empty. Parameters start as
   an empty dictionary; reject unknown names. Later plans add one entry per statistic here.
3. Add `save_analysis(analysis, clip_folder)`, `load_analysis(folder)` and
   `list_analyses(clip_folder)`. Write into a temporary sibling folder, then rename. Tests: round
   trip; `None` stays `null`; two saves in one second make two folders; a failed write leaves no
   partial analysis; an unknown `analysis_version` is rejected.
4. Add commands:
   - `analyse FOLDER [--label TEXT]` calculates, saves and prints the new path.
   - `analyses FOLDER` lists date, label, package version and whether it is outdated.
   - `analyses FOLDER --show NAME` prints `analysis.json`. Reject names containing a path.
   - `analyse FOLDER --again NAME` calculates again with the saved parameters, as a new analysis.
5. Keep `stats FOLDER` and its output unchanged.
6. Document commands and format.

## Acceptance checks

- [x] `pytest -q tests/test_analysis.py tests/test_cli.py` passes. Result: 93 passed after the reviews. Whole `tools/check.py`: 561 passed, "All checks passed."
- [x] On `build/demo`: `analyse`, `analyses` and `--show` work without the extract extra. Run with `cv2`, `torch`,
      `rfdetr`, `supervision`, `ultralytics` made unimportable: exit 0, listed as `current`, `--show` prints the JSON.
- [x] Rename the source video of a clip: `analyse` still works. Copy of `build/tracking` with `source_video` set to a
      real file, analysed, file renamed, analysed again: exit 0 both times, both `current`.
- [x] Change the clip: the older analysis is listed as outdated. After `periods` on that copy both older analyses were
      `outdated`; `--again` made a third that was `current`; the two old folders were kept.

## Stop and ask the user if

- A file in an existing clip folder would have to be changed or deleted.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / 2026-12-17 (worktree `..\pitch-replay-worktrees\004-saved-analyses`, branch `plan/004-saved-analyses`, base 950afe0).
- What was built: `analysis.py` (`EVENT_COLUMNS`, `empty_events`, `validate_events`, `clip_fingerprint`, `Analysis`,
  `run_analysis`, `save_analysis`, `load_analysis`, `list_analyses`, `safe_analysis_path`, `AnalysisFormatError`);
  commands `analyse [--label] [--again NAME]` and `analyses [--show NAME]`; `stats` is untouched. 56 tests in
  `tests/test_analysis.py`, 20 new CLI tests. README, `docs/tracking-format.md`, INDEX.md updated.
- Differences from the plan, and why: (1) `list_analyses` returns `AnalysisEntry` objects (name, analysis or error, outdated),
  so one broken folder is shown instead of stopping the list. (2) `safe_analysis_path` was added for the name check.
  (3) `save_analysis` reads only `n_frames` from `match.json` to check events, not the whole clip. (4) `rename` retries on
  Windows `PermissionError`. (5) A NaN or infinite number in `results` is saved as `null`.
  (6) `analyses` on a folder without `match.json` fails with exit 2. (7) AGENTS.md test baseline corrected from 377 to 484. `label` is stored as typed (trimmed);
  only the folder name is cleaned. `--again` keeps the saved label unless `--label` is given.
- Real results of the acceptance checks: see the ticked list above; all four were run for real.
- Decisions added to docs/decisions.md: D-023 (first numbered D-022; renumbered at the merge, because plan 019/023 took D-022 on main).
- Mistakes added to docs/mistakes.md: M-012, M-013, M-014 (open, found by the review; not in this plan's scope).
- INDEX.md updated: yes (`analysis.py` under base package modules; the plan link moves when it is done).
- Left open: One full CLI test run failed once with an empty output and could not be reproduced in 60+ reruns (M-013);
  the retry is a precaution, not a proven fix. `analyse` needs a clip folder, not a clip held only in memory. The
  events table is always empty until later plans fill it.
- Review: `plan-reviewer` (Haiku; the plan does not touch the files that need Sonnet), 2 rounds, verdict
  CHANGES NEEDED both times, so no PASS. The user then accepted the open points (2026-12-17): M-013 stays an open, accepted risk; the fixes after round 2 need no third review; M-014 goes to plan 006; merge approved.
  Round 1 (2 blocking, fixed): M-013 said "fixed" for an unexplained failure (now open); a NaN in results raised
  instead of becoming `null` (now `null`). Smaller findings fixed: events validated on load, missing
  `events.parquet`, `analyses` on a non-clip folder, test counts, view-fingerprint test, import test, retry test.
  Round 2 (2 blocking): (1) the fingerprint also hashed the file size, which the plan's definition does not say. Fixed:
  the size is removed. (2) The unexplained one-off test failure (M-013) is unresolved: the user accepted it as an open risk.
  Round 2 smaller findings fixed after the review, without a third review: `null` text values and a boolean version are
  rejected on load; `list_analyses` events limitation documented. Not changed: M-014 (possession 0.0, `stats.py`
  out of scope); POSIX rename onto an empty folder (an unlikely race).
