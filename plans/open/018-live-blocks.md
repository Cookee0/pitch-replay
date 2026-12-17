# 018: Finished video blocks during a live stream

- Status: not started
- Depends on: 001
- Before starting: read [AGENTS.md](../../AGENTS.md), [decisions](../../docs/decisions.md) and
  [mistakes](../../docs/mistakes.md).

## Goal

While a stream is being recorded, another program can read finished 20-second pieces of it together with
their detections. The recorder stays independent: nothing a reader does can stop the recording.

## Not included

- Analysing the blocks. That is plan 020.
- Replacing `recording.ts` or changing `live-finish`. Both stay as they are (decisions D-015, D-016).

## Background

- `LiveSource` in `extract/live.py` starts FFmpeg with two outputs: raw frames to a pipe and an undecoded
  copy to `recording.ts`. `recording.ts` is still growing, so `VideoReader` cannot read it reliably.
- Detections carry the stream's frame index. A block is only useful if its first frame's index is known.
- `_record_part` saves a chunk every `chunk_seconds` (30). `LiveStore` writes it and `session.json` with
  `_replacing`. **Windows trap:** replacing a file fails with `PermissionError` while another process has
  it open. Until now nobody read these files during a recording.
- A copied stream can only be cut at a keyframe, so blocks are not exactly 20 s long.

## Files

- Change: `extract/live.py`, `extract/live_store.py`, `tests/extract/test_live.py`,
  `tests/extract/test_live_store.py`, `README.md`.
- Create: `tools/stream_file.py`.
- Leave alone: `extract/pipeline.py`, `cli.py` (plan 022 adds the options).

## Definitions

- **Block file**: `part-NNN/blocks/block-00001.ts`, written by FFmpeg's `segment` output with `-c copy`,
  `-segment_time 20` and `-reset_timestamps 1`. Use `BLOCK_S` from plan 017 if it exists; otherwise define
  it in `live_store.py` and let plan 017 import it.
- **Finished block**: the next block file exists, or the part has ended.
- **Offset** of a block: the sum of the frame counts of all earlier blocks of the part. It is the stream
  index of the block's first frame.
- New fields per part in `session.json`: `detected_until` (highest frame index that was detected or
  knowingly skipped **and saved**, -1 if none), `updated_at` (UTC seconds, when `received` was
  written) and `ended` (boolean). Old sessions without these fields must still load.
- **Ready block**: finished, and `detected_until` has reached its last frame, or the part has ended.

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

1. Write a test video whose frames show their own number as large black and white squares. Stream it through
   `LiveSource` with the segment output. Failing test first: frame `j` of block `k` shows the number
   `offset(k) + j`, for every block, and the block counts add up to `received` within one frame.
   **If this cannot be achieved with `segment`, stop** and write the findings here.
2. Repeat step 1 with B-frames and a keyframe interval of 2 s and of 10 s, as OBS can send them.
3. Add the parameter `blocks: bool = False` to `LiveSource` and `run_live`. Off means exactly today's
   FFmpeg command. With blocks on, use `chunk_seconds=10`.
4. Add the new fields to `LiveStore`. Test: an old `session.json` loads; `detected_until` never runs ahead
   of the saved chunks, also when frames were dropped.
5. Make replacing robust: on `PermissionError`, retry for up to 1 s in steps of 20 ms. If a write of
   `session.json` still fails, print a warning and try again at the next chunk. A detection chunk that
   cannot be saved stays in memory for the next attempt. Test on Windows with a second process that keeps
   the file open.
6. Add `LiveStore.ready_blocks(part)`, returning path, number, offset and frame count in order. It opens
   files read-only and remembers counts, so each block is counted once.
7. Add `tools/stream_file.py VIDEO URL [--start S]`: sends a file in real time through FFmpeg, as OBS
   would. Plans 020 and 022 use it. Never print a passphrase from the URL; use `safe_url`.
8. Document the folder layout and the additional disk space (about 4 GB per match) in the README.

## Acceptance checks

- [ ] `pytest -q tests/extract/test_live.py tests/extract/test_live_store.py` passes.
- [ ] The frame-number test from steps 1 and 2 passes for all three kinds of stream.
- [ ] A session recorded with blocks gives the same `live-finish` result as one without.
- [ ] Ten minutes of demo footage streamed by `tools/stream_file.py` while a second process reads every
      ready block: no error, and not more dropped frames than without a reader.

## Stop and ask the user if

- Block offsets cannot be made exact. Wrong offsets put boxes on wrong frames and still look plausible.
- The additional output makes detection drop frames.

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
