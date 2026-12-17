# Event model research (plan 010)

Question: can a trained model find **tackles, headers, shots and crosses** in this project's footage, and do
the licences allow it?

**Status: desk research is finished. The T-DEED checkpoint was downloaded and run once on a 27-second demo clip
(speed and memory only, section 3.2). The accuracy measurement on tagged footage (plan step 5) has not been done.**
All accuracy figures below are therefore *reported by the authors*. The recommendation at the end is provisional.

All links were opened on **2026-12-17** unless another date is given. "Not stated" means that I looked in the
named source and did not find it, not that it does not exist.

## 1. Background: what the research area offers

- The task is called **ball action spotting**. The SoccerNet task has 12 classes: Pass, Drive, Header, High Pass,
  Out, Cross, Throw In, Shot, Ball Player Block, Player Successful Tackle, Free Kick, Goal. It is scored with
  mAP and a time tolerance. Source: [SoccerNet task page](https://www.soccer-net.org/tasks/ball-action-spotting).
- Its data is 7 English Football League games in 720p broadcast quality, plus 2 hidden games for the challenge.
  Source: same page. The T-DEED paper counts 9 matches, 25 fps
  ([T-DEED extended paper](https://arturxe2.github.io/files/TDEED_Revisited.pdf), section 4, datasets).
- The older "Action Spotting" task (17 classes) has **no** header, tackle or cross class. Only the ball task
  covers the project's four events. Source: same paper, section 4 (datasets) and Table 11 (class list).
- The 2026 challenge moved to **player-centric** ball action spotting (8 classes, among them Header, Cross, Shot,
  Tackle), built on the FOOTPASS dataset. Source:
  [SoccerNet 2026 results](https://arxiv.org/html/2607.07320v1), section 3. I found no public code or
  weights for the 2026 entries in that text, so they are not candidates.
- The 2025 challenge added "which team did it". Its best entry reached Team-mAP@1 60.03; the baseline was
  51.72 and is based on T-DEED. Source: [SoccerNet 2025 results](https://arxiv.org/html/2508.19182), table 1.

## 2. Candidates

"Weights" below means what the repository says. On 2026-12-17 the user approved downloading T-DEED. Only its
`SoccerNetBall_challenge1` checkpoint (47 MB) was downloaded. The other links were not opened.

| | A. T-DEED | B. SoccerNet team-spotting kit | C. 2024 baseline | D. 2023 winner |
|---|---|---|---|---|
| Repository | [arturxe2/T-DEED](https://github.com/arturxe2/T-DEED) | [SoccerNet/sn-teamspotting](https://github.com/SoccerNet/sn-teamspotting) | [recokick/ball-action-spotting](https://github.com/recokick/ball-action-spotting) | [lRomul/ball-action-spotting](https://github.com/lRomul/ball-action-spotting) |
| Events | 12 ball classes (incl. Header, Cross, Shot, Tackle) | same 12, plus left/right team | README names the challenge, not the classes | **Pass and Drive only** |
| Code licence | GPL-3.0 | GPL-3.0 | MIT | MIT |
| Weights | README: checkpoints in a Google Drive folder. Not opened | README: baseline checkpoint in a Google Drive folder. Not opened | README: 2023 stage weights in a Google Drive folder. Not opened; whether 12-class weights exist is not stated | Release "Trained models" has no attached files; the link is not in the release text |
| Weights licence | **Not stated** | **Not stated** | **Not stated** | **Not stated** |
| Last push | 2026-01-07 | 2025-08-26 | 2024-08-09 | 2023-07-02 |
| Needs | PyTorch, `requirements.txt` pins CUDA 12.1 packages | like A | NVIDIA GPU, "tuned for RTX 3080" | NVIDIA GPU, "tuned for RTX 3090" |

Sources: the repository pages and READMEs above, licence from the GitHub API (`license.spdx_id`), dates from
`pushed_at`.

Two families, not four independent models: A and B are the same T-DEED model (B adds the team output). C and D
are the same Baikulov model. The 2025 winner `int8/dude.k` is a refined T-DEED with **no licence file**
([repository](https://github.com/int8/dude.k)), so it is "not allowed until clarified" and is not a candidate.
[FAMBAS](https://github.com/ho0-kim/FAMBAS) (MIT, 2025): a search of its README for "weights", "checkpoint" and
"download" found nothing, so I did not look further.

### Removed

- **D (lRomul)**: its README says the task is "passes and drives". It cannot find any of the four wanted events.
  This is a capability reason, not a licence reason.
- **C (2024 baseline)**: kept only as a reference. Its README does not state the classes, and the challenge table
  gives it the lowest mAP, 56.15 (see 3.1).

### Licence findings

- **Code**: GPL-3.0 (A, B) is allowed in an optional extra (decision D-006). Consequence: distributing the
  program together with it, or offering it as a service, brings GPL obligations. The repository's own code stays MIT.
- **Weights**: none of the four repositories states a licence for its weights. By the rule in plan 010 step 3
  an unclear licence counts as **not allowed until clarified**. The authors can be asked; the T-DEED author
  lists a contact address in the README.
- **Training data**: the 2024/2025 ball data is gated. The task page says access needs a Hugging Face account and
  acceptance of the SoccerNet non-disclosure agreement ([data page](https://www.soccer-net.org/data)). The
  dataset card on Hugging Face reports `gated: manual` and `license: other`
  ([API record](https://huggingface.co/api/datasets/SoccerNet/SN-BAS-2025)). Its NDA is at a Google Drive link
  that I could not read automatically. A search result about a different dataset
  ([SimulaMet/SoccerChat](https://huggingface.co/datasets/SimulaMet/SoccerChat); I did not open the page) says
  the video files must not be redistributed or used commercially. That is second-hand and not about this NDA. **Whether weights trained under that NDA may be used commercially is unknown.** This must be read
  by a person before any use beyond private research.
- Using the code or weights on the user's own footage does not need the dataset. Only reproducing or retraining
  does.

## 3. Accuracy

### 3.1 Reported by the authors (not measured here)

All numbers are T-DEED's, from [the extended paper](https://arturxe2.github.io/files/TDEED_Revisited.pdf).
Training data: English Football League broadcasts, frames at 796 x 448, 12.5 fps, clips of 100 frames
(section 4.4).

**Challenge, hidden games** (Table 4): mAP 73.39 for T-DEED(a), second place 71.35, baseline 56.15. The table
header says "δ = 0.5s", while the organisers' page says the metric is mAP@1 with a 1 second tolerance. The two
sources disagree, so I do not know the tolerance. T-DEED(a) was also trained on train, validation **and** test
games, so this is the best case.

**Per class, test split of SN-BAS** (Table 7, T-DEED trained on ball + action data, "Average-AP"; mAP 58.91):

| Event | AP | Examples in the whole dataset (Table 12) |
|---|---|---|
| Cross | 75.84 | 261 |
| Shot | 70.07 | 169 |
| Header | 67.05 | 713 |
| Player successful tackle | **1.21** | 74 |
| Ball player block | 28.87 | 223 |
| Pass / Drive | 85.93 / 79.56 | 4985 / 4300 |

Reading: crosses, shots and headers are found reasonably on this data. **Tackles are not found at all** (AP 1.21).
The authors say that tackles and blocks "remain low, indicating the need for more data". The 2026 report agrees:
"the Tackle class remained particularly challenging for all participants"
([2026 results](https://arxiv.org/html/2607.07320v1), section 3.5; no numbers given).

Caveats that cut the numbers further:

- The size of the test split is not stated in what I read, and the rarest classes have very few examples
  (Goal 12 and tackles 74 in the whole set). Per-class APs are probably noisy.
- One league, one broadcaster, one season. The 2025 winner writes that the low variability "will lead to poor
  generalization of the model"
  ([int8.io write-up](https://int8.io/team-ball-action-spotting-challenge-2025), his own opinion).
- Precision and recall in the sense of plan 006 are **not reported** by any source. AP is a different measure.

### 3.2 Measured here

Only speed and memory, and only a smoke test. **Accuracy was not measured**: the demo clip has no tags, and I did
not compare the output with the footage.

Setup, 2026-12-17: RTX 2080 (8 GB), T-DEED commit `d953b4d`, checkpoint `SoccerNetBall_challenge1`, frames resized
to 796 x 448, `demo-video/demo.mp4` (804 frames, 30 fps, 1920 x 1080, about 27 s), threshold 0.3, in the
separate environment `build/tdeed-env` (torch 2.3.1 + CUDA 12.1).

| Batch size | Wall time incl. model load | Peak GPU memory (PyTorch) |
|---|---|---|
| 4 (the repository's default) | 51.8 s | **9578 MB**, more than the 8 GB card; Windows spilled into shared memory |
| 1 | 16.3 s | 2436 MB |

Reading: with batch size 1 the model fits easily and runs faster than real time on this clip. Extrapolated naively,
a 90-minute match would take about 90 x 60 / 27 x 16 s, roughly 54 minutes. That is an extrapolation from one
short clip, not a measurement. It produced 13 detections on the demo clip (Pass, Drive, Cross, Header, High
Pass, Out); nobody has checked them.

Two changes to the foreign code, made only in the ignored copy in `build/`: `pretrained=True` became `False` in
`model/model.py` (the checkpoint overwrites the backbone anyway, and `True` would download more weights), and
`batch_size` in the config was set to 1.

The model was trained on 25 fps video and runs on every second frame (12.5 fps). The demo clip is 30 fps, so
timing is slightly different from training. Convert the user's footage to 25 fps for step 5.

## 4. Cost

- **Video**: the model wants frames at 796 x 448 and 12.5 fps (paper section 4.4). The project's footage is
  broadcast or stream video, so the format is similar.
- **Speed and memory**: not stated in the paper text I read. Measured here on one short clip: see 3.2. With batch
  size 1 it needs about 2.4 GB, so the RTX 2080 is enough. The default batch size does not fit.
- **Setup**: torch with CUDA 12.1 pins in `requirements.txt` ([A](https://github.com/arturxe2/T-DEED)). The project
  caps torch at `<2.16` (mistake M-007). The model must live in its own environment under `build/`.

## 5. What is still open

Plan steps 4 and 5 need the user:

1. ~~Approval to download~~: given on 2026-12-17 and used.
2. **Footage with tags** (step 5). Plan 010 asks for at least 20 tagged events per type. A SoccerNet match has
   on average about 8 successful tackles (74 in 9 matches), 19 shots, 29 crosses and 79 headers (Table 12, my
   division), so 20 tackles would need two to three whole matches. Single clips with one event each cannot measure
   precision, because the model's false alarms in them would not be counted. The proposal is continuous
   stretches in which **every** event of the four types is written down. The user has to decide on the amount.
3. ~~A decision on use~~: the user wants private use only, no distribution, for now (2026-12-17).

## 6. Recommendation (provisional, from desk research only)

1. **Tackles: stay with manual tagging** (decision D-003). The best published model scores AP 1.21 on them.
2. **Headers, crosses, shots: possibly use the model to *suggest* tags** that the user confirms, never to count
   automatically. Reported AP is 67 to 76 on broadcast data from one league, and nothing is measured on this
   project's footage. Do not build anything before step 5 shows precision and recall.
3. **Licence**: the user plans private use only, with no distribution (2026-12-17). That removes the GPL
   distribution obligations for the moment. The weights licence is still not stated and the NDA text has not
   been read; clarify both before the use changes to distribution or commercial.
4. Candidate to test first: **A, T-DEED** (the 2024 winner, 12 classes, GPL-3.0). B adds a team output,
   which this project already has from kit colours, so it brings little.
5. If step 5 shows that precision and recall are below a 60% line (the value plan 006 uses for passes), the answer is "stay with manual tagging",
   and no further plan is written. If it passes, write the next plan: a suggest-only tag source built on plan 008.
