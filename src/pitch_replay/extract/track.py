"""MIT supervision ByteTrack, reset on every shot segment."""

import pandas as pd
import supervision as sv

from ..tracking import Segment
from .detect import DET_COLUMNS


def _interpolate(tracked: pd.DataFrame, stride: int) -> pd.DataFrame:
    """Fill the skipped frames between two consecutive detections of one track."""
    extra = []
    for _, g in tracked.sort_values("frame").groupby("track_id"):
        rows = g.to_dict("records")
        for a, b in zip(rows, rows[1:]):
            if b["frame"] - a["frame"] != stride:
                continue
            for k in range(1, stride):
                w = k / stride
                row = dict(a)
                row["frame"] = a["frame"] + k
                for c in ("x1", "y1", "x2", "y2"):
                    row[c] = (1 - w) * a[c] + w * b[c]
                row["confidence"] = min(a["confidence"], b["confidence"])
                extra.append(row)
    if not extra:
        return tracked
    out = pd.concat([tracked, pd.DataFrame(extra)], ignore_index=True)
    out["track_id"] = out.track_id.astype("int64")
    return out.sort_values(["frame", "track_id"], ignore_index=True)


def track_people(
    dets: pd.DataFrame, fps: float, segments: list[Segment], stride: int = 1
) -> pd.DataFrame:
    """Track people; with stride > 1 only frames with frame % stride == 0 are
    detected, and boxes in between are interpolated along each track."""
    if stride < 1:
        raise ValueError("stride must be positive")
    people = dets.loc[dets.cls.ne("ball")]
    groups = {int(f): g for f, g in people.groupby("frame")}
    empty = people.iloc[:0]
    rows, next_id = [], 1
    classes = {"person": 0, "referee": 1, "goalkeeper": 2}
    for segment in segments:
        if not segment.usable:
            continue
        tracker = sv.ByteTrack(
            frame_rate=max(1, round(fps / stride)),
            track_activation_threshold=0.25,
            lost_track_buffer=max(1, round(fps / stride)),
            minimum_matching_threshold=0.8,
        )
        identities = {}
        for frame in range(segment.start_frame, segment.end_frame + 1):
            if frame % stride:
                continue
            group = groups.get(frame, empty)
            detected = sv.Detections(
                xyxy=group[["x1", "y1", "x2", "y2"]]
                .to_numpy(dtype=float)
                .reshape(-1, 4),
                confidence=group.confidence.to_numpy(dtype=float),
                class_id=group.cls.map(classes).to_numpy(dtype=int),
            )
            tracked = tracker.update_with_detections(detected)
            for i in range(len(tracked)):
                old = int(tracked.tracker_id[i])
                if old not in identities:
                    identities[old] = next_id
                    next_id += 1
                rows.append(
                    (
                        frame,
                        *tracked.xyxy[i],
                        float(tracked.confidence[i]),
                        ("person", "referee", "goalkeeper")[tracked.class_id[i]],
                        identities[old],
                    )
                )
    result = pd.DataFrame(rows, columns=DET_COLUMNS + ["track_id"])
    result["track_id"] = result.track_id.astype("int64")
    return _interpolate(result, stride) if stride > 1 else result
