# 019: Team colours that stay fixed between blocks

- Status: done
- Depends on: 003. Plan 023 supplies the bar colours; this plan works without it.
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

Short pieces of one match can be analysed one after another, and "home" is the same team in all of them.
Today each piece would choose its teams again.

"Home" also gets a meaning that can match the broadcast: the team whose colour is on the left of the
scoreboard. The colours of the two scoreboard bars are supplied by plan 023. Without them, "home" is only a
provisional label (the team further left when the kits are learned) and is marked as such.

## Not included

- Recognising club names or single players.
- Finding the scoreboard or its bars in the picture, and clicking on them. That is plan 023; here the two
  bar colours arrive as numbers.
- Changing the roles that a normal `extract` assigns.

## Background

- `assign_roles` in `extract/teams.py` finds two kit colours with KMeans over all tracks of the clip. It
  calls the team further left in the first second "home". In a later block, or after half-time, that can
  be the other team.
- It needs at least 6 coloured tracks and enough support for both kits. A 20-second block with a close-up
  often has fewer, and everyone becomes `unknown`.
- Goalkeepers join the team that stands on their side on average. In a short block this average follows
  the ball and says little.
- The team further left is not the broadcast's home team: the coin toss decides which side the home team
  starts on, so that rule matches the scoreboard in about half of all matches. It only keeps the label
  consistent.
- The bar next to a club name on a broadcast often shows the club colour, not the kit worn that day.
- Kit colours are difficult; read mistake M-006 first.

## Files

- Change: `extract/teams.py`, `tests/extract/test_teams.py`, `docs/extract.md`.
- Create: nothing.
- Leave alone: `extract/pipeline.py`, `track_colours`, the colour limits at the top of `teams.py`.

## Definitions

```python
@dataclass(frozen=True)
class Kits:
    home: tuple[float, float, float]  # median L, a, b
    away: tuple[float, float, float]
    home_spread: float  # median distance of the team's tracks to its KMeans centre
    away_spread: float
    tracks: int  # tracks used for learning
    # True only if set by scoreboard colours or by the user
    home_confirmed: bool = False
```

- **Enough evidence** to learn kits: at least 30 coloured tracks from at least 2 blocks, and the existing
  support and distance rules of `assign_roles` are met.
- Before that point roles are `unknown`. Blocks analysed earlier get their roles afterwards from saved
  colours; plan 020 does this.
- Kits are learned once and then stay fixed. Learning again happens only at the user's request, because a
  silent change would swap or mix the totals.
- **Provisional home** (the fallback): `learn_kits` calls the team with the lower mean x in the earliest
  block used for learning "home" and leaves `home_confirmed` False. It is the same rule as `assign_roles`
  uses today, so nothing changes for users who pick nothing.
- **Orientation**: `orient_kits(kits, left_bar, right_bar) -> Kits`. `left_bar` and `right_bar` are Lab
  colours (L, a, b). With distance d in Lab: `keep = d(home, left) + d(away, right)`, `swapped =
  d(home, right) + d(away, left)`. If `min < ORIENT_RATIO * max` and both bar colours are within
  `ORIENT_MAX_DELTA_E` of their assigned kit, the result has the home kit on the left bar and
  `home_confirmed=True` (swapped if needed). Otherwise it returns `kits` unchanged: ambiguous colours never
  become a guess. Start values `ORIENT_RATIO = 0.6`, `ORIENT_MAX_DELTA_E = 40`. **These two numbers are
  only guesses.** They were not measured on any real frame. Do not treat them as validated, and do not
  mark the plan done before step 6 has replaced them with measured values (or confirmed them) and the
  distances are written in this plan.
- **Goalkeeper side**: given as `home_side` ("left", "right" or `None`), the side of the goal the home team
  defends. With `None`, an odd-coloured track near a goal is `unknown`, not a guess.

## Check this plan first

Do this before changing any code, and write the result here.

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [x] The files and functions named in this plan exist and work as described in "Background".
- [x] No other agent is changing the same files.
- [x] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17, base commit 9e85f69 (worktree `plan/019-fixed-team-colours`).
  Plan 003 is `done`. `assign_roles` and `track_colours` exist as described. The open worktrees 004, 010
  and 011 do not touch `extract/teams.py` (004 and 011 have uncommitted edits to the shared log files only).
  Step 6 needs a real frame with a scoreboard; whether one exists in `demo-video/` is checked at step 6.
