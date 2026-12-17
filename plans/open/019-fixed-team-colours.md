# 019: Team colours that stay fixed between blocks

- Status: not started
- Depends on: 003
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

Short pieces of one match can be analysed one after another, and "home" is the same team in all of them.
Today each piece would choose its teams again.

## Not included

- Recognising club names or single players.
- Changing the roles that a normal `extract` assigns.

## Background

- `assign_roles` in `extract/teams.py` finds two kit colours with KMeans over all tracks of the clip. It
  calls the team further left in the first second "home". In a later block, or after half-time, that can
  be the other team.
- It needs at least 6 coloured tracks and enough support for both kits. A 20-second block with a close-up
  often has fewer, and everyone becomes `unknown`.
- Goalkeepers join the team that stands on their side on average. In a short block this average follows
  the ball and says little.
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
```

- **Enough evidence** to learn kits: at least 30 coloured tracks from at least 2 blocks, and the existing
  support and distance rules of `assign_roles` are met.
- Before that point roles are `unknown`. Blocks analysed earlier get their roles afterwards from saved
  colours; plan 020 does this.
- Kits are learned once and then stay fixed. Learning again happens only at the user's request, because a
  silent change would swap or mix the totals.
- **Goalkeeper side**: given as `home_side` ("left", "right" or `None`), the side of the goal the home team
  defends. With `None`, an odd-coloured track near a goal is `unknown`, not a guess.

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

1. Split `assign_roles` into finding the kits and giving roles, without changing any result. Test first:
   store the results of the existing test cases and compare them.
2. Add `learn_kits(colours, positions, pitch_length, pitch_width) -> Kits | None`. Tests: enough evidence;
   too few tracks; two equal kits; a referee in black must not become a kit.
3. Add `roles_from_kits(colours, positions, kits, home_side, pitch_length, pitch_width)`. It uses the same
   outlier, assistant and black-official rules as `assign_roles`. Tests: two blocks with the teams on
   opposite sides keep their names; a block with 3 players works; a keeper with and without `home_side`.
4. Add `swap(kits)`, which exchanges home and away, and conversion to and from a JSON dictionary.
5. Compare on the demo clip: learn from the whole clip, then assign block by block. Write down how many
   tracks get another role than in the normal extraction, and look at every one of them in the footage.
6. Describe the new functions in `docs/extract.md`.

## Acceptance checks

- [ ] `pytest -q tests/extract/test_teams.py` passes, including the unchanged old cases.
- [ ] `extract` on the demo clip gives identical roles before and after this plan.
- [ ] Step 5: at least 95% of the observed player rows have the same role as in the normal extraction.

## Stop and ask the user if

- Step 5 fails and looking at the footage shows that the fixed kits are wrong, not the old result.
- Light changes during a match make fixed kits unusable. Slow adaptation then needs its own decision.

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
