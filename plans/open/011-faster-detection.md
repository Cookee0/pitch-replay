# 011: Faster player and ball detection

- Status: not started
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

- [ ] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [ ] The files and functions named in this plan exist and work as described in "Background".
- [ ] No other agent is changing the same files.
- [ ] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit:
- Corrections made to this plan:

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

- [ ] `tools/bench_detect.py` shows at least 28 frames/s on the RTX 2080 and "same result" holds.
- [ ] `pytest -q tests/extract/test_detect.py` passes, and `pytest -q -m models` still works on CPU.
- [ ] A full `extract` of the demo clip: `usable_frames` is unchanged, `people_tracks` and
      `ball_frames` in `report.json` differ by less than 5%.
- [ ] Old detection caches are not reused: the cache key contains the source of `detect.py`.

## Stop and ask the user if

- "Same result" fails with float16. Speed is not worth silently losing players or the ball.
- An improvement needs a new dependency such as TensorRT or ONNX Runtime.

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