- Corrections made to this plan:
  - Baseline: the whole suite has 484 passed (AGENTS.md still says 377).
  - "At least 30 coloured tracks from at least 2 blocks": `learn_kits` has `min_tracks`, default
    `KIT_MIN_TRACKS = 30`, so the track count of the definition is enforced. It has no notion of blocks (the plan's
    signature has no such argument), so "from at least 2 blocks" is a precondition for the caller (plan 020), not
    checked in the function. The Definitions text is unchanged; the user is told about this split in the final
    message.

## Steps

1. Split `assign_roles` into finding the kits and giving roles, without changing any result. Test first:
   store the results of the existing test cases and compare them.
2. Add `learn_kits(colours, positions, pitch_length, pitch_width) -> Kits | None`. Tests: enough evidence;
   too few tracks; two equal kits; a referee in black must not become a kit.
3. Add `roles_from_kits(colours, positions, kits, home_side, pitch_length, pitch_width)`. It uses the same
   outlier, assistant and black-official rules as `assign_roles`. Tests: two blocks with the teams on
   opposite sides keep their names; a block with 3 players works; a keeper with and without `home_side`.
4. Add `swap(kits)`, which exchanges home and away and sets `home_confirmed=True` (the user decided), and
   conversion to and from a JSON dictionary (including `home_confirmed`; a file without the key means
   False).
5. Add `orient_kits`. Tests: bars in the same order as the kits; bars in the opposite order; two red kits
   (ambiguous, unchanged); a bar colour far from both kits (unchanged); the flag is set only when it
   decided. Roles from `roles_from_kits` follow the swapped kits.
6. Tune `ORIENT_RATIO` and `ORIENT_MAX_DELTA_E` on at least two real frames with a scoreboard (footage stays
   in `build/`, never committed). Write the measured distances in this plan.
7. Compare on the demo clip: learn from the whole clip, then assign block by block. Write down how many
   tracks get another role than in the normal extraction, and look at every one of them in the footage.
8. Describe the new functions in `docs/extract.md`.

## Acceptance checks

- [x] `pytest -q tests/extract/test_teams.py` passes, including the unchanged old cases.
- [x] `extract` on the demo clip gives identical roles before and after this plan.
- [x] `orient_kits` leaves two similar kits unchanged and never sets `home_confirmed` then.
- [x] Without bars, kits are provisional and `extract` gives identical roles before and after this plan.
- [x] Step 7: at least 95% of the observed player rows have the same role as in the normal extraction.

## Stop and ask the user if

- Step 7 fails and looking at the footage shows that the fixed kits are wrong, not the old result.
- No real frame with a scoreboard is available for step 6.
- The bar colour is further than `ORIENT_MAX_DELTA_E` from both kits on every real frame: the idea does not
  work for that broadcaster and needs its own decision.
- Light changes during a match make fixed kits unusable. Slow adaptation then needs its own decision.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / 2026-12-17.
- What was built: In `extract/teams.py`: `Kits` (with `to_dict`, `from_dict`), `swap`, `orient_kits`, `learn_kits`,
  `roles_from_kits`, and the constants `KIT_MIN_TRACKS`, `ORIENT_RATIO`, `ORIENT_MAX_DELTA_E`. `assign_roles` is split
  into `_candidates`, `_fit_kits`, `_home_cluster` and the shared `_classify`. 17 new tests in
  `tests/extract/test_teams.py`. A section "Fixed kits" in `docs/extract.md`. Nothing calls the new functions
  yet; plan 020 does.
