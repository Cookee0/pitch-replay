# 010: Event model research

- Status: in progress; step 5 waits for the user (tagged footage)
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

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
      (Depends on: none.)
- [x] The files and functions named in this plan exist and work as described in "Background".
      (No code is involved. `tracking.py`/stats facts in Background were not needed. `docs/decisions.md` and `INDEX.md`
      exist. Plan 006 defines the 60% line for precision and recall only as a stop condition for passes; there is no
      other definition of precision and recall there except the one in step 6.)
- [x] No other agent is changing the same files. Plans 001, 003 and 016 have worktrees; none of them lists
      `docs/event-model-research.md`. All plans touch `INDEX.md` and the two logs, so numbers are checked at merge.
- [ ] The steps still lead to the goal, and every acceptance check can be carried out. Steps 4 and 5 and the
      third acceptance check's "measured" part need the user; see "Left open".

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17 / 9f7e198
- Corrections made to this plan: none to the text of the steps.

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

## To do for the user (step 5)

Open since 2026-12-17. The worktree `..\pitch-replay-worktrees\010-event-model-research` and its `build/`
folder (T-DEED code, checkpoint, environment `build/tdeed-env`) stay in place until this is done.

- [ ] **Provide footage.** A whole match or several stretches of at least 10 minutes each, from the same kind of
      source the project uses. Say where the files are. They are never committed.
- [ ] **Tag the events.** Watch each stretch once and write down **every** tackle, header, shot and cross in it,
      one per line, `mm:ss, type` counted from the start of the stretch (type: `tackle`, `header`, `shot`,
      `cross`). Do not tag only the clear ones: the model's false alarms are counted against the list, so a
      missing tag looks like a model error. If you are unsure, add `?` after the type.
- [ ] **Decide the amount.** The plan asks for at least 20 per type. Tackles are rare (about 8 per match in the
      SoccerNet data), so 20 would need two to three matches. Suggested: one match or two halves, and report
      tackles as "too few to judge". Reply "accept" or "20 per type".

Then the agent: converts the footage to 25 fps, runs T-DEED with batch size 1, matches detections to the tags
within 1 second, reports precision and recall per type plus speed and memory, writes the final recommendation,
starts the plan review, and moves the plan to `plans/done/`.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / not finished.
- What was found: see [docs/event-model-research.md](../../docs/event-model-research.md). Short version: the only
  public family that covers the project's four events is T-DEED (GPL-3.0 code, 12 ball classes). Its reported AP
  is 67 to 76 for headers, shots and crosses, and **1.21 for tackles**. No source states a licence for the weights,
  and the training data is under the SoccerNet NDA, whose text could not be read automatically.
- Differences from the plan, and why: steps 1 to 4 and the written part of step 6 are done. The user approved the
  download on 2026-12-17; the checkpoint and code are in the ignored `build/` of the worktree, in a separate
  environment. Speed and memory were measured on one 27-second demo clip (section 3.2 of the document). Step 5
  (accuracy on tagged footage) is not started because it needs the footage and tags. The recommendation is
  therefore provisional.
- Real results of the acceptance checks: none ticked yet.
  - Every claim has a link and the date 2026-12-17: written; to be confirmed by the review.
  - Measured results are separated from reported ones: the document has "3.1 Reported" and "3.2 Measured here
    (none)".
  - `git status` shows documents only: to be run before the review.
- Decisions added to docs/decisions.md: D-017.
- Mistakes added to docs/mistakes.md: none. (A first PDF fetch returned binary and no numbers; I extracted the text
  locally instead. That is a tooling detail, not a project rule.)
- INDEX.md updated: yes, link to the new document.
- Left open: footage and tags for step 5 (the plan asks for 20 per type; tackles would need 2 to 3 matches, so
  the amount is the user's decision). Then the final recommendation, the review and moving the plan to
  `plans/done/`. Use: private only, no distribution (user, 2026-12-17).
