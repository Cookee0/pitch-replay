# Decisions

> **This file must always be up to date.** Add an entry as soon as a decision is made, in the
> same change that implements it. Do not collect entries for later.

Record a decision when a later developer could reasonably ask "why is it like this?".
Newest entries go at the bottom. Numbers are never reused. Do not rewrite old entries: when a
decision changes, add a new one and set the old status to `replaced by D-xxx`.

## Entry format

```markdown
## D-000: Short title
- Date: YYYY-MM-DD
- Status: active
- Plan: 000, or none
- Decision: what we do.
- Reason: why.
- Rejected: other options and why not.
```

## D-001: Analyse after the stream, not during it
- Date: 2026-12-17
- Status: replaced by D-012
- Plan: 001, 002
- Decision: During a live stream only detection runs. Mapping, teams and statistics run afterwards.
- Reason: This is how `run_live` works. Teams, stitching and clean-up use the whole clip.
- Rejected: Rolling analysis in chunks. Much more work; needs its own plan if numbers are
  required during the match.

## D-002: Team statistics, not named-player statistics
- Date: 2026-12-17
- Status: active
- Plan: 005, 006, 007
- Decision: New statistics are reported per team.
- Reason: Tracks break often. A 27-second clip had 73 team tracks with a median length of 2.2 s.
- Rejected: Player totals. They need reliable identities, for example from shirt numbers.

## D-003: Tackles and headers are tagged by hand
- Date: 2026-12-17
- Status: active
- Plan: 008, 010
- Decision: The user tags these events with hotkeys. A trained model is only researched.
- Reason: The tracking data has no ball height and no body pose.
- Rejected: Guessing from distances. It would produce convincing but unreliable numbers.

## D-004: New statistics live in new modules
- Date: 2026-12-17
- Status: active
- Plan: 004 to 008
- Decision: Use `analysis.py`, `zones.py`, `events.py` and `tags.py` instead of growing `stats.py`.
- Reason: `stats.py` has over 500 lines, and separate files reduce conflicts between agents.
- Rejected: Adding everything to `stats.py`.

## D-005: Meaning of final-third passes
- Date: 2026-12-17
- Status: active; the user was asked to correct this and has not objected
- Plan: 006
- Decision: Count passes **into** the final third and passes **within** it separately.
- Reason: The request named both "final third" and "last third", which mean the same area.
- Rejected: One combined number, because it hides how a team gets there.

## D-006: GPL and AGPL dependencies are allowed in optional extras
- Date: 2026-12-17
- Status: active
- Plan: none; affects 010
- Decision: The earlier rule "no imported Python dependency under GPL/AGPL" no longer applies. Such
  packages may be declared in optional extras and must be listed in `docs/dependencies.md`.
- Reason: The user chose this. It allows more models, including `ultralytics` for pitch mapping.
- Consequence: The repository's own code stays MIT. Distributing the program with such a package, or
  offering it over a network under AGPL, brings that licence's obligations. Contributing changes
  that need one back to the original project may be refused.
- Rejected: Keeping the ban, because it limits the choice of models. Allowing them in the base
  dependencies, because then every installation would be affected.

## D-007: Try PnLCalib for pitch calibration, then Ultralytics
- Date: 2026-12-17
- Status: active
- Plan: 012, 013
- Decision: Automatic pitch calibration is first tried with the PnLCalib weights. Only if they fail
  the gate in plan 012 does the project become private and introduce Ultralytics.
- Reason: The user chose this order. PnLCalib has trained weights for football broadcasts under
  CC BY 4.0. Ultralytics is only a framework, and the project has no pitch model for it.
- Rejected: Ultralytics first. Training our own model first, because it needs the SoccerNet data,
  whose terms have not been checked.

## D-008: One worktree and branch per plan
- Date: 2026-12-17
- Status: active
- Plan: all
- Decision: Each plan is developed in its own Git worktree on a `plan/...` branch. Agents may commit
  there. Merging and pushing need the user's approval. Small fixes are exempt.
