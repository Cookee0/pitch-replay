"""Measure the speed of the RF-DETR detector and compare its results with plain float32.

Usage: python tools/bench_detect.py VIDEO [--frames 192] [--runs 3] [--device auto]

Frames are decoded once into memory, so only `detect` is timed, after one warm-up call. The
first setting ("today") is the reference for the "same result" columns. See plan 011.
"""

import argparse
import statistics
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

# Plan 011 definition of "same result".
MAX_COUNT_DIFFERENCE = 0.01
MIN_MATCHED = 0.98
MATCH_IOU = 0.9

SETTINGS = [
    ("today: batch 4, float32", dict(optimize=False, batch=4)),
    ("batch 8, float32", dict(optimize=False, batch=8)),
    ("optimised (GPU image prep), batch 4, float32", dict(half=False, batch=4)),
    ("optimised, batch 4, float16", dict(batch=4)),
    ("optimised, batch 8, float16 (default)", dict(batch=8)),
    ("float16, batch 4, resolution 640", dict(batch=4, resolution=640)),
    ("float16, batch 4, resolution 512", dict(batch=4, resolution=512)),
]


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU of every box in `a` (n, 4) with every box in `b` (m, 4), as (x1, y1, x2, y2)."""
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    lt = np.maximum(a[:, None, :2], b[None, :, :2])
    rb = np.minimum(a[:, None, 2:], b[None, :, 2:])
    inter = np.clip(rb - lt, 0, None).prod(axis=2)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    union = area_a[:, None] + area_b[None, :] - inter
    return np.divide(inter, union, out=np.zeros_like(inter), where=union > 0)


def matched_fraction(
    reference: pd.DataFrame, other: pd.DataFrame, iou=MATCH_IOU
) -> float:
    """Share of the reference person boxes that have an unused box in `other` with IoU >= iou."""
    columns = ["x1", "y1", "x2", "y2"]
    ref = reference.loc[reference.cls.eq("person")]
    oth = other.loc[other.cls.eq("person")]
    if ref.empty:
        return 1.0
    boxes = {f: g[columns].to_numpy(float) for f, g in oth.groupby("frame")}
    matched = 0
    for f, group in ref.groupby("frame"):
        ious = iou_matrix(
            group[columns].to_numpy(float), boxes.get(f, np.zeros((0, 4)))
        )
        # Greedy, best pair first: each box is used once.
        while ious.size and ious.max() >= iou:
            i, j = np.unravel_index(ious.argmax(), ious.shape)
            matched += 1
            ious[i, :] = -1
            ious[:, j] = -1
    return matched / len(ref)


def summary(dets: pd.DataFrame, frames: int) -> dict:
    return {
        "people": float(dets.cls.eq("person").sum()) / frames,
        "ball_frames": int(dets.loc[dets.cls.eq("ball"), "frame"].nunique()),
    }


def same_result(reference: pd.DataFrame, other: pd.DataFrame, frames: int) -> dict:
    ref, oth = summary(reference, frames), summary(other, frames)
    people = abs(oth["people"] - ref["people"]) <= MAX_COUNT_DIFFERENCE * ref["people"]
    ball = abs(oth["ball_frames"] - ref["ball_frames"]) <= MAX_COUNT_DIFFERENCE * max(
        ref["ball_frames"], 1
    )
    matched = matched_fraction(reference, other)
    return {
        "matched": matched,
        "ok": bool(people and ball and matched >= MIN_MATCHED),
        "people_ok": bool(people),
        "ball_ok": bool(ball),
    }


def load_frames(video: Path, count: int) -> list[tuple[int, np.ndarray]]:
    from pitch_replay.extract.video import VideoReader

    frames = []
    with VideoReader(video) as reader:
        for item in reader:
            frames.append(item)
            if len(frames) == count:
                break
    return frames


def time_setting(options: dict, frames, device: str, runs: int):
    from pitch_replay.extract.detect import RFDetrDetector

    detector = RFDetrDetector(device=device, **options)
    detector.detect(frames[: detector.batch])  # warm-up: loads weights, warms the GPU
    seconds, dets = [], None
    for _ in range(runs):
        start = time.perf_counter()
        dets = detector.detect(frames)
        seconds.append(time.perf_counter() - start)
    return len(frames) / statistics.median(seconds), dets, detector.batch


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("video", type=Path)
    parser.add_argument("--frames", type=int, default=192)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--device", default="auto")
    parser.add_argument(
        "--only", type=int, nargs="*", help="Numbers (from 1) of the settings to run"
    )
    args = parser.parse_args(argv)
    warnings.filterwarnings("ignore")
    frames = load_frames(args.video, args.frames)
    if not frames:
        print(f"no frames in {args.video}", file=sys.stderr)
        return 2
    chosen = [SETTINGS[i - 1] for i in args.only] if args.only else SETTINGS
    if SETTINGS[0] not in chosen:
        chosen.insert(0, SETTINGS[0])  # the reference is always measured first
    print(
        f"{len(frames)} frames of {frames[0][1].shape[1]}x{frames[0][1].shape[0]}, {args.runs} runs, median"
    )
    print(
        "| Setting | Frames/s | People per frame | Frames with a ball | Boxes matched | Same result |"
    )
    print("| --- | --- | --- | --- | --- | --- |")
    reference = None
    for name, options in chosen:
        fps, dets, _ = time_setting(options, frames, args.device, args.runs)
        info = summary(dets, len(frames))
        if reference is None:
            reference, verdict, matched = dets, "reference", "-"
        else:
            result = same_result(reference, dets, len(frames))
            verdict, matched = (
                ("yes" if result["ok"] else "NO"),
                f"{result['matched']:.1%}",
            )
        print(
            f"| {name} | {fps:.1f} | {info['people']:.2f} | {info['ball_frames']} | {matched} | {verdict} |",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
