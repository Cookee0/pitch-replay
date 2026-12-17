# 020: Live analysis in blocks

- Status: not started
- Depends on: 006, 017, 018, 019. Plan 023 is optional; without `bars.json` home stays provisional (D-022).
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

While a stream is recorded, a second process analyses each finished block and keeps the match totals up to
date: possession, passes, passes per minute and how much of the match could be measured. The numbers
are at most 60 seconds old. The process can be stopped and started again without losing anything.

## Not included

- The window that shows the numbers and the options of `live`. That is plan 022.
- Pass accuracy (plan 021). It joins automatically once its event type exists, see step 6.
- Zones, runs and other statistics that need the attacking direction. They can follow the same way later.
- Replacing `live-finish`. The analysis after the match stays the more accurate one.

## Background

- `run_extract` in `extract/pipeline.py` always processes a whole video and contains several stages as
  inner functions (`positions`, `teams`, assembling the rows).
- Plan 018 supplies `LiveStore.ready_blocks`, plan 017 `map_block`, plan 019 `learn_kits` and
  `roles_from_kits`, plan 006 `ball_control`, `detect_passes` and `EventConfig`.
- Tracks break at block edges. That is acceptable: tracks last 2.2 s in the median anyway (D-002), and plan
  006 does not count a change of track at the same spot as a pass.
- If `<output>/live/bars.json` exists (plan 023), `orient_kits` (plan 019) is applied when the kits are
  learned, and `state.json` stores `home_confirmed`. `totals.json` gets the key `home_confirmed`.
- The recorder must not share a process with the analysis: both need the CPU, and the recorder must keep
  emptying FFmpeg's pipe.

## Files

- Change: `extract/pipeline.py` (only moving inner functions out), `extract/shots.py`, `cli.py`,
  `README.md`.
- Create: `src/pitch_replay/extract/live_analysis.py`, `src/pitch_replay/live_totals.py`,
  `tests/extract/test_live_analysis.py`, `tests/test_live_totals.py`.
- Leave alone: `extract/live.py`, `stats.py`, `events.py`.

## Definitions

Files, all inside `<output>/live/analysis/`, all written to a temporary path and replaced:

```
state.json                     kits, finished blocks, code version
part-001/block-00001.parquet   cleaned rows in metres, frame = stream index of the part
part-001/block-00001.json      usable frame spans, cut at start yes/no, colours per track, timings
part-001/events.parquet        final events, format of plan 004
totals.json                    what the scoreboard shows
marks.json                     written only by the scoreboard (plan 022), read here
```

- **Window**: the last 10 s of earlier rows plus the new block, built as a normal `Clip`. Events are
  calculated on the window.
- **Final limit**: 5 s before the end of the newest block, or its end if the part has ended. Only events
  with `end_frame` after the previous limit and up to the new one are added. So each event counts once.
- **Block edge**: if there is no camera cut between the last frame of one block and the first of the
  next, their usable spans are joined. Otherwise they stay separate. Nothing is ever connected across a
  cut, an unusable span or two parts.
- **Marks**: kick-off, half-time, start of the second half and full time, each as part and frame. Without a
  kick-off mark, counting starts with the stream, and `totals.json` says so in `counting_from`.
- **Measured share**: usable frames divided by all frames inside the counted periods.
- **Possession**: time in control of one team divided by time in control of either. `null` if unknown.
- **Passes per minute**: passes divided by measured minutes, not by played minutes.
- Totals are **never** scaled up for unmeasured time.
- **Age**: current time minus the time when the newest counted frame was received.

`totals.json`: `version`, `updated_at`, `counting_from`, `newest_frame_at`, `blocks_waiting`,
`measured_share`, `teams_known`, `kit_colours`, and for `match` and `last_10_min`, per team: `possession`,
`passes`, `passes_per_min`. Unknown values are `null`.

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

1. Move the projection and the row assembly of `run_extract` into module functions. No result changes.
2. Extract the comparison of two neighbouring frames from `find_segments` into `is_cut(previous, current)`,
   so the block edge uses the same rule. No result changes.
3. Write `analyse_block(reader, offset, detections, previous, point_detector, kits, home_side)`. Order:
   shots, people tracks, `map_block`, projection, colours, roles, stitching, clean-up, ball. Detections
   are used as saved; nothing is detected again. Test with fakes: frame numbers are stream indices.
4. Learn the kits when there is enough evidence (plan 019), then give roles to the earlier blocks from
   their saved colours and calculate their events again. Test: passes from before that moment are counted.
   `home_side` comes from the average positions of both teams since the last mark.
5. Build the window and add the final events. Tests: a pass across a block edge counts once; the same
   across a cut counts zero times; a block without usable frames; a reconnect.
6. Write `live_totals.py` in the base package, with numpy and pandas only. It calculates `totals.json`
   from saved rows, events and marks. Changing a mark or swapping the teams therefore needs no new video
   analysis. Keep cumulative sums per block; do not read the whole match again for each block.
7. Write the loop and the command `pitch-replay live-analyse FOLDER --point-weights FILE`. It waits for
   ready blocks, processes them in order, and ends when the session has ended and no block is left. A
   block that fails is recorded with its error as unmeasured, and the loop continues. When behind, it
   never skips blocks; it reports `blocks_waiting`. It deletes a block file only after its results are
   saved.
8. Restart test: kill the process in the middle of a block, start it again, and compare `totals.json` with
   an undisturbed run. It must be identical except for times.
9. Compare with the analysis after the match: the demo clip streamed by `tools/stream_file.py` against
   `extract` of the same file with the same detections. Write both results here.

## Acceptance checks

- [ ] `pytest -q tests/extract/test_live_analysis.py tests/test_live_totals.py` passes.
- [ ] `live_totals.py` works without the extract extra.
- [ ] Results of `extract` on the demo clip are unchanged by steps 1 and 2.
- [ ] Step 9: measured share differs by at most 5 percentage points, possession by at most 3, and the
      number of passes by at most 10% or 2 passes, whichever is larger.
- [ ] With a live stream and detection on the same PC: median time per block of at most 12 s, age of at
      most 60 s in 95% of all samples, and fewer than 1% dropped frames.
- [ ] A 45-minute recording was streamed: `blocks_waiting` does not grow over time, and the memory use at
      minute 10 and minute 45 is written here.

## Stop and ask the user if

- The time per block is above 20 s in the median: the analysis would fall behind without end.
- Plan 006 did not reach its accuracy limit. Live numbers cannot be better than the method itself.
- No recording of at least 45 minutes is available.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished:
- What was built:
- Differences from the plan, and why:
- Real results of the acceptance checks:
- Review:
- Decisions added to docs/decisions.md:
- Mistakes added to docs/mistakes.md:
- INDEX.md updated:
- Left open:
