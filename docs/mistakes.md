# Mistakes and traps

> **This file must always be up to date.** Add an entry as soon as you understand a mistake, in
> the same change that corrects it. Read the whole file before you start work.

Record wrong assumptions, failed approaches, introduced bugs and misleading tests. The purpose is
prevention, not blame. Newest entries go at the bottom. When the cause is gone, keep the entry and
set its status to `fixed`.

## Entry format

```markdown
## M-000: Short title
- Date: YYYY-MM-DD
- Status: open, or fixed in <plan or commit>
- What happened: the visible problem.
- Cause: the real reason, or "not established".
- Rule: what to do, or never do, from now on.
```

## M-001: Pass counts are not credible on broadcast clips
- Date: 2026-12-17
- Status: open, plan 006
- What happened: A 27-second clip produced 27 home passes and 0 away passes.
- Cause: `_pass_events` counts every change of nearest track within a team. Broken tracks and
  wrong team labels are likely contributors; their shares are not established.
- Rule: Never use `pass_count` as truth or as a test reference. Check results against footage.

## M-002: Code that works on clips can fail on a match
- Date: 2026-12-17
- Status: open, plan 002
- What happened: The ball-box loop in `run_extract` filters all detections once per ball frame.
  It took 4.5 ms per lookup with 270,000 rows. Extrapolated to a match, that is about an hour.
- Cause: Table filtering inside a per-frame loop.
- Rule: Group once before the loop. Test new code with a match-sized table.

## M-003: One attacking direction for a whole match
- Date: 2026-12-17
- Status: open, plan 003
- What happened: The format stores one direction per clip, but teams change ends at half-time.
  `assign_roles` also gives goalkeepers to a team by the average side over the whole clip.
- Cause: The design assumed short clips.
- Rule: Never use whole-clip sides or directions for a full match.

## M-004: Live detections exist only in memory
- Date: 2026-12-17
- Status: fixed in plan 001
- What happened: Found by reading `run_live`: a crash before the end loses all detections.
- Cause: Results are collected in a list and passed on only after the stream ends.
- Rule: Long-running work must save its progress to disk regularly.

## M-005: Some tests fail on Windows for reasons unrelated to the change
- Date: 2026-12-17
- Status: fixed in plan 014
- What happened: Two FFmpeg tests fail on every run on Windows.
- Cause: They execute a `#!/bin/sh` script directly, which Windows cannot do.
- Rule: Write fake programs in Python with a small starter, as `fake_ffmpeg` in `tests/test_export.py`
  does. Never accept tests that are always red.

## M-006: Hue alone cannot separate kits from grass
- Date: 2026-12-17
- Status: fixed in ab00d98 and d5e26e2
- What happened: A yellow and a dark green team were both measured as grey, so players landed in the
  wrong teams and possession was 99% to 1%.
- Cause: `grass_mask` accepts hues from yellow to blue-green. It removed 85 to 99% of these shirts.
- Rule: Compare a shirt with the turf beside that player. Test kit colours with yellow, green and
  black, not only with red and blue. The official rule was tuned on one clip; check it on others.

## M-007: torch 2.16 breaks the detector
- Date: 2026-12-17
- Status: open; avoided by `torch<2.16` in `pyproject.toml`
- What happened: `import rfdetr` failed with "module 'torch.jit' has no attribute 'script'".
- Cause: rfdetr 1.7.1 uses a function that torch 2.16 removed.
- Rule: Run a real detection after changing torch or rfdetr. The normal tests do not load the model.

## M-008: Approved improvements were only written into a plan
- Date: 2026-12-17
- Status: fixed in plan 014
- What happened: The user approved several improvements to the development setup. The agent carried out
  some and moved the others into plan 014, so the index still had to be updated with every status.
- Cause: "Written as a plan" was treated as if it were done.
- Rule: When the user approves something, do it. If you only plan it, say so clearly and ask.

## M-009: `uv pip install` in a worktree changed the main folder's environment
- Date: 2026-12-17
- Status: fixed in plan 001
- What happened: `uv pip install -e ".[dev,extract]"` run in a new worktree printed "Using Python 3.12 environment at:
  ...\pitch-replay\.venv", i.e. the main folder's venv. The main folder's editable install then pointed
  at the worktree, and the worktree's own venv had no pytest.
- Cause: The shell had `VIRTUAL_ENV` set to the main venv, and `uv pip` prefers it over the `.venv` in the
  current folder.
- Rule: In a worktree run `uv pip install --python .\.venv\Scripts\python.exe -e ".[dev,extract]"`, and check
  that the first line names the worktree. Check `import pitch_replay; print(pitch_replay.__file__)` in both
  folders. AGENTS.md now shows this command.

## M-010: Test data used a detection class the detectors never produce
- Date: 2026-12-17
- Status: fixed in plan 001
- What happened: `LiveStore` forced the column `cls` to integers, and its tests used `cls=0`. Real detectors
  write names such as "person" and "ball", so the first real chunk would have failed on saving.
