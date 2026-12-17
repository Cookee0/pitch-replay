# 009: Stats display

- Status: not started
- Depends on: 005, 006, 007, 008
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

The viewer and the video export show the new statistics: attack lanes, thirds, field tilt, passes,
runs and tagged events, always for the moment being shown.

## Not included

- New calculations. If a number is missing, it belongs in plans 005 to 008.
- A web page or PDF report.

## Background

- `Renderer.__init__` calculates everything once. `frame_image` only looks values up, so seeking
  works in both directions. Keep this pattern.
- `cumulative_team_stats` supplies the running possession and pass numbers of the HUD, using the old
  pass logic (mistake M-001).
- `_draw_hud` draws the full HUD, `_draw_compact_hud` the one for side-by-side video.
- `RenderOptions` holds all switches. Viewer and export share it.

## Files

- Change: `renderer.py`, `viewer.py`, `cli.py`, `README.md`, `tests/test_renderer.py`,
  `tests/test_cli.py`.
- Create: `src/pitch_replay/running_stats.py`, `tests/test_running_stats.py`,
  `tests/test_stats_panel.py`.
- Leave alone: `zones.py`, `events.py`, `tags.py` except for real bugs, everything in `extract/`.

## Definitions

- A new switch `RenderOptions.stats_panel: bool = False`, the option `--stats-panel` for `view` and
  `render`, and the viewer key **P**.
- Values run from the start of the clip up to and including the shown frame. An event counts from its
  `end_frame`, because it is not known earlier.
- Unknown values appear as a dash. Never show 0% for unknown.
- Percentages of tagged events show their count, for example `60% (3/5)`.

Sketch of the panel:

```
              HOME    AWAY
Possession     54%     46%
Field tilt     61%     39%
Into final 3rd  12       7
Within 3rd      31      18
Forward runs    14       9
Aerial duels   60% (3/5)  40% (2/5)
Attack lanes  L 35  CL 20  CR 15  R 30
```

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

1. Add `running_stats(clip, tags)` in `running_stats.py`. It returns arrays with one entry per frame,
   built with cumulative sums. Test: the last frame equals `zone_summary` and `event_summary`.
2. Calculate it in the renderer only when the panel is switched on for the first time.
3. Draw the panel in both HUD styles with the existing text and colour helpers. Test that text stays
   inside the picture at 1920x1080, 1280x720 and in the side-by-side pane.
4. Add a light overlay for thirds and lanes while the panel is visible. Highlight the lane with the
   ball. Draw nothing when the direction is unknown.
5. Replace the old possession and pass numbers in the HUD with those of plan 006, so two different
   values never appear. Add a decision entry and update the README.
6. Add key and command options. Check at least one picture of each layout yourself.

## Acceptance checks

- [ ] The new tests pass and the full suite shows no new failures.
- [ ] Seeking backwards and forwards to one frame gives an identical picture.
- [ ] Switching the panel on adds less than 5 ms per frame at 1080p, measured on the same PC.
- [ ] `render --stats-panel` works for the pitch-only and side-by-side video.
- [ ] The user has seen and accepted a screenshot.

## Stop and ask the user if

- The panel hides important parts of the pitch at 1280x720.
- The numbers disagree with a saved analysis of the same clip.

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
