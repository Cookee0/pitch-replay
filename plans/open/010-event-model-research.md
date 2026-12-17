# 010: Event model research

- Status: not started
- Depends on: none. Tags from plan 008 help with testing.
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

A clear recommendation, backed by sources, on whether a trained model can find tackles, headers,
shots and crosses in this project's footage, and whether its licences allow it.

## Not included

- Adding a model, a dependency or product code. This plan produces a document only.
- Training a model.

## Background

- The tracking data has no ball height and no body pose. A model must look at the video.
- This research area is called "action spotting". The SoccerNet datasets and challenges are a
  starting point. Check every statement about them; nothing here has been verified.
- The target PC has an RTX 2080 with 8 GB. Analysis may run after the match.
- GPL and AGPL dependencies are allowed in optional extras (decision D-006). They are not a reason to
  reject a candidate, but state their consequences for distribution. Code, weights and training data
  can each have a different licence.

## Files

- Create: `docs/event-model-research.md`. Experiments stay in `build/`.
- Change: `INDEX.md`, `docs/decisions.md`.
- Leave alone: `pyproject.toml`, `uv.lock`, everything in `src/`.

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

1. Find at least three candidates with public code **and** weights. Open the original repository,
   paper and licence files. Do not rely on summaries.
2. For each, record: link and date checked; recognised events; licence of code, weights and data;
   reported accuracy and the test data; video requirements; memory needs; last update.
3. Remove candidates whose licence forbids the user's purpose, for example a ban on commercial use if
   that is planned, and state why. GPL or AGPL alone is not such a reason. An unclear or missing
   licence counts as "not allowed until clarified".
4. Ask the user before downloading weights or running foreign code. If they agree, use a separate
   environment in `build/`, not the project's `.venv`.
5. Test the best candidate on footage the user provides, against at least 20 tagged events per type.
   Report precision and recall, as defined in plan 006, plus speed and memory.
6. Write the recommendation: use it, use it only to **suggest** tags that the user confirms, or
   stay with manual tagging. If it is worth building, write the next numbered plan.

## Acceptance checks

- [ ] Every claim in the document has a link and the date it was checked.
- [ ] Measured results are clearly separated from results reported by authors.
- [ ] `git status` shows changes to documents only.

## Stop and ask the user if

- A dataset or model requires signing an agreement or creating an account.
- Anything would upload footage to an external service.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished:
- What was found:
- Differences from the plan, and why:
- Real results of the acceptance checks:
- Decisions added to docs/decisions.md:
- Mistakes added to docs/mistakes.md:
- INDEX.md updated:
- Left open:
