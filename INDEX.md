# Project index

The map of this repository for AI agents and new developers.

> **This file must always be up to date.** Update it in the same change whenever you add,
> move, rename or delete a document, folder, module or plan. A plan's status does not belong here.

## Read first, in this order

1. [AGENTS.md](AGENTS.md): how to develop here. Mandatory.
2. [docs/decisions.md](docs/decisions.md): what was decided and why. **Must always be up to date.**
3. [docs/mistakes.md](docs/mistakes.md): what went wrong before. **Must always be up to date.**
4. The plan you are working on, in `plans/open/`.

## Documents

- [README.md](README.md): features, commands, viewer keys and limits, for users.
- [CONTRIBUTING.md](CONTRIBUTING.md): contribution, test and licence rules.
- [ROADMAP.md](ROADMAP.md): long-term ideas. Concrete work is in `plans/open/`.
- [docs/tracking-format.md](docs/tracking-format.md): the saved data format. Read before
  touching `tracking.py` or any statistic.
- [docs/extract.md](docs/extract.md): calibration and video extraction. Read before touching `extract/`.
- [docs/extending.md](docs/extending.md): examples for new detectors, mappers, statistics and drawing.
- [docs/dependencies.md](docs/dependencies.md): dependency licences. Read before adding a package.
- [docs/event-model-research.md](docs/event-model-research.md): research on models that find tackles, headers, shots
  and crosses in video (plan 010). Reported results are kept apart from measured ones.
- [CLAUDE.md](CLAUDE.md): loads AGENTS.md in Claude Code. Put rules in AGENTS.md, not there.

## Plans

Status and dependencies are stored **only in the plans**. List them with `python tools/plans.py`.
Numbers have three digits and are never reused. New plans start from
[plans/000-template.md](plans/000-template.md). Open plans are in `plans/open/`. A plan moves to
`plans/done/` only when its status is `done` and every acceptance check is ticked; then change its
link below. `python tools/plans.py` fails if a plan is in the wrong folder.

- [001 Live session safety](plans/done/001-live-session-safety.md)
- [002 Full-match performance](plans/open/002-full-match-performance.md)
- [003 Match periods](plans/done/003-match-periods.md)
- [004 Saved analyses](plans/done/004-saved-analyses.md)
- [005 Zones and attack lanes](plans/open/005-zones-and-attack-lanes.md)
- [006 Possession and passes](plans/open/006-possession-and-passes.md)
- [007 Forward runs and transitions](plans/open/007-forward-runs.md)
- [008 Event tagging](plans/open/008-event-tagging.md)
- [009 Stats display](plans/open/009-stats-display.md)
- [010 Event model research](plans/open/010-event-model-research.md)
- [011 Faster detection](plans/done/011-faster-detection.md)
- [012 Automatic pitch calibration](plans/open/012-automatic-pitch-calibration.md)
- [013 Ultralytics fallback](plans/open/013-ultralytics-fallback.md)
- [014 Reliable tests and checks](plans/done/014-reliable-checks.md)
- [015 Reference set](plans/open/015-reference-set.md)
- [016 CI pipeline](plans/done/016-ci-pipeline.md)
- [017 Live pitch mapping](plans/open/017-live-pitch-mapping.md)
- [018 Live blocks](plans/open/018-live-blocks.md)
- [019 Fixed team colours](plans/done/019-fixed-team-colours.md)
- [020 Live block analysis](plans/open/020-live-block-analysis.md)
- [021 Pass accuracy](plans/open/021-pass-accuracy.md)
- [022 Live scoreboard](plans/open/022-live-scoreboard.md)
- [023 Pick the scoreboard colours](plans/open/023-pick-scoreboard-colours.md)

## Folders

- `src/pitch_replay/`: the base package. Works without video libraries.
- `src/pitch_replay/extract/`: video to tracking data. Needs the `extract` extra.
- `tests/`: tests for the base package. `tests/extract/`: tests for extraction.
- `docs/`: documentation. `docs/images/`: README pictures.
- `plans/`: `open/` has unfinished plans, `done/` finished ones, `000-template.md` is the template.
- `tools/`: helper scripts for development. `plans.py` lists all plans with status and dependencies.
  `check.py` runs the same checks as GitHub; use it before every review.
  `bench_detect.py` measures detector speed and checks that the results stay the same (plan 011).
- `.github/workflows/`: `tests.yml` checks lint, formatting, plans, lock file and all tests on GitHub.
- `.claude/agents/`: subagents for Claude Code. `plan-reviewer.md` reviews every finished plan.
- `build/`: ignored local outputs and experiments. May be missing.
- `demo-video/`: local demo footage. MP4 files are ignored; never commit footage.

## Base package modules

- `cli.py`: all commands and their options.
- `tracking.py`: `Clip`, `MatchMeta`, `Segment`; validation, saving and loading.
- `analysis.py`: saved analyses (`analyses/` folders next to a clip), events table, clip fingerprint.
- `stats.py`: possession, passes, speed, sprints, shape, defensive lines, space control.
- `renderer.py`: draws a frame, including the HUD. Shared by viewer and export.
- `viewer.py`: the window and keyboard controls. `playback.py`: play, pause, seek, speed.
- `export.py`: MP4 export, including side-by-side with the footage.
- `importers.py`: open data through kloppy. `synthetic.py`: generated test clip.
- `colours.py`: readable display colours.

## Extraction modules

- `pipeline.py`: runs all stages, caches them and publishes the result.
- `live.py`: receives a stream, detects while it arrives, and analyses a saved session (`live-finish`).
  `live_store.py`: the session folder with its parts and saved detection chunks.
- `video.py`: frame reader. `shots.py`: camera cuts. `detect.py`: people and ball detection.
- `track.py`: tracking. `cleanup.py`: stitching and smoothing. `ball.py`: ball path.
- `teams.py`: kit colours and roles; fixed kits for short blocks (`learn_kits`, `roles_from_kits`, `orient_kits`).
- `calibration.py`, `calibrate_ui.py`: assisted pitch calibration.
- `auto_pitch.py`: pitch mapping with a user-supplied model.
- `homography.py`, `pitch_model.py`: geometry and pitch landmarks.
- `annotate.py`: boxes on footage. `device.py`: CPU or GPU choice.

## Saved clip folder

- `match.json`, `frames.parquet`: the required tracking data.
- `view.parquet`: visible pitch area. `boxes.parquet`: boxes in the footage. Both optional.
- `.cache/`: extraction stage caches and `report.json`.
