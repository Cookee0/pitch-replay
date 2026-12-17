# 003: Match periods and attacking direction

- Status: not started
- Depends on: the separate team colour work is finished and the user confirms it
- Before starting: read [AGENTS.md](../AGENTS.md), [decisions](../docs/decisions.md) and
  [mistakes](../docs/mistakes.md).

## Goal

A clip knows when each half starts and ends and which way the home team attacks in it. All
direction-dependent statistics stay correct after the teams change ends.

## Not included

- Detecting kick-off or half-time automatically.
- New statistics.

## Background

- `MatchMeta.home_attacks` in `tracking.py` is one value for the whole clip.
- `stats.attack_directions(clip)` uses it, or infers one direction. It returns `None` if the
  teams change ends. `team_shape`, `team_shape_hull`, `defensive_line`, `position_series` and
  `summary` in `stats.py` use it. `renderer.py` reads the direction source from the summary.
- `load_clip` calls `MatchMeta(**data)`, so new fields need a default value.
- `assign_roles` in `extract/teams.py` gives goalkeepers to the team whose average x over the whole
  clip is closest. After a change of ends this is unreliable (mistake M-003).

## Files

- Change: `tracking.py`, `stats.py`, `renderer.py`, `cli.py`, `extract/pipeline.py`,
  `extract/teams.py`, `docs/tracking-format.md`, `README.md`, and the related tests.
- Create: `tests/test_periods.py`.
- Leave alone: `extract/live.py`, `extract/track.py`, `extract/ball.py`.

## Definitions

```python
@dataclass(frozen=True)
class Period:
    name: str                 # "first_half", "second_half", "extra_first", "extra_second"
    start_frame: int          # inclusive
    end_frame: int            # inclusive
    home_attacks: str | None  # "left", "right" or None
```

- `MatchMeta.periods: list[Period]`, default empty. Empty means the old behaviour.
- Valid periods are sorted, do not overlap, have unique names and satisfy
  `0 <= start_frame <= end_frame < n_frames`. Otherwise raise `TrackingFormatError`.
- Keep `FORMAT_VERSION` at 1, as was done for other optional fields. Older program versions cannot
  open files with this new key; mention that in the format document.
- `attack_directions_at(clip, frame)` returns `{"home": 1 or -1, "away": ...}` or `None`.
  With periods: the direction of the period containing the frame; `None` outside every period. If
  the period has no direction, infer it from that period's frames only, with the existing rules.
  Without periods: the same result as `attack_directions(clip)`.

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

1. Add `Period` and `MatchMeta.periods` with validation, saving and loading. Tests: round trip; an
   old `match.json` without the key loads; each invalid case is rejected.
2. Add `attack_directions_at` to `stats.py`. Compute directions once per period and cache them on
   the clip, not once per frame. Tests: two halves with opposite directions; a frame at half-time;
   one half with unknown direction; a clip without periods.
3. Use it in `team_shape`, `team_shape_hull`, `defensive_line` and `position_series`. Include the
   periods in `_position_series_key`. Test: mirror the second half of a clip and check that the line
   height is equal in both halves.
4. `summary`: keep the existing `attack_directions` key and add `periods` with name, frames,
   direction and source. Make the renderer's "direction inferred" note use the shown frame.
5. Add the command `periods FOLDER --first-half START END --second-half START END
   --home-attacks-first left|right`, with times in seconds of the clip. The second half gets the
   opposite direction. It rewrites only `match.json`, safely. Without times it prints the periods.
   Test that `frames.parquet` is unchanged.
6. Goalkeepers: add an optional `periods` argument to `assign_roles`. With periods, compare the
   keeper only with team averages from the same period. Pass periods through `ExtractConfig` and add
   the same options to `extract`. Test: a keeper on the left in half one and another on the left
   in half two belong to different teams.
7. Explain in the README that keeper roles need the periods **at extraction**; the `periods`
   command alone does not correct existing roles.

## Acceptance checks

- [ ] `pytest -q tests/test_periods.py tests/test_tracking.py tests/test_position_stats.py` has no
      new failures.
- [ ] `stats` on an old clip folder gives the same numbers as before this plan.
- [ ] A mirrored two-half clip gives equal line heights in both halves.

## Stop and ask the user if

- The team colour work changed `assign_roles` so that the background above is wrong.
- A change would make old clip folders unreadable.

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
