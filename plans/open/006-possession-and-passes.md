# 006: Possession and passes

- Status: not started
- Depends on: 003, 004, 005
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

Ball ownership no longer flickers, and passes, passes into and within the final third, turnovers and
regain times are believable. Their accuracy is measured against real footage.

## Not included

- Pass accuracy in percent, crosses, through balls or offside.
- Names of passers.
- Removing the old `stats.possession` and `stats.pass_count`. The renderer still uses them.

## Background

- The old pass count adds one whenever the nearest track changes within a team. A 27-second clip
  gave 27 home passes and 0 away (mistake M-001).
- One player can appear as several tracks. A change of track is therefore not proof of a pass.
- A ball in the air is projected to a wrong place on the pitch.

## Files

- Change: `src/pitch_replay/analysis.py`, `tests/test_analysis.py`, `README.md`.
- Create: `src/pitch_replay/events.py`, `tests/test_events.py`, `tools/score_events.py`.
- Leave alone: `stats.py`, `renderer.py`, everything in `extract/`.

## Definitions

Put these values in one frozen dataclass `EventConfig`. They are starting values to be tuned in
step 6, not proven ones.

| Name | Value | Meaning |
| --- | --- | --- |
| `control_radius_m` | 2.0 | furthest distance from player to ball |
| `contest_margin_m` | 0.5 | nearest opponent must be this much further away |
| `min_control_s` | 0.2 | shortest time to gain control |
| `max_unknown_s` | 1.5 | longest gap that keeps the same team in possession |
| `min_pass_m` | 4.0 | shortest ball movement of a pass |
| `max_pass_s` | 4.0 | longest time between release and reception |
| `same_player_m` | 2.0 | tracks this close at the change are the same player |

- **Candidate** in a frame: the nearest observed home or away player within `control_radius_m`.
  It is `contested`, and has no owner, if an opponent is less than `contest_margin_m` further away.
- **Control**: the same track is candidate for at least `min_control_s`.
- **Possession phase**: consecutive controls of one team, across unknown or contested gaps up to
  `max_unknown_s`. Opposing control or an unusable frame ends it.
- **Pass**: two consecutive controls of one team by different tracks in one phase, where the ball
  moved at least `min_pass_m` within `max_pass_s`. It is not a pass if the old track's last position
  and the new track's first position are closer than `same_player_m`.
- **Pass into the final third**: starts at `ax < L/6` and ends at `ax >= L/6`. **Within**: both are in it.
- **Turnover**: control changes to the other team within `max_pass_s`, without an unusable frame.
- **Regain time**: seconds from a turnover until the losing team has control again. `None` if an
  unusable frame or the end of the period comes first.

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

1. If plan 015 is done, use its `events.csv` files. Otherwise ask the user for a hand-labelled reference, or ask them to make one: at least 5 minutes of one
   match, as a CSV with `time_s,type,team`. Keep it in `build/`, never in git. Continue with steps 2
   to 5 meanwhile.
2. Add `ball_control(clip, config)`: one row per control with `team`, `track_id`, `start_frame`,
   `end_frame` and ball positions. Tests: short touch ignored; contested ball; unusable gap.
3. Add `possession_phases(clip, config)`. Tests: a short gap is bridged, a long one is not, and
   opposing control ends the phase.
4. Add `detect_passes` and `detect_turnovers` in the event format of plan 004. Tests: normal pass;
   track change at the same spot is no pass; dribble is no pass; pass into and within the final
   third, in both directions and after a change of ends.
5. Add `event_summary(clip, config)`: possession share, passes, passes into and within the final
   third, turnovers, median regain time and coverage. Add it to `run_analysis` as
   `results["events"]` and save `EventConfig` in `parameters`.
6. Write `tools/score_events.py`. It matches detected and labelled events of the same type and team
   within 1 second, one to one, and prints precision (how many detected events are right) and
   recall (how many real events were found). Tune on the first half of the labels only, then report
   the second half. Write both results here.
7. Document definitions and the **measured** accuracy in the README.

## Acceptance checks

- [ ] `pytest -q tests/test_events.py tests/test_analysis.py` passes.
- [ ] The test clip that gave 27:0 passes was checked against its footage; result written here.
- [ ] Precision and recall for passes on unseen labels are written here.
- [ ] A match-sized clip is processed in under 60 seconds.

## Stop and ask the user if

- Precision or recall for passes is below 60%. Show the numbers; the cause is probably team labels
  or ball detection, which this plan must not hide.
- No labelled reference exists. The code may be finished, but the status stays `in progress`.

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
