"""Torso CIELAB colours and conservative per-track team/role assignment."""

from collections.abc import Sequence

import cv2
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from ..tracking import DEFAULT_TEAM_COLOURS, Period
from .calibration import grass_mask
from .video import VideoReader

TURF_DELTA_E = 18.0
# Officials in black: dark, nearly colourless, and not close to either kit.
OFFICIAL_MAX_L, OFFICIAL_MAX_CHROMA, OFFICIAL_MIN_DELTA_E = 45.0, 12.0, 15.0
TOUCHLINE_M = 1.5


def _lab(bgr):
    return cv2.cvtColor(bgr.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)


def _turf_references(image, r):
    """Median turf colour on each side of a player's lower body.

    The grass hue range also covers yellow and green kits, so it only nominates
    turf here; the torso is compared with the turf actually found.
    """
    h, w = image.shape[:2]
    margin = max(4, int(0.5 * (r.x2 - r.x1)))
    y1, y2 = max(0, int((r.y1 + r.y2) / 2)), min(h, int(np.ceil(r.y2)))
    references = []
    for x1, x2 in [
        (int(r.x1) - margin, int(r.x1)),
        (int(np.ceil(r.x2)), int(np.ceil(r.x2)) + margin),
    ]:
        strip = image[y1:y2, max(0, x1) : max(0, min(w, x2))]
        if strip.size == 0:
            continue
        grass = grass_mask(strip) > 0
        if grass.mean() >= 0.3:
            references.append(np.median(_lab(strip)[grass], axis=0))
    return references


def track_colours(
    tracks: pd.DataFrame, reader: VideoReader, samples_per_track: int = 12
) -> pd.DataFrame:
    requests = {}
    for tid, g in tracks.groupby("track_id"):
        for i in np.unique(
            np.linspace(0, len(g) - 1, min(samples_per_track, len(g))).astype(int)
        ):
            row = g.iloc[i]
            requests.setdefault(int(row.frame), []).append((int(tid), row))
    samples = {int(t): [] for t in tracks.track_id.unique()}
    for f, image in reader:
        rows = requests.get(f)
        if rows is None:
            continue
        h, w = image.shape[:2]
        for tid, r in rows:
            bw, bh = r.x2 - r.x1, r.y2 - r.y1
            x1, x2 = max(0, int(r.x1 + 0.2 * bw)), min(w, int(np.ceil(r.x2 - 0.2 * bw)))
            y1, y2 = (
                max(0, int(r.y1 + 0.18 * bh)),
                min(h, int(np.ceil(r.y1 + 0.55 * bh))),
            )
            crop = image[y1:y2, x1:x2]
            if crop.size == 0:
                continue
            lab = _lab(crop)
            keep = np.ones(crop.shape[:2], bool)
            for turf in _turf_references(image, r):
                keep &= np.linalg.norm(lab - turf, axis=2) > TURF_DELTA_E
            # Grass hues in the minority are blurred edges; in the majority, the kit.
            other = keep & (grass_mask(crop) == 0)
            if 2 * other.sum() >= keep.sum():
                keep = other
            if keep.sum() < 2:
                continue
            samples[tid].append(np.median(lab[keep], axis=0))
    return pd.DataFrame(
        [(t, *np.median(s, axis=0)) for t, s in samples.items() if s],
        columns=["track_id", "L", "a", "b"],
    )


def _hex(lab):
    rgb = cv2.cvtColor(np.array([[lab]], np.float32), cv2.COLOR_LAB2RGB)[0, 0]
    return "#" + "".join(
        f"{v:02X}" for v in np.clip(np.rint(rgb * 255), 0, 255).astype(int)
    )


def _period_index(frames, periods) -> np.ndarray:
    """Index of the period (in the sorted list) holding each frame; -1 outside all."""
    starts = np.array([p.start_frame for p in periods])
    ends = np.array([p.end_frame for p in periods])
    frames = np.asarray(frames)
    index = np.searchsorted(starts, frames, side="right") - 1
    inside = (index >= 0) & (frames <= ends[np.clip(index, 0, None)])
    return np.where(inside, index, -1)


