# 012: Automatic pitch calibration with PnLCalib

- Status: not started
- Depends on: none
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

**This is the route we try first** (decision D-007). If the gate in step 3 fails, stop: the fallback
is [plan 013](013-ultralytics-fallback.md), a private project with Ultralytics.

## Goal

One command finds the pitch markings by itself and writes a `calibration.json`. The user no longer
places about 340 keyframes by hand for each half, and can still correct single frames in the existing
calibration window. Recorded live streams can be analysed the same way.

## Not included

- Calibration during the stream. Plan 017 builds it on top of this plan (decision D-021).
- Ultralytics. That is plan 013.
- Training a model.

## Background

How mapping works today:

- `KeyframeFlowMapper` in `extract/calibration.py` needs keyframes with named landmarks, at most 8 s
  apart, and bridges the frames between them with optical flow (`camera_motion`).
- `fit_homography` rejects weak fits. With more than four landmarks it also leaves each one out in
  turn. **Midfield trap:** halfway line and centre circle points alone often fail this check with an
  infinite error, because too many of them lie on one line. Seen on demo frames 480 and 584.
- `auto_pitch.py` is an adapter for Ultralytics models only. Do not build on it here.

What PnLCalib offers, read from the repository on 2026-12-17, commit
`42088864170f75ea02e76d20e9a9a1db59edb3e3`:

- Repository: <https://github.com/mguti97/PnLCalib>. A network (HRNet) marks 57 pitch points in a
  960x540 image. A second, optional network marks lines.
- Weights: release `v1.0.0`, file `SV_kp` (264,964,645 bytes) for points and `SV_lines` for lines.
  `SV` means single view, which is our case. The release shows no checksum for these two files.
- Licences: code **GPL-2.0-or-later**; weights **CC BY 4.0**, which requires naming the authors;
  `model/cls_hrnet.py` comes from Microsoft's HRNet under **MIT**. The authors state that the
  SoccerNet agreement they trained under has expired and adds no restrictions. We have not verified
  this independently.
- GPL code is allowed in optional extras since D-006. We still need only the MIT network file and
  the list of point positions, because fitting already exists here. That keeps this repository MIT.
- It is not a package: its folders are called `model` and `utils`, and `requirements.txt` pins old
  versions (torch 2.3.1, numpy 2.0.2). **Never install that file into the project's `.venv`.**

**Not tested yet:** accuracy on our footage, speed on the RTX 2080, and whether it works with our
torch version. That is why step 3 is a gate.

Test clips, both in the ignored folder `demo-video/`. They and `build/` are missing in other
worktrees, so pass full paths there. Never commit the clips or frames from them.

| | `demo-video/demo.mp4` | `demo-video/wide-shot.mp4` |
| --- | --- | --- |
| Length | 804 frames, 26.8 s | 127 frames, 4.2 s |
| Format | 1920x1080, 30 fps | 1920x1080, 30 fps |
| Stadium | Dortmund | Hamburg, according to the advertising boards |
| Camera | pans from one penalty area to the other, close-up from frame 788 | one wide shot of almost the whole length of the pitch, slight movement and zoom at the end, no cut |
| Markings | penalty areas, then centre circle | halfway line, centre circle, both penalty arcs, near touchline |
| Difficulty | normal | smoke hides part of the far side, small players |

`wide-shot.mp4` tests another stadium, a wider view and bad visibility. It does **not** test panning,
a penalty area close up, or another broadcaster: both clips carry the same one's logo.

## Files

- Create: `src/pitch_replay/extract/pitch_points.py` (point table, peak finding, calibration writer),
  `src/pitch_replay/extract/third_party/hrnet.py` (network, MIT header kept),
  `tests/extract/test_pitch_points.py`, `tools/compare_calibration.py`.
- Change: `cli.py`, `extract/pitch_model.py`, `extract/calibrate_ui.py`, `extract/calibration.py`,
  `docs/extract.md`, `docs/dependencies.md`, `README.md`.
- Leave alone: `extract/homography.py` limits, `extract/auto_pitch.py`, `extract/live.py`.

## Definitions

- **Coordinates:** PnLCalib lists points as `(x, y)` from 0 to 105 and 0 to 68. Subtract 52.5 and 34
  to get ours. Confirm with the demo clip that its y axis also points to the near touchline.
- **Points not on the grass:** numbers 12, 15, 16 and 19 (counting from 1) are the top corners of the
  goals. Never use them for the pitch mapping.
- **Output channels:** the network has 58. The last one is background.
- **Automatic keyframe:** a normal `Keyframe` whose points came from the model, with all of them in
  `confirmed`.
- **Mapping difference** between two mappings of one frame: take a 12 x 9 grid of image pixels, keep
  those on the pitch in both, and report the median distance in metres.
