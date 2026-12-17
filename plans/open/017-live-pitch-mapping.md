# 017: Pitch mapping fast enough for live blocks

- Status: not started
- Depends on: 011, 012
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

**This is the gate for live analysis** (decision D-021). If it fails, plans 020 and 022 cannot work.

## Goal

A 20-second piece of a broadcast gets its pitch mapping without any click, in at most 6 seconds, while
player detection of the running stream continues on the same GPU.

## Not included

- The block files and the live process. Those are plans 018 and 020.
- Another pitch model. If plan 012 fails, plan 013 must deliver an equivalent point detector first.
- Changing the accuracy limits in `extract/homography.py`.

## Background

- Plan 012 supplies `detect_points(images)` and `auto_calibrate(reader, every_s=1.0)`. The result is a
  `Calibration` that `KeyframeFlowMapper` in `extract/calibration.py` uses.
- `KeyframeFlowMapper.map_frames` calls `camera_motion` for every pair of neighbouring frames. Mapping
  the 804-frame demo clip took 31 s for 26.8 s of video: **slower than real time**.
- `camera_motion(previous, current, boxes)` depends only on its arguments. The pairs can therefore be
  calculated in parallel. OpenCV releases Python's global lock during its heavy calls.
- Detection uses the same RTX 2080 (8 GB). Plan 011 measured up to 31.7 frames/s; live needs 15 frames/s
  for every second frame of a 30 fps stream. The speed of the pitch model is **not known yet**.

## Files

- Change: `extract/calibration.py`, `extract/pitch_points.py` (from plan 012), and their tests.
- Create: `src/pitch_replay/extract/block_mapping.py`, `tests/extract/test_block_mapping.py`,
  `tools/bench_block.py`.
- Leave alone: `extract/homography.py`, `extract/detect.py`, `extract/live.py`.

## Definitions

- **Block**: 20 s of video, 600 frames at 30 fps. The constant `BLOCK_S = 20.0` belongs in
  `block_mapping.py`; plans 018 and 020 import it.
- **Mapping time**: wall time of `map_block`, including decoding, the pitch model and optical flow.
- **Load**: RF-DETR detecting 15 frames per second of 1080p video in another process on the same GPU.
- **Mapping difference**: as defined in plan 012.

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

1. Write `tools/bench_block.py VIDEO [--load]`. It cuts the video into blocks and prints, per block, the
   time for decoding, pitch points and optical flow, plus usable frames and GPU memory. With `--load` a
   second process detects at 15 frames per second and reports its dropped frames. Write the baseline here.
2. Add `map_block(reader, shots, boxes, point_detector, every_s=1.0) -> list[FrameMapping]`. It calls
   `auto_calibrate` and `KeyframeFlowMapper`. A block without any calibrated frame returns only unusable
   mappings; it must not raise `CalibrationError`. Test with a fake point detector: normal block, close-up
   only, and a cut in the middle.
3. Calculate `camera_motion` for the pairs of a shot in a `ThreadPoolExecutor` (start with 4 workers) and
   hold at most 2 x workers decoded frames. The resulting mappings must be **identical** to the old ones.
   Test: compare both on the synthetic broadcast.
4. Measure again. Stop here if the target is met.
5. Otherwise calculate the motion only between every second frame and interpolate the projected image
   points of the frame in between, within one shot only. Make it an option `flow_stride`, default 1, so
   `extract` does not change. Measure the mapping difference against `flow_stride=1`.
6. **Gate.** Write the numbers here. All must be true with `--load`, on the demo clip:
   - median mapping time of at most 6 s per block, and at most 10 s for the slowest;
   - the detector drops fewer than 1% of its frames;
   - GPU memory of both processes together is below 7 GB;
   - usable frames are at least 95% of those that plan 012 achieves on the whole clip;
   - the median mapping difference to plan 012's result is at most 0.3 m.

## Acceptance checks

- [ ] `pytest -q tests/extract/test_block_mapping.py tests/extract/test_calibration.py` passes.
- [ ] The gate numbers from step 6 are written here and meet every limit.
- [ ] `extract --calibration` on the demo clip gives the same `usable_frames` as before.

## Stop and ask the user if

- The gate fails. Options to offer: calibrate fewer frames per second, detect every third frame, a longer
  delay, or analysis after the match.
- A speed-up changes the result of a normal `extract`.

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
