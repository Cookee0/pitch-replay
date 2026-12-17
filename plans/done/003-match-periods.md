# 003: Match periods and attacking direction

- Status: done
- Depends on: the separate team colour work is finished and the user confirms it
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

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
    name: str  # "first_half", "second_half", "extra_first", "extra_second"
    start_frame: int  # inclusive
    end_frame: int  # inclusive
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

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [x] The files and functions named in this plan exist and work as described in "Background".
- [x] No other agent is changing the same files.
- [x] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17, base commit 9f7e198f536528bdc70c6e6fd18d53d77ae03a4b.
- Team colour work: no open branch, worktree or uncommitted change touches `extract/teams.py`; the
  last colour commits (ab00d98, d5e26e2) are on main, M-006 is `fixed`, `tests/extract/test_teams.py`
  passes (15). The user delegated the "is it finished" check to the agent on 2026-12-17.
  `assign_roles(colours, positions, pitch_length, pitch_width)` matches the Background.
- Other agents: plan 001 works in `extract/live.py`, `extract/live_store.py`, and may touch `cli.py`,
  `tests/test_cli.py` and `README.md`. Plan 016 (CI) is in its own worktree. Overlap with this plan is
  limited to `cli.py` and `README.md`; keep the new command in a separate block.
- Baseline in this worktree: 375 passed, 7 deselected (AGENTS.md says 377; 2 fewer, cause not
  investigated, no failures).
- Corrections made to this plan: none to goal, definitions or acceptance checks.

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

- [x] `pytest -q tests/test_periods.py tests/test_tracking.py tests/test_position_stats.py` has no
      new failures. Result: 122 passed.
- [x] `stats` on an old clip folder gives the same numbers as before this plan. Result: the demo clip,
      once with `home_attacks` in the metadata and once with it removed (direction inferred), was run
      with the code of `main` (9f7e198) and with this branch. Every old key is identical; the only
      difference is the new key `periods` (`[]`), and the stderr line is the same.
- [x] A mirrored two-half clip gives equal line heights in both halves. Result:
      `test_line_height_is_equal_when_the_second_half_is_mirrored` passes for stated and for inferred
      directions (39.5 m in both halves for both teams, keepers excluded). Without periods the same
      clip gives no line at all.

## Stop and ask the user if

- The team colour work changed `assign_roles` so that the background above is wrong.
- A change would make old clip folders unreadable.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / 2026-12-17.
- What was built:
  - `Period` and `MatchMeta.periods` with validation (`validate_periods`), save and load (step 1).
  - `stats.attack_directions_at`, `direction_source_at`, `period_directions`, cached per clip and keyed
    on the periods (step 2). `team_shape`, `team_shape_hull`, `defensive_line` and `position_series`
    use the direction of their own frame (step 3).
  - `summary()["periods"]`; the renderer's "direction inferred" note and the `*` on line labels follow
    the shown frame (step 4).
  - Command `periods FOLDER`, `tracking.write_meta` (writes only `match.json`, aside then replace) (step 5).
  - `assign_roles(..., periods=)`, `ExtractConfig.periods`, `extract --first-half/--second-half/
    --home-attacks-first`; periods are checked before any expensive stage (step 6).
  - README, `docs/tracking-format.md`, `docs/extract.md` (step 7).
- Differences from the plan, and why:
  - `match.json` has no `periods` key when there are none (D-018). The plan implied the key is always
    written; that would make every new clip unreadable for older program versions.
  - `stats` also prints one stderr line per half when the clip has periods; the old single line would
    have said "unknown" for a clip whose halves are known.
  - `extract` rejects `--home-attacks` together with halves, and validates the halves before any
    stage. The plan did not say either.
  - A keeper track outside every period gets `unknown` (D-019). The plan did not say.
  - `tests/test_cli.py` changed only in the exact key set of `stats` output (`periods` added).
  - `INDEX.md` needed no change: no document, folder or module was added (the new test file is
    `tests/test_periods.py`; the index lists folders).
- Real results of the acceptance checks: see the ticked checks above.
  `tools/check.py`: "All checks passed.", 442 passed, 7 deselected (baseline 375 before the work).
- Decisions added to docs/decisions.md: D-018, D-019, D-020 (renumbered at the merge).
- Mistakes added to docs/mistakes.md: M-011. The `uv pip install` trap (VIRTUAL_ENV pointed at the main
  folder's venv, so the main environment's editable install was rewired to this worktree and then
  repaired) is already recorded as M-009 on main (plan 001); not duplicated here.
- INDEX.md updated: no change needed (see above).
- Left open:
  - Not tested on real footage or a real two-half match. All numbers come from synthetic clips.
    The user should run `periods` and `stats` on a real match and look at the line heights.
  - `home` is still "the team on the left at the start", whatever `--home-attacks-first` says.
  - `live` does not take the new options (plan says `extract` only).
  - Merged into main on 2026-12-17. Conflicts were in `cli.py` (the `live-finish` and `periods` branches
    of the command chain; both kept), `docs/decisions.md` and `docs/mistakes.md` (both sides appended;
    this plan's decisions were renumbered D-018..D-020 because plan 010 had taken D-017, M-011 needed
    no change).
- Review: model Sonnet (plan changes `tracking.py`, `stats.py`, `extract/`), verdict PASS, 1 round, no
  blocking findings. The reviewer did not run `tools/check.py` or the old-clip comparison; both were run
  by the author (results above). Smaller findings, each checked in the code:
  1. Top-level `summary()["attack_directions"]` stays whole-clip when periods exist (confirmed: halves of
     80/20 frames with swapped ends still gave one "inferred" direction). Accepted as a documentation
     fix: the plan says to keep the key, so its value is unchanged; `docs/tracking-format.md` and the
     README now say to read `periods` instead.
  2. `load_clip` reads `match.json` without `encoding="utf-8"`. Rejected: the line is old and untouched,
     and `json.dumps` writes ASCII only, so the encoding cannot change the result. Not part of this plan.
  3. Keeper falls back to `labels[tid]` when a period lacks one team. Rejected: it is the behaviour the
     old code had for the same case, no concrete failure exists, and a "yellow keeper" cluster cannot be
     tested deterministically. Left as is.
  4. `home` is "the team on the left at the start" regardless of `--home-attacks-first`. Rejected as a
     finding: it is a known limit already listed under "Left open" and in `docs/extract.md`.
