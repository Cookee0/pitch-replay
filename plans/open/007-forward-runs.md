# 007: Forward runs and transitions

- Status: not started
- Depends on: 006, finished **with measured accuracy**
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

Per team, the user sees forward runs, counterattacks, high regains and how often the ball carrier is
under pressure.

## Not included

- Runs per named player (decision D-002).
- PPDA, a common pressing measure. It needs reliable tackles and fouls.
- Drawing (plan 009).

## Background

- `stats.smoothed_speed(clip)` gives `frame`, `track_id` and `speed_mps`, with `NaN` at gaps.
- `events.py` from plan 006 gives controls, possession phases and turnovers.
- Only players in the picture are tracked. Every count is a minimum, not a total.

## Files

- Change: `src/pitch_replay/events.py`, `src/pitch_replay/analysis.py`, `tests/test_analysis.py`,
  `README.md`.
- Create: `tests/test_runs.py`.
- Leave alone: `stats.py`, `renderer.py`, everything in `extract/`.

## Definitions

`ax` is the attacking coordinate from plan 005. Add the values to `EventConfig`.

- **Forward run**: one track at 5.0 m/s or more for at least 1.5 seconds without a missing speed,
  gaining at least 10 m in `ax`, with forward gain at least 70% of the distance covered. Its team
  must be in possession in at least half of the frames. Outcome is `on_ball` if the track controls
  the ball in at least half of the run, otherwise `off_ball`.
- **High regain**: a turnover won at `ax >= L/2 - 40`, so within 40 m of the opponent's goal line.
- **Quick regain**: a team wins the ball back within 5 seconds of losing it.
- **Counterattack**: starts with a turnover won at `ax < 0`. The same possession phase reaches
  `ax >= L/6` within 10 seconds.
- **Pressure share**: share of controlled frames where an opponent is within 2.0 m of the player in
  control. Plan 006 excludes contested frames, so this underestimates pressure. Document that.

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

1. Add `forward_runs(clip, config)` in the event format, type `forward_run`. Tests: valid run; too
   slow; too short; sideways; backwards; gap in the middle; change of ends; opponent in possession.
2. Add `counterattacks(clip, config)`, type `counterattack`. Tests: in time; too late; possession lost;
   start in the opponent's half; unusable frame.
3. Add `high_regain` and `quick_regain` events. Test the exact limits.
4. Add the pressure share. It is `None` when no frame was controlled.
5. Add counts, plus a rate per 10 minutes of **usable** time, to `event_summary`. Use `None` with
   less than 60 seconds of usable time.
6. Document the definitions and that runs outside the picture are missing.

## Acceptance checks

- [ ] `pytest -q tests/test_runs.py tests/test_events.py tests/test_analysis.py` passes.
- [ ] On one real clip, 20 detected forward runs were compared with the footage; the number of
      correct ones is written here.
- [ ] A match-sized clip is processed in under 60 seconds.

## Stop and ask the user if

- Fewer than 14 of the 20 checked runs are correct.
- Plan 006 has no measured accuracy yet. Its errors would carry over into every number here.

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
