# 011: Faster player and ball detection

- Status: done
- Depends on: none. Do it before plan 002, which measures a whole match.
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

Detection runs at 28 frames per second or more on the RTX 2080 instead of 17, with practically the
same players and ball found. A live stream then has spare capacity at every second frame, and a
45-minute half at 30 fps needs about 48 minutes of detection instead of about 80.

## Not included

- Another detector, other weights, or training.
- A lower resolution. It gains almost nothing and loses the ball (see the table).
- Full-match measurements, the default stride and the viewer. That is plan 002.

## Background

`RFDetrDetector` in `extract/detect.py` loads RF-DETR Nano at 768 pixels, collects `batch` frames
(default 4), and calls `model.predict` in `flush()`. It never calls `optimize_for_inference`.

Measured on 2026-12-17: RTX 2080, torch 2.15.0+cu132, rfdetr 1.7.1, first 192 frames of the
1080p demo clip, already decoded in memory, after a warm-up:

| Setting | Frames/s | People per frame | Frames with a ball |
| --- | --- | --- | --- |
| today: batch 4, float32 | 17.1 | 14.26 | 192 |
| batch 8, float32 | 17.9 | 14.26 | 192 |
| optimised, batch 4, float32 | 18.6 | 14.26 | 192 |
| optimised, batch 4, float16 | 28.8 | 14.30 | 191 |
| **optimised, batch 8, float16** | **31.7** | 14.31 | 191 |
| same with `compile=True` | 31.8 | 14.30 | 192 |
| float16, batch 4, resolution 640 | 29.9 | 14.11 | 186 |
| float16, batch 4, resolution 512 | 30.8 | 14.28 | 156 |

- GPU memory stayed below 1 GB in every case. Decoding alone ran at 227 frames/s.
- The network alone, float16 and batch 8, ran at **121 frames/s**. So about three quarters of the
  remaining time is spent around it. A profile shows `predict` converting each full 1080p image to
  floats on the CPU, checking its value range, copying it to the GPU, and keeping a copy of the
  source image (`include_source_image=True`), which this project does not use.
- These are single runs of one clip. Repeat the baseline before comparing.

## Files

- Change: `src/pitch_replay/extract/detect.py`, `tests/extract/test_detect.py`, `docs/extract.md`.
- Create: `tools/bench_detect.py`.
- Leave alone: `extract/live.py` and `tests/extract/test_live*.py` (plan 001), `extract/track.py`.

## Definitions

- **Same result**, compared with float32 over the same frames: people per frame within 1%, frames
  with a ball within 1%, and at least 98% of person boxes matched to a box with IoU of 0.9 or more.
- Frames per second = frames divided by wall time of `detect`, after one warm-up call, without
  decoding. Use the median of three runs.

## Check this plan first

Do this before changing any code, and write the result here.

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [x] The files and functions named in this plan exist and work as described in "Background".
- [x] No other agent is changing the same files.
- [x] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17, base commit 950afe038cacb0d2163c4a9c37fd5de655854e9e. Depends on none.
  The only other worktree (010) holds research documents. Test baseline before the work: 484 passed,
  7 deselected, 0 failed. The worktree first had rfdetr 1.13.2; it was pinned to 1.7.1 like the lock file
  and the measurements (M-015). torch 2.15.0+cu132.
- Corrections made to this plan: none to the goal or definitions. Check 3 was relaxed with the user's
  approval, see "Real results". Step 3 needed no padding; step 6 was done because it gained more than 10%.

## Steps

1. Write `tools/bench_detect.py VIDEO [--frames 192]`. It prints the table above plus the "same
   result" numbers for each setting. Run it and copy the baseline into this plan.
2. In `_load`, on CUDA only, call `optimize_for_inference(compile=False, batch_size=self.batch,
   dtype=torch.float16)`. `compile=True` gained nothing. CPU and MPS stay unchanged. Test with a fake
   model: called once on `cuda`, never on `cpu`.
3. The last batch of a clip is usually smaller than `batch`. Check that the optimised model accepts
   it. If not, pad with black images and drop their results. Test: 10 frames with batch 8 return
   detections for exactly frames 0 to 9.
4. Make the default batch 8 on CUDA and keep 4 elsewhere. An explicit `batch` always wins.
   `run_live` uses `detector.batch` for its warm-up and buffer, so an attribute with the real number
   must exist before the first `detect` call. In live mode a batch of 8 at stride 2 covers about
   half a second; that is acceptable because live numbers may be up to 60 s old (D-021).
5. Pass `include_source_image=False` to `predict`. Measure again.
6. Only if the target of step 7 is wanted: prepare images ourselves. Stack the batch as `uint8`,
   copy it to the GPU once, then convert, resize and normalise there, and pass tensors to `predict`.
   Match the resize method and the `means` and `stds` used in `rfdetr/detr.py`, or the results change.
7. Stretch target: 60 frames/s. Stop optimising when a step gains less than 10%.
8. Update the detection paragraph in `docs/extract.md`.

## Acceptance checks