def assign_roles(
    colours: pd.DataFrame,
    positions: pd.DataFrame,
    pitch_length: float = 105.0,
    pitch_width: float = 68.0,
    periods: Sequence[Period] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Give every track a role.

    A goalkeeper or other odd-coloured player joins the team that stands on its
    side of the pitch. After the teams change ends that side is only meaningful
    within one period, so `periods` makes the comparison per period. A track
    outside every period then has no team (`unknown`). Without `periods` the
    teams are compared over the whole clip, which is unreliable after a change
    of ends (mistake M-003).
    """
    periods = sorted(periods or [], key=lambda p: p.start_frame)
    defaults = {
        "home_colour": DEFAULT_TEAM_COLOURS["home"],
        "away_colour": DEFAULT_TEAM_COLOURS["away"],
    }
    med = positions.groupby("track_id")[["x", "y"]].median()
    outside = (positions.x.abs() > pitch_length / 2) | (
        positions.y.abs() > pitch_width / 2
    )
    fraction = outside.groupby(positions.track_id).mean()
    allowed = med.index[
        (med.x.abs() <= pitch_length / 2 + 0.5)
        & (med.y.abs() <= pitch_width / 2 + 0.5)
        & (fraction <= 0.5)
    ]
    c = (
        colours.loc[colours.track_id.isin(allowed)]
        .dropna(subset=["L", "a", "b"])
        .drop_duplicates("track_id")
    )
    result = pd.DataFrame({"track_id": allowed, "role": "unknown"})
    if len(allowed) < 6 or len(c) < 6:
        return result, defaults
    features = c[["L", "a", "b"]].to_numpy()
    # Avoid a convergence warning when both kits have the same colour.
    if len(np.unique(features, axis=0)) < 2:
        return result, defaults
    km = KMeans(n_clusters=2, random_state=0, n_init=10).fit(features)
    centres = km.cluster_centers_
    # A referee/keeper kit is not evidence of a second player kit. Require
    # both clusters to be supported by several tracks and a substantial share.
    support = np.bincount(km.labels_, minlength=2)
    if (
        support.min() < max(3, 0.2 * len(c))
        or np.linalg.norm(centres[0] - centres[1]) < 10
    ):
        return result, defaults
    labels = pd.Series(km.labels_, index=c.track_id)
    dist = np.linalg.norm(features - centres[km.labels_], axis=1)
    # Robust spread per kit; no fixed quota of players becomes referees.
    spread = np.array([np.median(dist[km.labels_ == i]) for i in range(2)])
    threshold = np.maximum(15.0, 4 * spread)
    distances = np.linalg.norm(features[:, None, :] - centres[None, :, :], axis=2)
    outlier = pd.Series((distances > threshold[None, :]).all(axis=1), index=c.track_id)
    # Assistants stand on the touchline, so weaker colour evidence is enough there.
    touchline = med.y.abs().reindex(c.track_id) >= pitch_width / 2 - TOUCHLINE_M
    assistant = touchline & (distances > np.maximum(15.0, 2.5 * spread)[None, :]).all(
        axis=1
    )
    # Medians: the officials themselves pull the mean of a dark kit towards black.
    kits = np.array([np.median(features[km.labels_ == i], axis=0) for i in range(2)])
    black = pd.Series(
        (features[:, 0] < OFFICIAL_MAX_L)
        & (np.linalg.norm(features[:, 1:], axis=1) < OFFICIAL_MAX_CHROMA)
        & (
            np.linalg.norm(features[:, None, :] - kits[None, :, :], axis=2)
            > OFFICIAL_MIN_DELTA_E
        ).all(axis=1),
        index=c.track_id,
    )
    outlier |= black
    # Prefer explicit timestamps; the pipeline supplies t. Otherwise fps may be in attrs.
    if "t" in positions:
        early = positions.loc[positions.t < positions.t.min() + 1]
    elif "fps" in positions.attrs:
        early = positions.loc[
            positions.frame < positions.frame.min() + positions.attrs["fps"]
        ]
    else:
        early = positions.loc[positions.frame.eq(positions.frame.min())]
    early = early.loc[early.track_id.isin(labels.index)]
    team_x = (
        early.assign(cluster=early.track_id.map(labels)).groupby("cluster").x.mean()
    )
    if len(team_x) < 2:
        team_x = (
            positions.loc[positions.track_id.isin(labels.index)]
            .assign(cluster=lambda d: d.track_id.map(labels))
            .groupby("cluster")
            .x.mean()
        )
    home = int(team_x.idxmin())
    side_rows = positions.loc[
        positions.track_id.isin(labels.index)
        & ~positions.track_id.map(outlier).fillna(False).astype(bool)
    ].assign(cluster=lambda d: d.track_id.map(labels))
    side_x = side_rows.groupby("cluster").x.mean()
    side_by_period = {}
    if periods:
        in_period = _period_index(side_rows.frame, periods)
        side_by_period = {
            i: side_rows.loc[in_period == i].groupby("cluster").x.mean()
            for i in range(len(periods))
        }
        by_track = positions.groupby("track_id")
    assigned = {
        int(t): "home" if label == home else "away" for t, label in labels.items()
    }
    classes = (
        positions.groupby("track_id").cls.agg(lambda v: v.mode().iloc[0])
        if "cls" in positions
        else pd.Series(dtype=str)
    )
    for tid in labels.index:
        cls = classes.get(tid, "person")
        if cls == "referee" or (cls != "goalkeeper" and assistant[tid]):
            assigned[tid] = "referee"
            continue
        if cls == "goalkeeper" or outlier[tid]:
            x = med.loc[tid, "x"]
            if cls != "goalkeeper" and pitch_length / 2 - abs(x) > 25:
                assigned[tid] = "referee"
            elif periods:
                # Compare only with the team averages of the period the track is in.
                track = by_track.get_group(tid)
                where = _period_index(track.frame, periods)
                if not (where >= 0).any():
                    assigned[tid] = "unknown"
                    continue
                period = int(np.bincount(where[where >= 0]).argmax())
                here = float(track.x[where == period].median())
                side = side_by_period[period]
                cluster = (
                    min(side.index, key=lambda k: abs(side[k] - here))
                    if len(side) == 2
                    else labels[tid]
                )
                assigned[tid] = "home" if cluster == home else "away"
            else:
                # Same side as the team's mean formation, regardless of kit colour.
                cluster = (
                    min(side_x.index, key=lambda k: abs(side_x[k] - x))
                    if len(side_x)
                    else labels[tid]
                )
                assigned[tid] = "home" if cluster == home else "away"
    result["role"] = result.track_id.map(assigned).fillna("unknown")
    return result, {
        "home_colour": _hex(centres[home]),
        "away_colour": _hex(centres[1 - home]),
    }
