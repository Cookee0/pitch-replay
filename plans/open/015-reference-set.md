# 015: Reference set from real footage

- Status: not started
- Depends on: 014. The user must provide the clips and check the labels.
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

One command shows whether a change made teams, ball position and possession better or worse on real
footage. Plan 006 uses the same labels to measure passes.

## Not included

- Training a model.
- Committing footage, frames or labels.

## Background

- Unit tests use generated pictures. They did not notice that real passes were counted 27 to 0
  (mistake M-001) or that yellow and green shirts were misread (mistake M-006).
- `boxes.parquet` in a clip folder links each `track_id` to a box in the footage.

## Files

- Create: `tools/score_reference.py`, `tests/test_score_reference.py`, `docs/reference-set.md`.
- Change: `INDEX.md`, `plans/open/006-possession-and-passes.md` if the label format changes.
- Leave alone: everything in `src/`.

## Definitions

The folder is **outside the repository**, because `build/` is missing in other worktrees. Its path is in
the environment variable `PITCH_REPLAY_REFERENCE`. Per clip:

```
<name>/video.mp4
<name>/players.csv      frame,x,y,team        foot position in image pixels; home, away or referee
<name>/ball.csv         frame,x,y             centre in image pixels; empty x,y = not visible
<name>/possession.csv   start_s,end_s,team    home, away or none
<name>/events.csv       time_s,type,team      pass, failed_pass or turnover, used by plans 006 and 021
```

- Aim for four clips of 30 to 60 seconds: different kits including green or yellow, different stadiums,
  and one with many camera cuts. Label players and ball in one frame per second. `events.csv` needs at
  least 5 minutes in total; plan 006 explains why. Plan 021 needs at least 100 pass attempts, 20 of them
  failed, from two matches. An intercepted pass gets both a `failed_pass` and a `turnover` line.
- "Home" and "away" of the extraction can be swapped. Test both assignments per clip, use the better one
  for **all** measures of that clip and print which one it was.

Measures, per clip and in total, always with the number of labels:

- **Player found**: share of labelled players with a box whose bottom centre is within 30 pixels at
  1920 pixels width, scaled for other widths. Match one to one.
- **Team correct**: share of found home and away players with the right role.
- **Ball found**: share of visible labelled balls with a ball box within 20 pixels, scaled likewise.
- **False ball**: share of labelled frames without a visible ball that still have a ball box.
- **Possession correct**: share of labelled time in which `stats.possession` names the right team.
  Print separately how often it is unknown.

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

1. Write `docs/reference-set.md`: the format, how to label, and what to do with unclear cases.
2. Write the measures as functions on tables, with tests from small hand-made tables. Include swapped
   teams, an invisible ball, missing files and zero labels, which must give `None`.
3. Write the command: `python tools/score_reference.py [--clip NAME] [--save FILE] [--compare FILE]`. It
   extracts each clip into `build/reference/`, prints the measures and compares them with a saved run.
   It uses saved extractions only if code and settings are unchanged.
4. Ask the user for clips. You may prepare label suggestions from the extraction, but the user must
   correct them. Mark suggestions clearly, because uncorrected ones would measure nothing.
5. Run it on the current code. Write the results here as the starting point.
6. Add to `AGENTS.md`: plans that change `extract/` or possession must run it before and after.

## Acceptance checks

- [ ] `pytest -q tests/test_score_reference.py` passes.
- [ ] Results for at least two real clips with user-checked labels are written here.
- [ ] Running it twice without changes gives identical results.
- [ ] `git status` shows no footage, frames or labels.

## Stop and ask the user if

- There are no clips or no checked labels yet. The tool may be finished, but the status stays
  `in progress`.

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
