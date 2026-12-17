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
- Status: active; default assumption, the user was asked and has not objected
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
