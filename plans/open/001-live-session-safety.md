# 001: Live session safety

- Status: in progress
- Depends on: nothing open. The live streaming work is finished and committed (f831a07).
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

A 90-minute stream can be recorded without losing the match. After a crash, a stall or a lost
connection, everything received so far can still be analysed without detecting it again.

## Not included

- Statistics during the match (decision D-001).
- Faster detection. That is plan 002.

## Background

State on 2026-12-17; check it again, because another agent was editing this code.

- `run_live` in `extract/live.py` opens a `LiveSource`, detects batches and keeps the results in
  the list `rows`. Only when the stream ends does it set `config.detections` and call `run_extract`.
- `LiveSource.frames(timeout_s=30.0)` ends silently after 30 seconds without frames.
- FFmpeg copies the raw stream to `live-recording.ts`. At the end `_remux` makes an MP4.
- `run_extract` uses `config.detections` but does not write them to the cache.
- `live` requires `--pitch-weights`, so it cannot start today: the project has no such file. Plan 012
  will create a `calibration.json` from the finished recording instead.
- The tests for this plan do not exist yet. The user deleted an earlier attempt on purpose, including
  `tests/extract/test_live.py`. Do not restore it from Git; write new tests from the steps below.

## Files

- Change: `src/pitch_replay/extract/live.py`, `src/pitch_replay/cli.py`,
  `tests/test_cli.py`, `README.md`.
- Create: `src/pitch_replay/extract/live_store.py`, `tests/extract/test_live.py`,
  `tests/extract/test_live_store.py`.
- Leave alone: `stats.py`, `renderer.py`, `viewer.py`, `extract/teams.py`.

## Definitions

Session folder, inside the output folder:

```
live/
  session.json
  part-001/recording.ts
  part-001/detections-00001.parquet
  part-002/...
```

- A **part** is one connection. A reconnect starts a new part. Its frames count from 0 again.
- `session.json` holds `session_version: 1`, `state` (`recording`, `complete` or `failed`),
  `detect_stride`, and per part `width`, `height`, `fps`, `received`, `detected`, `dropped`.
- Never save the stream URL: it can contain a key or passphrase.
- A detection chunk has exactly the columns in `detect.DET_COLUMNS` and covers about 30 seconds.

## Check this plan first

Do this before changing any code, and write the result here.

- [x] Every plan listed under "Depends on" has the status `done`; other conditions there are met.
- [x] The files and functions named in this plan exist and work as described in "Background".
- [x] No other agent is changing the same files.
- [x] The steps still lead to the goal, and every acceptance check can be carried out.

You may correct outdated names, paths and numbers yourself. **Stop and ask the user** if the goal, a
definition or an acceptance check would have to change.

- Checked on / at commit: 2026-12-17, base commit 9f7e198 (main, clean).
- Corrections made to this plan: none needed. Checked: `run_live`, `LiveSource.frames(timeout_s=30.0)`,
  `_remux`, `live-recording.ts` and the `--pitch-weights` requirement are as described. `config.detections`
  is filtered but never cached (`pipeline.py`, `detections()`). `tests/extract/test_live.py` does not
  exist. The only other worktree (`016-ci-pipeline`) is already merged and does not touch these files.
  Test baseline before the work: 375 passed, 0 failed, 7 deselected (AGENTS.md says 377; cause of the
  difference not established, not part of this plan).

## Steps

1. Create `LiveStore` in `live_store.py` with `start_part(width, height, fps)`,
   `append(detections)`, `update(stats)`, `finish(state)` and `load_detections(part)`. Write each
   file to a temporary path and then replace. Tests: round trip; an empty chunk keeps its columns;
   a leftover temporary file is ignored; no URL text appears in `session.json`.
2. Use `LiveStore` in `run_live`. Save a chunk every 30 seconds and in `finally`. Test with a fake
   detector that raises after several batches: the earlier chunks must be loadable.
3. Make `--pitch-weights` optional for `live`. Without it, save the session, make the MP4, print the
   `live-finish` command and stop. Add the command `live-finish FOLDER` with either
   `--calibration FILE` or `--pitch-weights FILE`. It loads the saved detections,
   makes the MP4 if it is missing and calls `run_extract`. `live` must use the same function after the stream.
   Test: it works on a session whose state is still `recording`, and the detector is never called.
4. Compare the frame count of the MP4 with `received`. If they differ by more than one frame,
   stop with an error naming both numbers, because detections would be drawn on wrong frames.
   A crashed session has no final `received`: use the highest detected frame as a lower bound.
   For Ctrl+C and `--max-seconds`, let FFmpeg finish (send `q`) and keep counting until its output
   ends. Killing it first makes the two numbers differ for no real reason.
5. Add `--stall-timeout` (default 30 seconds). On a stall or lost connection, finish the part, then
   wait for a new connection up to `--reconnect-timeout` (default 900 seconds, longer than the
   usual wait in one half). Ctrl+C ends the session. Print each change of state.
6. Analyse each part into its own folder `part-001/clip` and so on. Do not join parts with
   different size or frame rate. Joining equal parts is optional and needs a decision entry.
7. Before recording, print free disk space. Warn below 20 GB: at 6 Mbit/s, 90 minutes need about
   4 GB, and the MP4 copy needs the same again.
8. Document both commands and recovery in the README.

## Acceptance checks

- [ ] `pytest -q tests/extract/test_live.py tests/extract/test_live_store.py` passes.
- [ ] Stream a local test video to the command, kill the Python process, run `live-finish`:
      a valid clip appears and no detection runs.
- [ ] Stop and restart the sender: two parts exist and both can be loaded.
- [ ] `session.json` and the console output contain no stream key.

## Stop and ask the user if

- The live code works differently from the background above.
- The MP4 and the decoded frame count regularly differ. Aligning them needs a design decision.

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
