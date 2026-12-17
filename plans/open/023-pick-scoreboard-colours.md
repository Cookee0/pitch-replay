# 023: Pick the scoreboard colours to tell home from away

- Status: not started
- Depends on: 019
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

The user clicks once on the left and once on the right colour bar of the broadcast's scoreboard. From then
on "home" is the team whose kit is closest to the left bar, in `extract` and in the live analysis. Without
a click everything works as before and "home" stays a provisional label (D-022).

## Not included

- Finding the scoreboard or its bars automatically, or reading names and scores from it.
- Following the bars through the match. The colours are read once.
- Changing how kits are learned (plan 019) or how the scoreboard window looks (plan 022).

## Background

- Plan 019 supplies `orient_kits(kits, left_bar, right_bar)` and the flag `Kits.home_confirmed`. This plan
  only produces the two Lab colours and passes them on.
- `extract/calibrate_ui.py` is the existing pygame tool with mouse clicks on a video frame. Copy its way of
  opening a resizable window, scaling the frame and converting a click back to frame pixels.
- Colours are measured in CIELAB, as in `extract/teams.py` (`_lab`).
- `assign_roles` in `extract/teams.py` calls the team further left "home". Plan 019 leaves
  `extract/pipeline.py` alone; this plan wires the colours into it.
- A user may give `--home-attacks` to `extract`. After this plan it refers to the confirmed home team.

## Files

- Change: `cli.py`, `extract/pipeline.py` (config field and one call), `extract/teams.py` (an optional
  `bars` argument of `assign_roles` only), `README.md`, `docs/extract.md`, `docs/tracking-format.md` if the
  clip metadata gets a field.
- Create: `src/pitch_replay/extract/bar_picker.py`, `tests/extract/test_bar_picker.py`.
- Leave alone: `extract/calibrate_ui.py`, `renderer.py`, `stats.py`, `tracking.py`.

## Definitions

- **Command**: `pitch-replay pick-bars VIDEO [--at SECONDS] [-o bars.json]`. Default output
  `bars.json` next to the video, or `<session>/live/bars.json` if VIDEO is inside a live session.
- **Window**: shows one frame. Left/Right step by 1 s, Shift+Left/Right by 10 s, so the user can find a frame
  where the scoreboard is visible. Click 1 is the left bar, click 2 the right bar. Backspace removes the
  last click. Enter saves, only after two clicks. Esc closes without saving.
- **Sample**: median of a 5 x 5 pixel patch around the click, in Lab. The window shows both swatches, so
  the user sees what was read.
- **`bars.json`**: `{"version": 1, "left": [L, a, b], "right": [L, a, b], "video": "name.mp4", "frame": N}`.
  Written to a temporary path, then replaced. The video file name only, never a full path or a URL.
- **Use**: `extract --bars bars.json` and plan 020 read the file and call `orient_kits`. If the file is
  missing, unreadable or the colours are ambiguous, the label stays provisional and the command prints one
  line saying so. It is not an error.
- `assign_roles(..., bars=None)`: with `bars`, it exchanges the names "home" and "away" in its result, and
  in `home_colour` and `away_colour`, when `orient_kits` decides for it. Nothing else changes.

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

1. Write the pure parts first: `sample_patch(frame_bgr, x, y) -> (L, a, b)`, `bars_to_json` and
   `bars_from_json`, window-to-frame coordinate conversion. Tests with a synthetic frame: a patch at the
   frame edge; a noisy pixel inside the patch; a file with a wrong version or missing key.
2. Add the pygame window `pick_bars(video, start_s) -> dict | None`. It follows `calibrate_ui.py`. Test the
   event handling with fake events and `SDL_VIDEODRIVER=dummy`: two clicks and Enter save, Enter after one
   click does not, Backspace undoes.
3. Add the command `pick-bars`. Test: argument parsing and the output path rule.
4. Add `--bars FILE` to `extract`, `ExtractConfig.bars` and the `bars` argument of `assign_roles`. Tests:
   with bars in the opposite order the roles of every track are exchanged; with ambiguous colours roles
   are identical to the run without bars; a missing file prints the line and continues.
5. Check on the demo clip: `extract` without `--bars` gives identical roles before and after this plan.
6. Check with `stats`: with `--home-attacks` given and bars that swap the teams, the directions in the
   result belong to the confirmed home team. Write the result here.
7. Look at one real frame with a scoreboard in the window and check that the swatches look like the bars
   (the user does this; it is not covered by a test). Describe `pick-bars` and `--bars` in `README.md` and
   `docs/extract.md`.

## Acceptance checks

- [ ] `pytest -q tests/extract/test_bar_picker.py tests/extract/test_teams.py` passes.
- [ ] `extract` on the demo clip gives identical roles without `--bars` before and after this plan.
- [ ] `bars.json` contains no full path.
- [ ] The user clicked both bars on a real frame, and the swatches matched what they saw.

## Stop and ask the user if

- `orient_kits` (plan 019) decides wrongly on a real match where the user knows who is home.
- The pygame window cannot show the frame on the user's PC (no display, wrong colours).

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