- Cause: The column types were assumed from the column name. The detector code was read only after the
  tests existed.
- Rule: Before you write test data for a table, look at what the producer really writes. Use a row from
  `FakeDetector` or `RFDetrDetector`, not a made-up value.

## M-011: Rejection tests passed because the command did not exist
- Date: 2026-12-17
- Status: fixed in plan 003
- What happened: Tests that expect `periods` and `extract --first-half` to reject bad input already
  passed before any code existed, because argparse rejected the unknown command or option with the
  same exit code 2 and the same `pitch-replay:` prefix.
- Cause: The assertion (exit code 2, message starts with the program name) was true for any failure.
- Rule: When a test expects an error, first run it before writing the feature and see it fail. Then
  also assert that the error is not the "unknown command" kind (`invalid choice: 'periods'`,
  `unrecognized arguments`). An error test that passes against an empty implementation tests nothing.

## M-012: A test changed a value to what it already was
- Date: 2026-12-17
- Status: fixed in plan 004
- What happened: The fingerprint test set `home_attacks="left"` and passed. The "outdated" test set
  `home_attacks="right"` and failed, because the synthetic clip already has `"right"`.
- Cause: The new value was chosen without looking at the old one.
- Rule: A test that expects a change must first assert that the value really differs (or use a value no
  fixture has, such as `source="edited"`).

## M-013: CLI tests ignored the exit code of their set-up commands
- Date: 2026-12-17
- Status: set-up checks fixed in plan 004; the one-off failure is open (cause not established)
- What happened: One full run of `tests/test_cli.py` failed in a test that read the output of an earlier
  `main(["analyse", ...])`. The output was empty, the error text had been discarded, and 60 reruns could not
  reproduce it. The cause is not known; a transient Windows `PermissionError` when renaming the new folder
  is the most likely one, so `save_analysis` now retries that.
- Cause: Set-up calls were written as `main([...])` without `assert ... == 0`.
- Rule: Check the exit code of every set-up command in a test and show `capsys.readouterr().err` in the
  assertion message (see `_analyse` in `tests/test_cli.py`).

## M-014: Possession share is 0.0 for both teams when no frame has an owner
- Date: 2026-12-17
- Status: open; found by the review of plan 004, not changed there (`stats.py` is out of its scope)
- What happened: `stats._share` returns `{"home": 0.0, "away": 0.0}` when no frame has a known owner. Unknown is
  stored as zero, against the data rules. Every saved analysis copies it in `results.summary.possession_share`.
- Cause: `if total else 0.0`.
- Rule: Fix it where possession is next touched (plan 006): return `None` for an unknown share and let the HUD
  and the scoreboard show a dash. Until then, do not read `0.0` / `0.0` as "no possession".

## M-015: A new worktree installs other package versions than the lock file
- Date: 2026-12-17
- Status: open
- What happened: `uv pip install -e ".[dev,extract]"` in a new worktree installed rfdetr 1.13.2, while
  `uv.lock` and the main folder have 1.7.1. The detector measurements of plan 011 were made with 1.7.1.
- Cause: `uv pip install` resolves the version ranges in `pyproject.toml` (`rfdetr>=1.4,<2`) again and
  ignores `uv.lock`.
- Rule: When a plan depends on measured speed or model output, compare `uv pip list` of the worktree with
  the main folder, and pin the differing package (`uv pip install --python .\.venv\Scripts\python.exe
  "rfdetr==1.7.1"`). Write the versions into the plan's results.

## M-016: Two `extract` runs from different virtual environments are not comparable
- Date: 2026-12-17
- Status: open
- What happened: To check "identical roles before and after", `extract` ran once with the main folder's `.venv` and
  once with the worktree's. The results differed (74 and 58 people tracks, 675 and 705 usable frames), although the
  change could not have caused it.
- Cause: not fully established. Both runs wrote a new detection cache file instead of reusing the copied one, so the
  detections were made again, and they differed. The two environments are likely to hold other package versions
  (see M-015); this was not checked.
- Rule: To compare two versions of a stage, run both from the same environment and the same copy of `.cache`, and
  change only the file under test. Check that the stage before it printed a cache hit. Here the second pair of runs
  gave identical `frames.parquet` files.

## M-017: The normal role assignment calls assistant referees players
- Date: 2026-12-17
- Status: open
- What happened: On the demo clip `assign_roles` labels 4 of 80 tracks as `home` or `away` although they are
  assistant referees with a flag on the touchline (checked in the footage). Fixed kits (plan 019) label them
  `referee`. Their colours are dark (L 22 to 37), 28 away from the dark green kit.
- Cause: not established. The assistant rule needs a distance above 2.5 times the kit spread from both kits. With
  clusters from the whole clip the dark green centre and spread differ from the stored medians, so the test fails
  there and passes with the stored values.
- Rule: Do not use the roles of a normal extraction as a reference for officials. Plan 019 does not change
  `assign_roles` ("not included"); a later plan must check it on several clips before it does.
