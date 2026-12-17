# 004: Saved analyses

- Status: not started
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

- [ ] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [ ] The files and functions named in this plan exist and work as described in "Background".
- [ ] No other agent is changing the same files.
- [ ] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit:
- Corrections made to this plan:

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

- [ ] `pytest -q tests/test_analysis.py tests/test_cli.py` passes.
- [ ] On `build/demo`: `analyse`, `analyses` and `--show` work without the extract extra.
- [ ] Rename the source video of a clip: `analyse` still works.
- [ ] Change the clip: the older analysis is listed as outdated.

## Stop and ask the user if

- A file in an existing clip folder would have to be changed or deleted.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished:
- What was built:
- Differences from the plan, and why:
- Real results of the acceptance checks:
- Decisions added to docs/decisions.md:
- Mistakes added to docs/mistakes.md:
- INDEX.md updated:
- Left open:
