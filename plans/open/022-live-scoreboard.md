# 022: Live scoreboard on the second screen

- Status: not started
- Depends on: 020. Plan 021 is optional; without it the row for pass accuracy is missing.
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

The user starts one command, watches the match on one screen and sees the match statistics since kick-off on
the other. The numbers update by themselves, about every 20 seconds.

## Not included

- Drawing players or the pitch live. The user chose a statistics board, not a live replay (D-021).
- A web page, a phone view or alerts.
- Recognising kick-off and half-time automatically.

## Background

- Plan 020 writes `<output>/live/analysis/totals.json` and reads `marks.json`. The scoreboard only reads
  and writes these small files. It can crash or be closed without affecting the recording.
- `viewer.py` shows how the project opens a resizable pygame window. Text drawing is in `renderer.py`
  (`Renderer._text`), readable team colours in `colours.display_colours`.
- `session.json` has `received` and `updated_at` per part (plan 018).
- Windows does not let a file be replaced while another process has it open (see plan 018). Read a file
  completely, close it, then interpret it. If reading fails, keep the last numbers and try again.

## Files

- Change: `cli.py`, `README.md`, `tests/test_cli.py`.
- Create: `src/pitch_replay/scoreboard.py`, `tests/test_scoreboard.py`.
- Leave alone: `renderer.py`, `viewer.py`, `extract/live.py`, `extract/live_analysis.py`.

## Definitions

Sketch:

```
  2nd half  62:14                          45 s behind
                     HOME          AWAY
  Possession          54%           46%
  Passes              312           241
  Passes per min      6.9           5.3
  Pass accuracy       84%           79%      provisional
  ---------------- last 10 minutes ----------------
  Possession          61%           39%
  Passes               58            31

  Measured: 81% of playing time
```

- Unknown values appear as a dash, never as 0.
- **Match clock**: time since the kick-off mark; the second half starts at 45:00. Without a kick-off mark
  it shows "since stream start" instead of a half.
- **Behind**: the age defined in plan 020. Above 120 s it is shown in a warning colour. If `totals.json` was
  not updated for 120 s, show "analysis stopped".
- While `home_confirmed` in `totals.json` is false, the team names carry the note "provisional". It is
  true after `pick-bars` (plan 023) decided or after the user pressed **X**.
- Before the teams are known: "learning team colours", and no numbers per team.
- Keys: **K** sets the next mark (kick-off, half-time, second half, full time), **Backspace** removes the
  last one, **Left/Right** move it by 5 s, **X** swaps home and away, **F** full screen, **Esc** closes.
- A mark is stored as part and frame: `received + (now - updated_at) * fps` at the time of the key press.
- Names come from `--home NAME --away NAME`; default "Home" and "Away".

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

1. Write `scoreboard_image(totals, marks, session, now, size, names)`. It only draws and has no access to
   files. Tests: all values present; all unknown; teams unknown; old data; text stays inside the picture
   at 1920x1080, 1280x720 and 800x600.
2. Write the window loop with file reading once per second and the keys. Tests with the dummy video driver:
   a half-written or locked `totals.json` does not end the program; each key changes `marks.json` as
   defined.
3. Add the command `pitch-replay scoreboard FOLDER [--home NAME] [--away NAME]`. It works without the
   extract extra and also on a finished session.
4. Add `live ... --scoreboard --point-weights FILE`. It switches blocks on (plan 018) and starts
   `live-analyse` and `scoreboard` as separate processes. If one of them ends, `live` prints it and
   **continues recording**. Ctrl+C ends the recording, lets the analysis finish its waiting blocks, and
   leaves the window open. Reject `--scoreboard` without weights before opening the stream.
5. Test step 4 with fake child programs written in Python (see mistake M-005), including a child that
   crashes at once.
6. Explain in the README: setup in OBS, the keys, what "measured" means, and why totals are lower than
   official ones.
7. Show the user a screenshot and change the layout as they wish.

## Acceptance checks

- [ ] `pytest -q tests/test_scoreboard.py tests/test_cli.py` passes.
- [ ] Kill the analysis and then the scoreboard during a stream: the recording continues, and starting both
      again shows the correct totals.
- [ ] The user has seen and accepted the layout.
- [ ] The user has watched at least one real half with it. Dropped frames, the largest delay and the measured
      share are written here, next to the official possession and pass numbers if the user has them.

## Stop and ask the user if

- The real half shows numbers that contradict what the user saw. Do not hide it by changing limits.
- The recording drops frames only while the scoreboard runs.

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
