# Project index

The map of this repository for AI agents and new developers.

> **This file must always be up to date.** Update it in the same change whenever you add,
> move, rename or delete a document, folder, module or plan, or change a plan's status.

## Read first, in this order

1. [AGENTS.md](AGENTS.md): how to develop here. Mandatory.
2. [docs/decisions.md](docs/decisions.md): what was decided and why. **Must always be up to date.**
3. [docs/mistakes.md](docs/mistakes.md): what went wrong before. **Must always be up to date.**
4. The plan you are working on, in [plans/](plans/).

## Documents

- [README.md](README.md): features, commands, viewer keys and limits, for users.
- [CONTRIBUTING.md](CONTRIBUTING.md): contribution, test and licence rules.
- [ROADMAP.md](ROADMAP.md): long-term ideas. Concrete work is in `plans/`.
- [docs/tracking-format.md](docs/tracking-format.md): the saved data format. Read before
  touching `tracking.py` or any statistic.
- [docs/extract.md](docs/extract.md): calibration and video extraction. Read before touching `extract/`.
- [docs/extending.md](docs/extending.md): examples for new detectors, mappers, statistics and drawing.
- [docs/dependencies.md](docs/dependencies.md): dependency licences. Read before adding a package.
- [CLAUDE.md](CLAUDE.md): loads AGENTS.md in Claude Code. Put rules in AGENTS.md, not there.

## Plans

Status values: `not started`, `in progress`, `blocked`, `done`. Numbers have three digits and
are never reused. New plans start from [plans/000-template.md](plans/000-template.md).

| Plan | Status | Depends on |
| --- | --- | --- |
| [001 Live session safety](plans/001-live-session-safety.md) | in progress | live streaming work finished |
| [002 Full-match performance](plans/002-full-match-performance.md) | not started | 001, 011 |
| [003 Match periods](plans/003-match-periods.md) | not started | team colour work finished |
| [004 Saved analyses](plans/004-saved-analyses.md) | not started | none |
| [005 Zones and attack lanes](plans/005-zones-and-attack-lanes.md) | not started | 003, 004 |
| [006 Possession and passes](plans/006-possession-and-passes.md) | not started | 003, 004, 005 |
| [007 Forward runs and transitions](plans/007-forward-runs.md) | not started | 006 |
| [008 Event tagging](plans/008-event-tagging.md) | not started | 004 |
| [009 Stats display](plans/009-stats-display.md) | not started | 005, 006, 007, 008 |
| [010 Event model research](plans/010-event-model-research.md) | not started | none |
| [011 Faster detection](plans/011-faster-detection.md) | not started | none |
| [012 Automatic pitch calibration](plans/012-automatic-pitch-calibration.md) | not started | none |
| [013 Ultralytics fallback](plans/013-ultralytics-fallback.md) | blocked | 012 fails its gate, and the user confirms |
| [014 Reliable tests and checks](plans/014-reliable-checks.md) | not started | none; do this first |
| [015 Reference set](plans/015-reference-set.md) | not started | 014 |

## Folders

- `src/pitch_replay/`: the base package. Works without video libraries.
- `src/pitch_replay/extract/`: video to tracking data. Needs the `extract` extra.
- `tests/`: tests for the base package. `tests/extract/`: tests for extraction.
- `docs/`: documentation. `docs/images/`: README pictures.
- `plans/`: numbered implementation plans.
- `.claude/agents/`: subagents for Claude Code. `plan-reviewer.md` reviews every finished plan.
- `build/`: ignored local outputs and experiments. May be missing.
- `demo-video/`: local demo footage. MP4 files are ignored; never commit footage.

## Base package modules

- `cli.py`: all commands and their options.
- `tracking.py`: `Clip`, `MatchMeta`, `Segment`; validation, saving and loading.
- `stats.py`: possession, passes, speed, sprints, shape, defensive lines, space control.
- `renderer.py`: draws a frame, including the HUD. Shared by viewer and export.
- `viewer.py`: the window and keyboard controls. `playback.py`: play, pause, seek, speed.
- `export.py`: MP4 export, including side-by-side with the footage.
- `importers.py`: open data through kloppy. `synthetic.py`: generated test clip.
- `colours.py`: readable display colours.

## Extraction modules

- `pipeline.py`: runs all stages, caches them and publishes the result.
- `live.py`: receives a stream and detects while it arrives.
- `video.py`: frame reader. `shots.py`: camera cuts. `detect.py`: people and ball detection.
- `track.py`: tracking. `cleanup.py`: stitching and smoothing. `ball.py`: ball path.
- `teams.py`: kit colours and roles.
- `calibration.py`, `calibrate_ui.py`: assisted pitch calibration.
- `auto_pitch.py`: pitch mapping with a user-supplied model.
- `homography.py`, `pitch_model.py`: geometry and pitch landmarks.
- `annotate.py`: boxes on footage. `device.py`: CPU or GPU choice.

## Saved clip folder

- `match.json`, `frames.parquet`: the required tracking data.
- `view.parquet`: visible pitch area. `boxes.parquet`: boxes in the footage. Both optional.
- `.cache/`: extraction stage caches and `report.json`.
