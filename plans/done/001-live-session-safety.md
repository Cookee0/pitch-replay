# 001: Live session safety

- Status: done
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

- [x] `pytest -q tests/extract/test_live.py tests/extract/test_live_store.py` passes.
- [x] Stream a local test video to the command, kill the Python process, run `live-finish`:
      a valid clip appears and no detection runs.
- [x] Stop and restart the sender: two parts exist and both can be loaded.
- [x] `session.json` and the console output contain no stream key.

## Stop and ask the user if

- The live code works differently from the background above.
- The MP4 and the decoded frame count regularly differ. Aligning them needs a design decision.

## Outcomes and decisions

Fill this in **while** working, not afterwards.

- Started / finished: 2026-12-17 / 2026-12-17.
- What was built: `extract/live_store.py` (`LiveStore`: create, open, start_part, append, update, finish,
  load_detections, all files written to a temporary path and replaced). In `extract/live.py`: `run_live`
  saves a chunk every 30 s and in `finally`, handles stalls and lost connections (parts, reconnect wait),
  warns about disk space; `finish_live` analyses every part into `part-NNN/clip` from saved data;
  `check_frame_count`; `ensure_video`; `safe_url` and `redact`; `LiveSource.stop()` (sends `q`, keeps
  counting). CLI: `live` with optional `--pitch-weights`, `--stall-timeout`, `--reconnect-timeout`, and the
  new `live-finish`. README section rewritten. 41 new tests (375 before, 416 now).
- Differences from the plan, and why:
  - Step 6: parts are not joined (decision D-015); each part always gets its own `part-NNN/clip`.
  - A session that has parts is never overwritten, a session with no parts may be replaced. Otherwise a
    failed first connection would block the next try. The detector is loaded before the session is
    created, so a bad weights file does not block it either.
  - `finish_live` collects errors per part and raises one error at the end, so one bad part does not hide
    the others. A part without frames is skipped.
  - `finish_live` uses the session's `detect_stride` for tracking; otherwise interpolation would be wrong.
  - `LiveSource` now has `stdin=PIPE` (for `q`) and its error messages show only `safe_url`. The old
    message printed the full URL, including a passphrase.
  - The part folder must exist before FFmpeg starts; found by a test.
- Real results of the acceptance checks (Windows, real FFmpeg and SRT with a passphrase, 960x540 at 10 fps,
  helper scripts in the scratchpad, not in the repository):
  - Tests: `tools/check.py --fix` ends with "All checks passed.": 417 passed, 7 deselected (after the review fix).
  - Kill: after about 9 s the driver process was killed with `Stop-Process -Force`. `session.json` still said
    `recording`, one chunk was saved. `pitch-replay live-finish OUT --calibration FILE` made the MP4 and a clip
    (34 frames, 31 usable, 24 tracks); it loaded with `load_clip`. `_NoDetector` is installed there and
    raises if used, so no detection ran.
  - Restart: sender stopped and started again: `part-001` and `part-002` with 2 frames each, state
    `complete`, both loadable, MP4s made, the run ended after the 25 s reconnect timeout.
  - Key: 0 matches for the passphrase in the console output, stderr and `session.json`.
  - NOT run: the real `live` command with the RF-DETR detector (no weights offline). The harness used the real
    `run_live`, `LiveSource`, FFmpeg and SRT with a fake detector. A real 90-minute stream was not tested.
  - Frame counts: a full 20 s stream (201 frames sent) gave `received` 139 and an MP4 of 139 frames, so the
    two always matched and the "stop and ask" condition did not occur.
- Review: `plan-reviewer` on Sonnet (the plan changes `extract/`), verdict PASS, 1 round, no blocking findings.
  Finding 1 accepted and fixed: `--max-seconds` did not end the wait for a new connection (new test
  `test_the_time_limit_also_ends_the_wait_for_a_new_connection`). Finding 2 (Review line, folder) is done by this
  entry. Finding 3 (the reviewer may not run the full suite) is answered by the final `tools/check.py` run.
  No findings rejected.
- Decisions added to docs/decisions.md: D-015 (session folder, parts, never overwritten, no joining),
  D-016 (video must match counted frames).
- Mistakes added to docs/mistakes.md: M-009 (uv installed into the main venv; fixed, AGENTS.md changed),
  M-010 (test data with an integer `cls`; fixed). M-004 set to fixed.
- INDEX.md updated: yes (`live.py` line, `live_store.py`).
- Left open:
  - The first seconds of an SRT stream are lost at the start: 201 frames were sent, 139 arrived (about 6 s),
    probably FFmpeg's input analysis. The loss is the same in the recording and the count, so nothing is
    misaligned, but the start of a match could be missed. Not investigated; it needs its own plan.
  - Chunks cover 30 s: a crash loses at most the frames since the last chunk and the unsaved batch.
  - A part's `received` is only updated with each chunk, so a killed process gives a lower bound only.
  - Live statistics on a second screen (D-012) still need their own plan.