- Reason: Several agents shared one folder and could overwrite each other or break each other's tests.
- Rejected: One shared folder with the rule "be careful".

## D-009: Finished plans are reviewed by a separate, smaller model
- Date: 2026-12-17
- Status: active
- Plan: all
- Decision: The subagent `plan-reviewer` checks each plan before it is `done`. It uses Haiku, or Sonnet
  for changes to the data format, statistics or extraction. It must not change files.
- Reason: The user wants an independent check at low cost. A fresh reviewer does not share the
  author's assumptions.
- Rejected: Self-review, because it repeats the author's mistakes. Haiku for everything, because
  errors in geometry and statistics are hard to see.

## D-010: Plan status and dependencies are stored only in the plan
- Date: 2026-12-17
- Status: active
- Plan: 014
- Decision: `INDEX.md` only links to the plans. `python tools/plans.py` lists status and dependencies.
- Reason: Two copies drift apart, and parallel agents changed the same lines.
- Rejected: Generating a table into `INDEX.md`, because it would still cause merge conflicts.

## D-011: Time limits are opt-in, and GitHub runs the base tests
- Date: 2026-12-17
- Status: active; the part about extraction tests is replaced by D-013
- Plan: 014
- Decision: Tests with a time limit have the marker `slow` and do not run by default. GitHub Actions
  runs the base tests on Windows and Ubuntu for every push and pull request.
