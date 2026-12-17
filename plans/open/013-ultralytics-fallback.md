# 013: Fallback: private project with Ultralytics

- Status: blocked. Start only if the gate in [plan 012](012-automatic-pitch-calibration.md) failed
  **and** the user confirms this plan.
- Depends on: 012 with the status `blocked`
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

If PnLCalib is not good enough, the project moves to a private repository and uses a pitch model that
runs with Ultralytics, so that calibration still works without hand-placed keyframes.

## Not included

- Replacing RF-DETR for players and the ball.
- Making the repository private before the user has chosen a licence route in step 1.

## Background

- `KeypointModelMapper` in `extract/auto_pitch.py` already runs an Ultralytics model, and
  `--pitch-weights` selects the file. Ultralytics is imported only when used. It is not installed.
- **Ultralytics is only the framework. A trained pitch model is still needed**, and the project has
  none. Its points must match `DEFAULT_KEYPOINT_NAMES` (32 points) or need their own name list.
- **Private does not remove the licence question.** Ultralytics is AGPL-3.0. Its licensing pages
  (<https://www.ultralytics.com/license>, checked 2026-12-17) say the free route means open-sourcing
  the whole project, and that private or internal applications need its paid Enterprise License. The
  AGPL text itself ties source obligations mainly to distribution and network use. This is not legal
  advice; the user decides.
- **This repository cannot simply be switched to private.** `Cookee0/pitch-replay` is a fork of the
  public `Sujar-Henry/pitch-replay`, and GitHub does not allow changing the visibility of a fork
  (<https://docs.github.com/en/pull-requests/reference/forks>). A new private repository is needed.
  Everything already pushed to the public fork stays public until the fork is deleted, and copies may
  exist.
- The original project is MIT. Its copyright and licence notice must stay in the private copy.

## Files

- Change: `pyproject.toml`, `uv.lock` (new optional extra), `extract/auto_pitch.py`,
  `tests/extract/test_auto_pitch.py`, `docs/dependencies.md`, `docs/extract.md`, `README.md`.
- Leave alone: `LICENSE`, everything from plan 012 that works.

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

1. Show the user the gate results of plan 012 and these choices. Continue only with an answer:
   a) keep everything open source under AGPL terms, without going private;
   b) private with an Enterprise License; ask Ultralytics for the price and terms;
   c) private and personal use without that licence, knowing that Ultralytics' pages say otherwise;
   d) stay with manual calibration.
2. Find a pitch model **before** changing the repository. Candidates from a first search, licences and
   quality **not verified**: the 32-point model in
   <https://github.com/DesusLove/Football-PitchVision> and the 29-point `Soccana_Keypoint` model by
   Adit-jain on Hugging Face. Record the licence of weights and training data for each.
3. Test the best candidate in a separate environment in `build/`, with exactly the gate from plan 012,
   step 3. If it is not better than PnLCalib, stop: going private would gain nothing.
4. For b) or c): the user creates an empty private repository. Give them the commands to copy all
   branches into it and to change `origin`. **Do not create, push or delete repositories without a
   separate, explicit confirmation for each action.** Deleting the public fork is the user's choice.
5. Add an optional extra `ultralytics` in `pyproject.toml`, never in the base dependencies (D-006).
   Check that it does not change the versions of torch, torchvision or opencv-python: rfdetr 1.7.1
   fails with torch 2.16 (see M-007).
6. Fix the known slow spots in `KeypointModelMapper.map_frames`: it runs on every frame and copies the
   whole result list once per shot. Better: let the model create a `calibration.json` through
   `auto_calibrate` from plan 012, with this model as the point detector.
7. Add the licence entry to `docs/dependencies.md` and state the obligations in the README.

## Acceptance checks

- [ ] The user's choice from step 1 is recorded as a decision.
- [ ] The candidate passed the gate, with its numbers written below.
- [ ] If private: `git remote -v` shows only the private repository, and
      `gh repo view --json visibility` reports `PRIVATE`.
- [ ] The viewer still installs and runs without the new extra.

## Stop and ask the user if

- The gate in plan 012 passed. Then this plan is not needed.
- The licence of a pitch model is missing or unclear.
- Any step would publish, push or delete something.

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
