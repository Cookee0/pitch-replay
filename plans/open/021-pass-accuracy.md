# 021: Pass accuracy

- Status: not started
- Depends on: 006, 015
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

The user sees what percentage of a team's passes arrived, together with the number of attempts it is based
on. The error of this percentage was measured on real footage before it is shown.

## Not included

- Accuracy per player (D-002), crosses, long balls or expected passes.
- Matching the official definition exactly. Data providers judge intention by eye; we cannot.

## Background

- Plan 006 detects successful passes and turnovers, and explicitly leaves accuracy out.
- A failed pass is harder to see than a successful one. The ball can be intercepted, go out of play or
  leave the picture. A tackle is also a turnover, but not a failed pass.
- The ball has no height: the position of a ball in the air is wrong. Long balls, which fail more often,
  are therefore measured worst. The result is probably **too high**; step 5 measures by how much.

## Files

- Change: `src/pitch_replay/events.py`, `src/pitch_replay/live_totals.py` (if plan 020 is done),
  `tools/score_events.py`, `tests/test_events.py`, `docs/reference-set.md`, `README.md`.
- Create: nothing.
- Leave alone: `stats.py`, everything in `extract/`.

## Definitions

All names and values come from `EventConfig` of plan 006.

- **Completed pass**: a pass as defined in plan 006.
- **Failed pass**, event type `failed_pass`, team = the passing team, one of:
  - *intercepted*: control of one team is followed by control of the other within `max_pass_s`, the ball
    moved at least `min_pass_m` in between, and no unusable frame lies between them;
  - *out of play*: after control the ball moved at least `min_pass_m` and was then seen more than 0.5 m
    outside the pitch within `max_pass_s`.
- **Tackle or lost ball**: a turnover with less ball movement than `min_pass_m`. Not a pass attempt.
- **Unresolved**: control ended, the ball moved at least `min_pass_m`, and nothing above applies, for
  example because the picture changed. Counted and reported, but not part of the percentage.
- **Pass accuracy** = completed / (completed + failed). `None` with fewer than 10 attempts.
- **Unresolved share** = unresolved / (completed + failed + unresolved).

Shots and clearances are counted as failed passes if they match. Report this limit in the README.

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

1. Ask for labels early: `events.csv` needs the type `failed_pass`. Plan 015 describes it. At least 100
   labelled attempts with at least 20 failed ones, from at least two matches.
2. Add `detect_failed_passes(clip, config)` and the unresolved count. Tests: interception; ball over the
   touchline; tackle at the same spot; camera cut during the pass; ball lost from view.
3. Make sure no moment counts twice: one control ends in at most one of completed, failed, tackle or
   unresolved. Test it on the synthetic clip for every control.
4. Add accuracy, attempts and unresolved share to `event_summary`.
5. Extend `tools/score_events.py`: precision and recall for `failed_pass`, and the difference between
   measured and labelled accuracy per team. Tune on half of the labels, report on the other half. Write
   both results here, with the direction of the error.
6. Only if the acceptance limit is met: add `pass_accuracy`, `pass_attempts` and `unresolved_share` to
   `totals.json`. Otherwise leave it out of every display and write the reason here.
7. Document the definition and the **measured** error in the README.

## Acceptance checks

- [ ] `pytest -q tests/test_events.py` passes.
- [ ] On unseen labels, the accuracy of each team is within 7 percentage points of the labelled one.
- [ ] Precision, recall and unresolved share on unseen labels are written here.

## Stop and ask the user if

- There are not enough labels. The code may be finished, but the status stays `in progress`.
- The limit of 7 percentage points is missed, or the unresolved share is above 30%. Offer: show only
  completed passes, or show the percentage with a clear warning.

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