- Reason: Time limits depend on what else the PC is doing, and permanently red tests get ignored.
- Addition (user's wish): `slow` tests are never run during a review or before a commit or push, because
  they take too long. Only the user runs them by hand. The `plan-reviewer` agent and AGENTS.md say so.
- Rejected: Higher limits, because they would hide a real slowdown. Extraction tests on GitHub, because
  they need a very large installation; run them locally.

## D-012: Zones and statistics update live during the stream
- Date: 2026-12-17
- Status: replaced by D-021
- Plan: none yet; a plan for live analysis is still to be written. Replaces D-001.
- Decision: While a match streams, the user watches the game on one screen and sees the detections,
  zones and statistics on a second screen as they happen. Statistics are updated continuously, not only
  after the stream ends.
- Reason: The user wants to follow the analysis during the match, not reconstruct it afterwards.
- Consequence: Live numbers are provisional where they depend on the whole clip, for example team
  assignment and attack direction. Those must be marked as provisional on screen. The live path must
  not hold all detections only in memory (mistake M-004).
- Rejected: Analysis only after the stream (D-001). The user does not accept it. Showing only raw
  detections live, because zones and statistics are the point of the live view.
## D-013: Ruff and the CI pipeline
- Date: 2026-12-17
- Status: active
- Plan: 016
- Decision: Ruff checks formatting and likely errors. It is pinned to 0.17.x, because a new minor version
  may format differently. GitHub also runs the extraction tests, on Ubuntu with torch for the CPU.
  `tools/check.py` defines the checks once for the PC and for GitHub.
- Reason: Nothing enforced the format, and 6 of 94 files had already drifted. CPU torch avoids gigabytes of
  CUDA files.
- Rejected: Many more lint rules, because they produce noise. Rule B905 (`zip` without `strict`), because
  each case needs its own decision. A GPU test on GitHub, because the free machines have no GPU.

## D-014: Plans live in `plans/open/` until every acceptance check is ticked
- Date: 2026-12-17
- Status: active
- Plan: all
- Decision: Unfinished plans are in `plans/open/`, finished ones in `plans/done/`. A plan moves only when
  its status is `done` and every acceptance check is ticked. `tools/plans.py` and
  `tests/test_project_docs.py` fail for a plan in the wrong folder. The template stays in `plans/`.
- Reason: The user wants to see at a glance what is open. A plan with an unticked check (for example
  "first run on GitHub is green") is not finished, even if the code is.
- Rejected: Moving a plan when the code is finished, because the folder would then say "done" while a
  check is still open.

## D-015: A live session is a folder of parts, saved as it arrives
- Date: 2026-12-17
- Status: active
- Plan: 001
- Decision: `live` writes `<output>/live/` with `session.json`, and one `part-NNN/` per connection holding
  `recording.ts`, `detections-NNNNN.parquet` chunks (about 30 s each) and, after analysis, `clip/`. Parts are
  never joined, because size or frame rate may differ. A folder with a session that has parts is never
  overwritten. `live-finish FOLDER` analyses all parts from the saved data and never detects again. The
  stream URL is never stored or printed in full (`safe_url`).
- Reason: M-004: a crash lost every detection. Reconnects restart frame numbers at 0, so each connection
  needs its own recording and clip.
- Consequence: `live` no longer writes a clip to the output folder itself, and `--pitch-weights` is
  optional. The output moved from `-o/live-recording.mp4` to `-o/live/part-001/recording.mp4`.
- Rejected: Joining equal parts: it needs a gap policy, and plan 003 (match periods) is the better place.
  One folder per run with overwriting: it would destroy a recording by one wrong command.

## D-016: The video must match the counted frames
- Date: 2026-12-17
- Status: active
- Plan: 001
- Decision: Before analysis the MP4's frame count must equal the stream's `received` within one frame, or the
  command stops and names both numbers. A session that was killed has no final count; there the video must
  reach the last detected frame. On Ctrl+C, `--max-seconds` and errors FFmpeg is asked to finish (`q`) and
  frames are counted until its output ends.
- Reason: Detections are stored by frame number. A shifted video would draw boxes on wrong frames and the
  numbers would still look plausible.
- Rejected: Killing FFmpeg at once: the count and the recording would differ for no real reason.

## D-017: Event-model weights count as not allowed until their licence is clear
- Date: 2026-12-17
- Status: active
- Plan: 010
- Decision: Code, weights and training data are judged separately. A model whose weights have no stated licence,
  or were trained on data under the SoccerNet NDA, is not used until the licence is clarified with its authors and
  the NDA text is read by a person. Published accuracy is kept apart from accuracy measured on this project's footage.
- Reason: Plan 010 step 3 says an unclear licence is "not allowed until clarified". None of the four repositories
  states a licence for its weights, and the NDA text could not be read automatically.
- Rejected: Treating the GPL/MIT code licence as covering the weights, because weights are a separate work.
  Using published accuracy as if it applied to our footage, because it comes from one league and one broadcaster.

## D-018: `match.json` has a `periods` key only when periods exist
- Date: 2026-12-17
- Status: active
- Plan: 003
- Decision: `save_clip` leaves the key `periods` out of `match.json` when `MatchMeta.periods` is empty.
  Loading treats a missing key as an empty list. `FORMAT_VERSION` stays 1.
- Reason: Older program versions call `MatchMeta(**data)` and fail on an unknown key. Writing
  `"periods": []` into every file would make every new clip unreadable for them, although nothing
  in it needs periods. Only a clip that really has periods needs a new program.
- Rejected: Always writing the key (simpler, but breaks old programs for every clip). Raising
  `FORMAT_VERSION` to 2, because plan 003 keeps the version and old clips must stay readable.

## D-019: With periods, a frame outside every period has no direction
- Date: 2026-12-17
- Status: active
- Plan: 003
- Decision: When a clip has periods, `attack_directions_at` ignores the clip-wide `home_attacks`
  and returns the direction of the period holding the frame, or `None` outside every period.
  A goalkeeper or odd-coloured track that lies outside every period gets the role `unknown`.
- Reason: Plan 003 defines it so. The clip-wide value is exactly what is wrong after a change of
  ends, and "unknown is not zero": a guessed team would put a keeper into the wrong team's shape.
- Rejected: Falling back to the clip-wide direction outside the periods (it would hide a warm-up
  frame problem but could be the wrong way round). Guessing the team from the kit colour, because
  a keeper's kit is by definition not close to either team's kit.

## D-020: `stats` always has a `periods` key
- Date: 2026-12-17
- Status: active
- Plan: 003
- Decision: The JSON of `stats` always contains `periods`, an empty list when the clip has none.
  `attack_directions` stays as it was.
- Reason: Consumers get one stable shape. For an old clip every other key is identical to before
  (checked on 2026-12-17 against the code of `main`).
- Rejected: Adding the key only when periods exist, because a script would then need a special case.

## D-021: Live analysis works in blocks and shows a statistics board
- Date: 2026-12-17
- Status: active
- Plan: 017 to 022. Replaces D-012.
- Decision: During a stream, finished blocks of about 20 s are analysed one after another and added to the
  totals since kick-off. The second screen shows team statistics (possession, passes, later pass accuracy),
  not the players. Numbers may be up to 60 s old. Recorder, analysis and scoreboard are separate
  processes that communicate through files in the session folder.
- Reason: The user wants an overview of the match with totals and averages, and accepts 30 to 60 s of delay.
  Blocks reuse the existing stages. Separate processes keep the recording safe if the analysis fails.
- Consequence: Totals cover only the measured part of the match and are never scaled up; the share is shown.
  Kit colours are learned once and then fixed. `live-finish` remains the more accurate analysis.
- Rejected: Frame-by-frame analysis, because most stages would have to be rewritten for little benefit.
  An official data feed: the user prefers it, but knows no legal and free source.

## D-022: "Home" is the team of the left scoreboard bar; without a pick it is provisional
- Date: 2026-12-17
- Status: active
- Plan: 019, 023
- Decision: The user clicks once on the left and once on the right colour bar of the broadcast scoreboard
  (`pick-bars`). The team whose kit is closest to the left bar is "home". Only a clear result counts; two
  similar kits or a bar colour far from both kits leave the label unchanged. Without a pick, "home" is the
  team further left when the kits are learned, and `Kits.home_confirmed` is False so that the scoreboard
  can say "provisional". The X key of plan 022 sets it to True, because the user decided.
- Reason: The team further left is not the broadcast's home team; the coin toss decides, so that rule is
  right in about half of all matches. It only keeps the label consistent. A click is cheap, works for any
  broadcaster and cannot fail quietly.
- Rejected: Finding the scoreboard automatically: layouts differ per broadcaster, the bar disappears in
  replays and close-ups, and a wrong guess would swap all totals unnoticed. Keeping "left is home" as the
  only rule: consistent but arbitrary.

## D-023: Saved analyses are immutable folders keyed by a fingerprint of the clip data
- Date: 2026-12-17
- Status: active
- Plan: 004
- Decision: `analyse` writes a new folder `CLIP/analyses/<UTC time>-<label>/` and never overwrites or deletes
  one. Each analysis stores the SHA-256 of `match.json`, `frames.parquet` and `view.parquet` (name and
  bytes of each). If the clip's value differs, the analysis is listed as `outdated` but kept. `--again NAME`
  makes a new analysis from the saved parameters; the old one stays. `analysis.json` does not name the video.
- Reason: Numbers that were shown or shared must stay reproducible. `periods` rewrites `match.json` and
  changes statistics, so an old analysis must say that it no longer matches. The video is not needed for any
  statistic, so renaming or deleting it must not matter.
- Consequences: A NaN or infinite number in `results` is saved as `null` (plan: unknown is null). Writes go to a hidden `.tmp-*` folder and are renamed, with a short retry on Windows
  `PermissionError`. `list_analyses` shows an unreadable folder with its error instead of hiding it or failing.
  The fingerprint reads whole files; for a full match (about 100 MB) that is a fraction of a second.
- Rejected: Overwriting by label (loses old numbers). Fingerprinting the parsed table (slower, and equal tables
  could still differ in bytes without any change in meaning, which would only cause a harmless "outdated").
  Including `boxes.parquet` (it never changes a statistic). A database (the plan excludes it).

## D-024: Fast CUDA path in the RF-DETR detector, with an off switch
- Date: 2026-12-17
- Status: active
- Plan: 011
- Decision: On CUDA, `RFDetrDetector` calls `optimize_for_inference(compile=False, dtype=float16)`, converts
  frames to RGB floats on the GPU (`to_rgb_tensors`), passes `include_source_image=False`, and uses batch 8.
  CPU and MPS are unchanged (batch 4). `optimize=False` restores float32 and CPU conversion, `half=False`
  keeps float32. An explicit `batch` always wins.
- Reason: Measured on the RTX 2080 with the demo clip: 13 to 17 frames/s before, about 57 after, and 99.8% of
  person boxes matched with IoU 0.9 or more. About three quarters of the old time was spent converting
  1080p images on the CPU, not in the network.
- Consequence: The default batch is resolved in `__init__` (`run_live` reads it before the first `detect`).
  The detection cache key already contains the source of `detect.py` and the detector settings, so old
  caches are not reused. Float16 results differ slightly from float32: about 0.2% of person boxes no longer
  match with IoU 0.9, and box edges are quantised to about 1 pixel at 1080p (fewer distinct coordinates).
- Accepted by the user (2026-12-17): on the demo clip `usable_frames` rose from 675 to 686 (+1.6%) with
  float16, because the mapping uses the person boxes. The same three mapping gaps remain, their edges move by 1
  to 4 frames. Float32 with GPU conversion is identical to the old result but runs at only about 20 frames/s.
  Plan check 3 was relaxed from "unchanged" to "within 5%, same number of mapping gaps" for this reason.
- Rejected: `compile=True` (no gain, and a fixed batch size). A lower resolution (loses the ball: 156 of 192
  frames at 512). Another detector, TensorRT or ONNX Runtime (new dependency, outside the plan).

## D-025: Fixed kits are classified by the nearer kit; `assign_roles` keeps its own clusters
- Date: 2026-12-17
- Status: active
- Plan: 019
- Decision: `Kits` stores the median Lab colour and the median spread of both kits. `roles_from_kits` puts a track
  into the nearer kit and uses the stored spreads for outliers, assistants and black officials. `assign_roles`
  still uses the KMeans clusters and centres of its own clip, but both share one function (`_classify`), so the
  rules cannot drift apart. `learn_kits` takes `min_tracks` (default 30, the plan's "enough evidence"); the "from at least 2 blocks" part cannot be checked inside it and is the caller's task (plan 020).
- Reason: A new block has no cluster labels, only the stored kits. Keeping the old path for `assign_roles` made
  "identical roles before and after" provable: 400 random scenarios and the demo clip give identical results.
- Consequence: On the demo clip, fixed kits give another role to 4 of 80 tracks (3.4% of the rows). All four are
  assistant referees with flags on the touchline, which the normal extraction calls players (M-017).
- Rejected: Storing the KMeans centres in `Kits` (the plan says medians, and medians resist officials). Rewriting
  `assign_roles` on top of `roles_from_kits`: borderline tracks could change roles without any new evidence.

## D-026: Keep `ORIENT_RATIO = 0.6` and `ORIENT_MAX_DELTA_E = 40` after measuring one broadcast
- Date: 2026-12-17
- Status: active
- Plan: 019
- Decision: The start values stay. On `demo.mp4` (DAZN, Dortmund in yellow against Augsburg in dark green, seven
  frames) the sum of distances for the right order is 37 and for the wrong order 183, a ratio of 0.20. The bars are
  ΔE 15 and 22 from their kits. The values were chosen with a wide margin on both sides, not tuned to fit.
- Reason: One broadcast cannot support a tighter value. The kits here are very different, so the data says nothing
  about how similar two kits may be before the answer is wrong.
- Consequence: The plan could be finished, but the values are confirmed on one match and one broadcaster only. A
  club playing in a third kit can fail the ΔE test; the label then stays provisional, which is the safe result.
- Rejected: Tightening to the measured numbers, which would fail on the next broadcaster. Inventing a second
  measurement from the same video.
