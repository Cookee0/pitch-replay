# 000: Title

Copy this file to `plans/open/NNN-short-description.md`, using the next free three-digit number
(001 to 999), and add the plan to [INDEX.md](../INDEX.md). Never reuse a number. The status
is stored only in the plan: `not started`, `in progress`, `blocked` or `done`. When it is `done` and
every acceptance check is ticked, move the file to `plans/done/` (`git mv`) and update its link in INDEX.md.

Write for a developer who knows nothing about earlier conversations. Use exact file names,
function names, numbers and commands. Avoid words such as "appropriate" or "properly".

- Status: not started
- Depends on: none
- Before starting: read [AGENTS.md](../AGENTS.md), [decisions](../docs/decisions.md) and
  [mistakes](../docs/mistakes.md).

## Goal

What the user can do afterwards that they cannot do now, in two or three sentences.

## Not included

What somebody might expect here but must not build.

## Background

How the relevant code works today, with file and function names.

## Files

- Change: existing files likely to be touched.
- Create: new files, including tests.
- Leave alone: files that must not change.

## Definitions

Exact formulas, names, units, limits and edge cases.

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

1. One small change. Name the failing test to write first, then the code to write.

## Acceptance checks

- [ ] A command to run, and the result it must give.

## Stop and ask the user if

- A condition under which continuing would be guessing.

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