- **Reference:** `build/calibration.json`, six hand-placed frames of the demo clip: 30, 240, 360, 480,
  584, 760. Its own error is 0.2 to 0.8 m where known, unknown for 480 and 584. If the file is
  missing, create it again with `pitch-replay calibrate`.
- **Second reference:** `build/calibration-wide-shot.json`, hand-placed in step 2 on frames 0, 60 and
  126 of `wide-shot.mp4`. It does not exist yet.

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

1. Ask the user before downloading: the weights are 265 MB and come from GitHub. Store them in
   `build/models/`, write down the SHA-256, and load them with `torch.load(..., weights_only=True)`.
2. Experiment only, in `build/`, with a pinned checkout of the repository. Run `SV_kp` on the six
   reference frames and on every 30th frame of the demo clip. Draw the projected pitch lines onto the
   images and look at them. Measure frames per second and GPU memory.
   Then do the same with `demo-video/wide-shot.mp4`: create the second reference with
   `pitch-replay calibrate demo-video/wide-shot.mp4 -o build/calibration-wide-shot.json --every 2`,
   and run the model on every 10th frame (13 frames). Place the reference points **before** looking
   at the model's result, so that it does not influence you.
3. **Gate.** Write the numbers here. Continue only if all are true:
   - on at least 5 of 6 reference frames the mapping difference is 1.0 m or less;
   - no frame that passes `fit_homography` is visibly wrong, for example mirrored or shifted to the
     other penalty area;
   - at least 80% of the sampled wide-shot frames give a valid fit;
   - on `wide-shot.mp4`, the mapping difference is 1.5 m or less on at least 2 of the 3 reference
     frames, at least 10 of the 13 sampled frames give a valid fit, and none is visibly wrong. The
     limit is looser because the pitch is smaller in the picture.

   If only `wide-shot.mp4` fails, check whether the smoke is the cause: look at which points are
   missing. Then ask the user for a clear clip from a third stadium before giving up on the model.
   Passing both clips is enough to continue building, but not proof for every stadium; say so.

   If it fails otherwise, try `SV_lines` in addition, then the fine-tuned `SV_FT_*` weights, once each. If it
   still fails, set this plan to `blocked`, record the numbers and go to plan 013.
4. Add the network file with its licence header and the original link. Write `detect_points(images)`,
   returning per image `{landmark name: (x, y, confidence)}` in original image pixels. Test peak
   finding with an artificial heat map; no weights needed.
5. Map PnLCalib numbers to the names in `pitch_model.landmarks()`. Test: every mapped pair has the
   same position to 0.05 m. Add the four missing circle points at (±6.47, ±6.47) m as
   `centre_circle_top_left` and so on. They solve the midfield trap. The calibration window must not
   ask the user to click them, but must load files containing them.
6. Write `auto_calibrate(reader, every_s=1.0)`. For each sampled frame in a usable shot, keep points
   above a confidence limit, try `fit_homography`, and store the keyframe only if it succeeds with an
   error of at most 3 m. Skipped frames are normal. Test with a fake point detector: a wrong point is
   rejected, a close-up produces no keyframe, and the result loads with `load_calibration`.
7. Add `pitch-replay auto-calibrate VIDEO -o calibration.json --weights FILE [--every S]`. Print how
   many frames were calibrated and the longest gap. Never overwrite a file that has hand-made points
   without `--force`. After that, `extract --calibration` works unchanged.
8. `KeyframeFlowMapper.map_frames` filters the whole box table once per frame (see M-002). Group it
   once before the loop. The output must stay identical.
9. Run the whole demo clip and compare with the hand-made calibration using
   `tools/compare_calibration.py`. Today 675 of its 788 wide-shot frames are usable.
10. Document the command, the weights download, the CC BY 4.0 credit and the GPL situation.

## Acceptance checks

- [ ] `pytest -q tests/extract` shows no new failures and needs no weights or network access.
- [ ] Demo clip without any manual click: at least 675 usable frames, and a mapping difference of
      1.0 m or less on 5 of 6 reference frames.
- [ ] `demo-video/wide-shot.mp4` was processed without manual clicks, and its side-by-side video was
      checked by eye.
- [ ] `auto-calibrate` for a 45-minute half at 30 fps takes under 30 minutes. With one frame per
      second that is 2,700 network runs. Extrapolate from the demo clip if no recording exists.
- [ ] An automatic calibration opens in the calibration window and can be corrected there.

## Stop and ask the user if

- The gate fails, or one of the two clips is missing.
- PnLCalib's own fitting code turns out to be necessary. Copying it into this repository would put the
  combined program under the GPL when it is distributed.
- The weights cannot be loaded with `weights_only=True`.
- The pitch is not 105 x 68 m. The model assumes these dimensions.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished:
- Gate results from step 3:
- What was built:
- Differences from the plan, and why:
- Real results of the acceptance checks:
- Review:
- Decisions added to docs/decisions.md:
- Mistakes added to docs/mistakes.md:
- INDEX.md updated:
- Left open:
