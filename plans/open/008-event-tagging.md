# 008: Event tagging

- Status: not started
- Depends on: 004
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

While watching the footage in the viewer, the user tags tackles, headers, shots, crosses and corners
with a few keys. Analyses then include tackle and heading percentages.

## Not included

- Automatic recognition (plan 010).
- Tags per named player.

## Background

- `viewer.py` shows only the drawn pitch. Headers cannot be seen there, so the **footage must be
  visible first**.
- `render --side-by-side` in `export.py` already combines footage and pitch. Its inner function
  `image_for_frame` scales the footage, draws boxes and joins both pictures.
- Used keys: Space, arrows, 1 to 4, R, L, C, D, T, H, S, I, Esc and left click.
- `clip.meta.source_video` and `video_start_s` locate the footage.

## Files

- Change: `viewer.py`, `export.py`, `renderer.py` (status line only), `cli.py`, `analysis.py`,
  `README.md`, `tests/test_cli.py`, `tests/test_viewer_smoke.py`.
- Create: `src/pitch_replay/tags.py`, `src/pitch_replay/extract/side_by_side.py`,
  `tests/test_tags.py`, `tests/extract/test_viewer_video.py`.
- Leave alone: `stats.py`, `extract/pipeline.py`, `extract/live.py`.

## Definitions

Tags are saved in `CLIP_FOLDER/tags.json`:

```json
{"tags_version": 1, "tags": [
  {"id": 1, "frame": 1234, "source_time_s": 41.1, "type": "tackle", "team": "home", "outcome": "won"}
]}
```

`source_time_s = video_start_s + frame / fps`. It lets tags be checked after a new extraction.

| Type | Key | Team means | Outcomes |
| --- | --- | --- | --- |
| `tackle` | T | team making the tackle | `won`, `lost` |
| `aerial_duel` | H | team winning the header | none |
| `shot` | S | shooting team | `goal`, `on_target`, `off_target`, `blocked` |
| `cross` | C | crossing team | `complete`, `incomplete` |
| `corner` | K | team taking it | none |

- **M** switches tag mode on or off. In tag mode the letters above create tags and do not trigger
  their normal function. Space and the arrows keep working.
- Entry: type key, then 1 for home or 2 for away, then 1 to 4 for the outcome if the type has any.
- The frame is the one shown when the **type key** was pressed.
- Backspace cancels an unfinished tag. With none unfinished, it removes the tag added last in this
  session. Esc leaves tag mode first; only a second Esc closes the window.
- **Heading percentage** = aerial duels won by the team / all tagged aerial duels. **Tackle
  percentage** = tackles won / all tackles of the team. `None` without any; always show the count.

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

1. Create `tags.py` with `Tag`, `load_tags`, `save_tags`, `add_tag`, `remove_tag` and `tag_summary`.
   Save safely after every change. Tests: round trip; invalid type, team, outcome or frame; a damaged
   file raises an error and is **never overwritten**; zero duels give `None`.
2. In `tags.py` add `TagInput`, a small state machine without pygame: key in, message or finished
   tag out. Test every type, cancelling and wrong keys.
3. Move the joining of footage and pitch from `export.py` into a class in `side_by_side.py`. Import
   it only for side-by-side. Export output must not change: `tests/extract/test_side_by_side.py`.
4. Add `view FOLDER --footage [--video PATH]`. Without it, the viewer must not import OpenCV. Show a
   clear error if the file is missing or does not match. Seeking must show the right frame.
   Mouse selection must subtract the width of the footage.
5. Connect tag mode to the viewer. Show the mode, the next expected key and the last tag on screen.
6. Convert tags to events with `source = "manual"` in `run_analysis` and add
   `results["tags"]`. If `source_time_s` and frame no longer agree within one frame, warn and skip.
7. Document keys and percentages in the README.

## Acceptance checks

- [ ] `pytest -q tests/test_tags.py tests/test_viewer_smoke.py tests/extract/test_side_by_side.py
      tests/extract/test_viewer_video.py` passes.
- [ ] `view` without `--footage` works without the extract extra.
- [ ] By hand: tag one event of each type, close, open again; all tags exist at the right frame.
- [ ] A saved analysis contains the correct percentages for these tags.

## Stop and ask the user if

- Footage playback is too slow to tag at normal speed. Show the measured frame rate.
- The keys above conflict with keys added since this plan was written.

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