- Differences from the plan, and why:
  - `learn_kits` has a parameter `min_tracks` (default `KIT_MIN_TRACKS` = 30). The "from at least 2 blocks" part of
    the plan's evidence rule cannot be checked inside it, because it knows no blocks; the caller counts them.
    (The first version defaulted to 6; the reviewer was right that this contradicted the definition.)
  - `assign_roles` does not call `roles_from_kits`. It keeps the KMeans labels and centres of its own clip, and
    both use the same `_classify`. Reason in D-024.
  - `orient_kits` does not look at `home_confirmed`: a user's decision (X key) could be overwritten by a later call.
    Documented in `docs/extract.md`; the caller must not call it after the user decided.
  - `roles_from_kits` has no `periods` argument (not in the plan's signature). The side of a goal comes from
    `home_side`.
- Step 6, real measurements (only one broadcast was available, `demo-video/demo.mp4`, DAZN Bundesliga, yellow
  against dark green; seven frames from 18:27 to 18:53 on the scoreboard clock showed the bars):
  - Bar colours (Lab, median over a strip of the bar without digits): left, yellow `(89.0, -10, 86)`; right, dark
    green `(28.4, -29.7, 14.3)`. They do not change between frames (L differs by 0.2).
  - Kits learned from the whole clip (80 tracks): home `(85.3, -18.8, 74.9)`, away `(40.5, -17.6, 0.6)`.
  - Distances: home kit to left bar 14.7; away kit to right bar 22.0; home kit to right bar 83.8; away kit to
    left bar 98.7. Sum for the right order 36.7, for the wrong order 182.5; ratio 0.201 (0.20 to 0.20 on all seven
    frames).
  - Result: both start values are confirmed with a wide margin and kept (D-025). They are not validated for any
    other broadcaster. All seven frames are the same match and the same bars, so they are one measurement, not
    seven independent ones.
- Step 7, demo clip (`extract` from cache, the clip has 87 tracks and 10094 rows; 80 tracks get a team or referee
  role): kits learned from the whole clip, roles assigned in blocks of 60, 150, 300 and 10000 frames, with
  `home_side` taken from where the home team stands in the block. Same result for every block length:
  9467 of 9796 observed rows (96.64%) have the same role as in the normal extraction. Four tracks differ
  (329 rows): tracks 14, 37 and 72 (home, home, away) and track 20 (home, one row), all now `referee`. Looked at in
  the footage: tracks 14, 37 and 72 are assistant referees in black with a flag on the touchline; track 20 has one
  row at the same place and time as track 14 (black, y = -33). The fixed kits are right and the normal extraction
  is wrong (M-016). The stop condition "fixed kits are wrong" does not apply.
- Real results of the acceptance checks:
  - `pytest -q tests/extract/test_teams.py`: 36 passed (19 old, 17 new, no old test changed).
  - Identical roles on 400 random scenarios (`assign_roles` before and after the split, with and without `cls`
    and periods): 0 differences.
  - `extract` on the demo clip with the original and the new `teams.py`, same environment and same cache:
    `frames.parquet` identical (10744 rows; roles home 4820, away 4761, referee 643, ball 520). This also covers
    "without bars, kits are provisional and roles are identical".
  - `orient_kits` leaves two similar kits unchanged and never sets `home_confirmed` then: tested with
    `test_two_red_kits_are_ambiguous_and_stay_unchanged` (bars in the middle between the kits).
  - Step 7: 96.64% (needs 95%).
  - `tools/check.py`: ends with "All checks passed." (501 tests passed; the first two runs failed only at
    `ruff format`, which also formats the code block in this plan, now fixed).
- Review: model Sonnet (the plan changes `extract/`), 2 rounds. Round 1: CHANGES NEEDED, one blocking finding:
  `learn_kits` defaulted to 6 tracks, which contradicted the 30-track definition. Accepted and fixed (default
  `KIT_MIN_TRACKS`, new test). Round 2 (new review): PASS, no blocking findings. Smaller findings: (a) the
  `check.py` result was missing: now recorded above; (b) `orient_kits` ignores `home_confirmed`: known and
  documented, plan 020 must not call it after the user decided; (c) `roles_from_kits` gives a goalkeeper-class
  track a team by the sign of its x at any position, as `assign_roles` does: not changed, the behaviour is the
  same as before and `home_side=None` still gives `unknown`; (d) numbering gaps and collisions of D/M entries:
  renumber at the merge. The reviewer could not re-run the footage steps 6 and 7; they stay the author's
  measurements and need the user's look at the pictures.
- Decisions added to docs/decisions.md: D-024, D-025.
- Mistakes added to docs/mistakes.md: M-015, M-016.
- INDEX.md updated: yes (the `teams.py` line).
- Left open: the thresholds on more broadcasters; the assistant-referee error of the normal extraction (M-016);
  the numbers D-024, D-025, M-015, M-016 were checked against main on 2026-12-17 (plan 004 merging there takes D-023 and M-012 to M-014); plan 011 also holds D-023 and M-012 uncommitted, so whichever of 011 and 019 merges second renumbers again.
