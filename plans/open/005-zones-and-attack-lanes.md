# 005: Zones and attack lanes

- Status: not started
- Depends on: 003, 004
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

The user sees where the ball is, how possession is split across the thirds, how often teams enter
the final third, and whether they attack on the left, centre left, centre right or right.

## Not included

- Passes and better ball ownership (plan 006).
- Drawing (plan 009).

## Background

- `stats.possession(clip)` gives `owner_role` per frame: the nearest player within 2.5 m.
- In a broadcast test clip the owner was known in only 32% of frames. Always report coverage.
- `attack_directions_at(clip, frame)` comes from plan 003, `run_analysis` from plan 004.

## Files

- Change: `src/pitch_replay/analysis.py`, `tests/test_analysis.py`, `README.md`.
- Create: `src/pitch_replay/zones.py`, `tests/test_zones.py`.
- Leave alone: `stats.py`, `renderer.py`, everything in `extract/`.

## Definitions

`s` is the team's direction (+1 or -1), `L` the pitch length and `W` the pitch width.
Attacking coordinates: `ax = s * x`, `ay = s * y`. The team then always attacks towards +ax, and
its **left side is negative ay**, because +y is down the screen.

Thirds: `defensive` if `ax < -L/6`, `final` if `ax >= L/6`, otherwise `middle`.

Lanes:

- `left`: `ay < -W/4`
- `centre_left`: `-W/4 <= ay < 0`
- `centre_right`: `0 <= ay < W/4`
- `right`: `ay >= W/4`

Measures, each per team and per period:

- **Possession by third**: the team's owned ball frames in each third, divided by all its owned
  ball frames with known direction.
- **Attack lanes**: the team's owned ball frames with `ax >= 0` in each lane, divided by all its
  owned ball frames with `ax >= 0`.
- **Field tilt**: own final-third possession frames divided by the final-third possession frames of
  both teams. This is a frame-based version; the usual one counts passes. Say so in the README.
- **Final-third entry**: the ball goes from `ax < L/6` to `ax >= L/6` while the team owns it before
  and after, at most 2 seconds apart, without an opposing owner or unusable frame in between. The
  ball must first be back at `ax < L/6 - 3` before another entry of that team counts. Save the lane.
- **Ball position**: share of observed ball frames per third and lane, shown from the home team's view.
- **Coverage**: number of frames used, and their share of all usable frames.

With a denominator of zero the result is `None`. Never 0 and never 25% per lane.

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

1. Add `attacking_xy(x, y, sign)`, `third(ax, length)` and `lane(ay, width)` for arrays. Test every
   boundary value, both directions and a custom pitch size. Include this check: attacking right, a
   ball at y = -30 is `left`; attacking left, the same ball is `right`.
2. Add `ball_zones(clip)`: one row per observed ball frame in usable frames, with `frame`, `x`, `y`,
   `owner_role`, `period`, and third and lane for home and for away. Join tables; do not loop over frames.
3. Add `zone_summary(clip)` with the measures above, for the match and per period. Write tests with
   hand-made clips of a few frames whose results you can count by hand.
4. Add `final_third_entries(clip)` returning rows in the event format of plan 004, with type
   `final_third_entry`. Tests: normal entry; ball hovering at the line counts once; lost ball in
   between; unusable gap; change of ends.
5. Add the results to `run_analysis` as `results["zones"]` and append the events.
6. Explain the definitions and coverage in the README.

## Acceptance checks

- [ ] `pytest -q tests/test_zones.py tests/test_analysis.py` passes.
- [ ] Thirds and lanes each sum to 1 within 1e-9 when known.
- [ ] Mirroring a clip (x and y negated, direction flipped) gives identical team results.
- [ ] A match-sized clip is processed in under 60 seconds.
- [ ] For one real clip, compare the lane of 10 attacks with the footage; write the result here.

## Stop and ask the user if

- Left and right look swapped in the footage check. Do not just flip the sign; find the cause.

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
