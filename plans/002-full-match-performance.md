# 002: Full-match performance

- Status: not started
- Depends on: 001
- Before starting: read [AGENTS.md](../AGENTS.md), [decisions](../docs/decisions.md) and
  [mistakes](../docs/mistakes.md).

## Goal

Detection keeps up with a live stream for a whole match, and a 90-minute clip can be extracted and
opened in an acceptable time. Every improvement is based on a measurement.

## Not included

- Training or bundling models.
- Changing results to gain speed, except for options the user chooses explicitly.

## Background

Measurements on the development PC (RTX 2080, 8 GB), 2026-12-17:

- An older extraction of 804 frames needed 105.8 s for detection, about 7.6 frames per second. It
  is **not known** whether it used the GPU.
- The ball-box loop in `write_artifacts` (`extract/pipeline.py`) filters all detections for each
  ball frame: 4.5 ms per lookup with 270,000 rows, growing with the table.
- `KeypointModelMapper.map_frames` runs the model on every single frame and copies the whole
  result list once per shot.
- `position_series` needed 2.05 s for 804 frames. `Renderer.__init__` calls it at start, so a match
  would take roughly 7 minutes to open.
- Three `test_frame_time_budget` cases took 212 to 572 ms per frame. The limit is 40 ms. The cause
  is unknown; other programs were running.

## Files

- Change: `extract/pipeline.py`, `extract/auto_pitch.py`, `stats.py`, `renderer.py`, and their tests.
- Create: `tools/bench_live.py`, `tools/bench_match.py`, `tests/test_match_scale.py`.
- Leave alone: `tracking.py` format, `extract/teams.py`, `extract/live_store.py`.

## Definitions

A **match-sized clip** has 162,000 frames (90 minutes at 30 fps) and 20 people per frame.

Targets:

- Live: for 10 minutes, fewer than 1% of wanted frames are dropped.
- Ball-box lookup for a whole match: under 60 seconds.
- Opening a match-sized clip in the viewer: under 60 seconds the first time.

## Steps

1. Write `tools/bench_live.py`. It feeds a local video at its real speed through `LiveSource` and
   `RFDetrDetector`, and prints device, received, detected, dropped, frames per second and GPU
   memory. Run it with strides 1, 2 and 3. **Write the numbers into this plan.** If the device is
   the CPU although a GPU exists, solve that first.
2. Choose the default `--detect-stride` from these numbers and add a decision entry. Check that
   the ball path is still usable: compare `ball_frames` in `report.json` between strides.
3. Write `tools/bench_match.py`. It creates a match-sized clip and times loading, `summary`,
   `position_series`, `cumulative_team_stats` and `Renderer(clip)`. Write the numbers here.
4. Ball boxes: before the loop, build one dictionary from frame to ball detections with a single
   `groupby`. Keep the output identical. Test: old and new results are equal on the synthetic
   broadcast, and 100,000 ball frames finish within the target.
5. Keypoint mapper: copy only the frames of the current shot. Test with a fake model that the
   result is unchanged for two shots.
6. Only if mapping is still too slow: add a `stride` option that runs the model on every Nth frame
   and interpolates the projected image points of `pitch_grid()` **within one shot**. Never
   interpolate across a cut or a failed frame. Default is 1.
7. `position_series`: profile first, then speed up the slowest part, probably `_control`. Results
   must equal the old ones to 1e-6.
8. Viewer start: profile `Renderer.__init__`. Calculate space control only when it is switched on,
   if that is the main cost. Replace per-row dictionaries if memory exceeds 4 GB.
9. Run the failing time-limit tests on an idle PC. Record the result. Profile `frame_image` if they
   still fail. Do not raise a limit without asking.

## Acceptance checks

- [ ] `tools/bench_live.py` meets the live target; its output is copied into this plan.
- [ ] `tools/bench_match.py` before and after numbers are in this plan and meet the targets.
- [ ] The full test suite shows no new failures.
- [ ] One real recording of at least 45 minutes was extracted, with peak memory noted.

## Stop and ask the user if

- The GPU cannot meet the live target with stride 3. Options to offer: lower resolution, a
  different detector, or analysing the recording afterwards.
- A speed-up would change any statistic.
- No long recording is available for the last check.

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