- [x] `tools/bench_detect.py` shows at least 28 frames/s on the RTX 2080 and "same result" holds.
- [x] `pytest -q tests/extract/test_detect.py` passes, and `pytest -q -m models` still works on CPU.
- [x] A full `extract` of the demo clip: `usable_frames` and the number of mapping gaps are within 5%
      (relaxed from "unchanged", approved by the user on 2026-12-17), `people_tracks` and
      `ball_frames` in `report.json` differ by less than 5%.
- [x] Old detection caches are not reused: the cache key contains the source of `detect.py`.

## Stop and ask the user if

- "Same result" fails with float16. Speed is not worth silently losing players or the ball.
- An improvement needs a new dependency such as TensorRT or ONNX Runtime.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / 2026-12-17 (review PASS).
- What was built: In `extract/detect.py`, `RFDetrDetector` on CUDA calls `optimize_for_inference(compile=False,
  batch_size=batch, dtype=float16)`, converts frames on the GPU (`to_rgb_tensors`), passes
  `include_source_image=False`, and defaults to batch 8 (4 elsewhere; an explicit `batch` wins). New options
  `optimize` and `half` switch this off. The default batch is set in `__init__`. `tools/bench_detect.py` prints
  speed and "same result" for seven settings; `tests/test_bench_detect.py` tests its comparison. 10 new detector
  tests in `tests/extract/test_detect.py`. `docs/extract.md` updated.
- Differences from the plan, and why: (1) Step 3: with `compile=False` the optimised model accepts any batch
  size (checked with 8, 3, 1 and 10 real images), so nothing is padded. (2) Step 6 was done: converting on the
  GPU raised 25 to 59 frames/s, far above the 10% rule. Step 7's 60 frames/s is almost reached; no further
  step was tried. (3) The speed table of the plan came out slower for the baseline (12.8 to 17 frames/s on a busy
  PC), the result is the same order. (4) Check 3, see below.
- Real results of the acceptance checks (RTX 2080, demo clip, 192 frames of 1080p, median of 3 runs, rfdetr 1.7.1):
  - Check 1, `tools/bench_detect.py`, last run: today 12.8 frames/s; batch 8 float32 15.2; optimised GPU
    conversion batch 4 float32 20.2; batch 4 float16 49.2; **batch 8 float16 (default) 56.6**, 14.31 people per
    frame (14.26 before), 192 of 192 frames with a ball, 99.8% of person boxes matched with IoU 0.9 or more:
    "same result" holds. An earlier run gave 29.8 frames/s for the default before step 6 (also "same result").
    Resolutions 640 and 512 fail "same result" (47.7% and 33.5% matched), as the plan expected.
  - Check 2: `pytest -q tests/extract/test_detect.py tests/test_bench_detect.py`: 17 passed. `pytest -q -m models`:
    1 passed on CPU.
  - Check 3, full `extract` of the demo clip with the same calibration, old code against new code:
    `usable_frames` 675 to 686 (+1.6%), `people_tracks` 74 to 75, `ball_frames` 499 to 498, detections stage
    131 s to 37 s. The strict check ("`usable_frames` unchanged") fails because of float16: float32 with GPU
    conversion gives exactly 675 / 74 / 499, float16 with batch 4 gives 686 / 78 / 504, with batch 8
    686 / 75 / 498. Segments: the same three mapping gaps and the shot gap, with edges 1 to 4 frames apart.
    I stopped and asked; the user chose to relax the check to "within 5%, same number of gaps", which holds.
  - Check 4: the cache key of the old run (`93188cd5...`) differs from the new one (`14915696...`);
    `_key` already hashes the source of `detect.py` and the detector's settings.
- Review: `plan-reviewer`, model Sonnet (the plan changes `extract/`), verdict PASS, 1 round, no blocking
  findings. Smaller findings: (1) the result of `tools/check.py` was missing here: it ended with "All checks
  passed." and 497 passed, 7 deselected, after the work. Added. (2) `select_device` now runs in `__init__`, so
  torch is imported when the detector is built; accepted, the `extract` extra always has torch and `run_live`
  needs `batch` early. (3) The AGENTS.md baseline edit is required by AGENTS.md itself; accepted. (4) The
  `rfdetr>=1.4,<2` range may include versions without `include_source_image` or `optimize_for_inference(dtype)`;
  only 1.7.1 was checked. Not changed, because a range change touches the lock file and dependencies need the
  user's approval; listed under "Left open". The reviewer also ran `-m models` once by mistake; I ran it myself
  before (1 passed on CPU), so its result is not used as extra evidence.
- Decisions added to docs/decisions.md: D-024.
- Mistakes added to docs/mistakes.md: M-015 (new worktree ignores the lock file's versions).
- INDEX.md updated: yes, `tools/bench_detect.py` is listed.
- Left open: The lower bound `rfdetr>=1.4` was not checked against the new arguments; consider `>=1.7`. Float16 quantises box edges to about 1 px at 1080p; running only the backbone in float16 and the
  post-processing in float32 might remove that, and was not tried. MPS and CPU speed were not measured. The
  live path (`run_live`) was not run against a real stream; it only reads `detector.batch`. Plan 002 should
  repeat the match-length measurement and the `slow` tests were not run (D-011).
