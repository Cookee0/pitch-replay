"""Torso CIELAB colours and conservative per-track team/role assignment."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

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
# Learning kits for good needs more evidence than a single clip (plan 019); the caller also
# counts the blocks the tracks came from (at least two).
KIT_MIN_TRACKS = 30
# Orienting kits by the scoreboard bars (plan 019). Only guesses: not measured on a real frame yet.
ORIENT_RATIO = 0.6
ORIENT_MAX_DELTA_E = 40.0
Lab = tuple[float, float, float]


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


@dataclass(frozen=True)
class Kits:
    """The two player kits of a match, learned once and then kept fixed (plan 019)."""

    home: Lab  # median L, a, b
    away: Lab
    home_spread: float  # median distance of the team's tracks to its KMeans centre
    away_spread: float
    tracks: int  # tracks used for learning
    # True only if set by scoreboard colours or by the user
    home_confirmed: bool = False

    def to_dict(self) -> dict:
        return {
            "home": list(self.home),
            "away": list(self.away),
            "home_spread": self.home_spread,
            "away_spread": self.away_spread,
            "tracks": self.tracks,
            "home_confirmed": self.home_confirmed,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Kits":
        """Inverse of `to_dict`. A dictionary without `home_confirmed` means False."""
        try:
            return cls(
                home=_lab_triple(data["home"]),
                away=_lab_triple(data["away"]),
                home_spread=float(data["home_spread"]),
                away_spread=float(data["away_spread"]),
                tracks=int(data["tracks"]),
                home_confirmed=bool(data.get("home_confirmed", False)),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"not a valid kit description: {error!r}") from error


def _lab_triple(value) -> Lab:
    lab = tuple(float(v) for v in value)
    if len(lab) != 3:
        raise ValueError(f"a Lab colour has three numbers, got {len(lab)}")
    return lab


def swap(kits: Kits) -> Kits:
    """Exchange home and away. The user decided, so the result counts as confirmed."""
    return Kits(
        home=kits.away,
        away=kits.home,
        home_spread=kits.away_spread,
        away_spread=kits.home_spread,
        tracks=kits.tracks,
        home_confirmed=True,
    )


def orient_kits(
    kits: Kits, left_bar: Sequence[float], right_bar: Sequence[float]
) -> Kits:
    """Make the home kit the one closest to the left scoreboard bar, if that is clear.

    `left_bar` and `right_bar` are Lab colours. Two similar kits, or a bar colour far
    from its kit, leave `kits` unchanged: an ambiguous colour never becomes a guess.
    """
    left, right = np.asarray(left_bar, float), np.asarray(right_bar, float)
    if left.shape != (3,) or right.shape != (3,):
        raise ValueError("a bar colour needs three Lab numbers")
    if not (np.isfinite(left).all() and np.isfinite(right).all()):
        return kits
    home, away = np.asarray(kits.home), np.asarray(kits.away)

    def d(a, b):
        return float(np.linalg.norm(a - b))

    keep = d(home, left) + d(away, right)
    swapped = d(home, right) + d(away, left)
    if min(keep, swapped) >= ORIENT_RATIO * max(keep, swapped):
        return kits
    if keep < swapped:
        first, second = d(home, left), d(away, right)
    else:
        first, second = d(away, left), d(home, right)
    if max(first, second) > ORIENT_MAX_DELTA_E:
        return kits
    if keep < swapped:
        return replace(kits, home_confirmed=True)
    return swap(kits)


def _candidates(colours, positions, pitch_length, pitch_width):
    """Per-track median positions, the coloured tracks that lie on the pitch, empty roles."""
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
    return med, c, pd.DataFrame({"track_id": allowed, "role": "unknown"})


def _fit_kits(c: pd.DataFrame, min_tracks: int):
    """Two kit clusters of the coloured tracks, or None without enough evidence."""
    if len(c) < min_tracks:
        return None
    features = c[["L", "a", "b"]].to_numpy()
    # Avoid a convergence warning when both kits have the same colour.
    if len(np.unique(features, axis=0)) < 2:
        return None
    km = KMeans(n_clusters=2, random_state=0, n_init=10).fit(features)
    centres = km.cluster_centers_
    # A referee/keeper kit is not evidence of a second player kit. Require
    # both clusters to be supported by several tracks and a substantial share.
    support = np.bincount(km.labels_, minlength=2)
    if (
        support.min() < max(3, 0.2 * len(c))
        or np.linalg.norm(centres[0] - centres[1]) < 10
    ):
        return None
    return features, km.labels_, centres


def _home_cluster(positions: pd.DataFrame, labels: pd.Series) -> int:
    """The cluster further left in the first second: the provisional home team."""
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
    return int(team_x.idxmin())


def _spread(features, labels, centres) -> np.ndarray:
    """Robust spread per kit; no fixed quota of players becomes referees."""
    dist = np.linalg.norm(features - centres[labels], axis=1)
    return np.array([np.median(dist[labels == i]) for i in range(2)])


def _kit_medians(features, labels) -> np.ndarray:
    # Medians: the officials themselves pull the mean of a dark kit towards black.
    return np.array([np.median(features[labels == i], axis=0) for i in range(2)])


def learn_kits(
    colours: pd.DataFrame,
    positions: pd.DataFrame,
    pitch_length: float = 105.0,
    pitch_width: float = 68.0,
    min_tracks: int = KIT_MIN_TRACKS,
) -> Kits | None:
    """Find the two player kits, or None when the evidence is not enough.

    Enough evidence (plan 019): at least `min_tracks` coloured tracks on the pitch (default
    `KIT_MIN_TRACKS`, 30), both kits supported by several tracks, and the kits at least
    delta E 10 apart. The function does not know blocks: the caller must feed it tracks
    from at least two blocks (plan 020 counts them). `assign_roles` uses 6 tracks for a
    single clip. The home kit is the one further left in the first second of `positions`
    and is not confirmed.
    """
    _, c, _ = _candidates(colours, positions, pitch_length, pitch_width)
    fit = _fit_kits(c, min_tracks)
    if fit is None:
        return None
    features, km_labels, centres = fit
    home = _home_cluster(positions, pd.Series(km_labels, index=c.track_id))
    spread = _spread(features, km_labels, centres)
    medians = _kit_medians(features, km_labels)
    return Kits(
        home=tuple(float(v) for v in medians[home]),
        away=tuple(float(v) for v in medians[1 - home]),
        home_spread=float(spread[home]),
        away_spread=float(spread[1 - home]),
        tracks=len(c),
    )


def _classify(
    positions,
    med,
    c,
    labels: pd.Series,
    centres,
    spread,
    kit_medians,
    home: int,
    pitch_length,
    pitch_width,
    side_team: Callable[[pd.Series], Callable[[int, float], str]],
) -> dict:
    """Role of each coloured track, given which kit cluster each one belongs to.

    `side_team(outlier)` returns a function (track id, median x) -> "home", "away" or
    "unknown" for a goalkeeper or odd-coloured player near a goal.
    """
    features = c[["L", "a", "b"]].to_numpy()
    threshold = np.maximum(15.0, 4 * spread)
    distances = np.linalg.norm(features[:, None, :] - centres[None, :, :], axis=2)
    outlier = pd.Series((distances > threshold[None, :]).all(axis=1), index=c.track_id)
    # Assistants stand on the touchline, so weaker colour evidence is enough there.
    touchline = med.y.abs().reindex(c.track_id) >= pitch_width / 2 - TOUCHLINE_M
    assistant = touchline & (distances > np.maximum(15.0, 2.5 * spread)[None, :]).all(
        axis=1
    )
    black = pd.Series(
        (features[:, 0] < OFFICIAL_MAX_L)
        & (np.linalg.norm(features[:, 1:], axis=1) < OFFICIAL_MAX_CHROMA)
        & (
            np.linalg.norm(features[:, None, :] - kit_medians[None, :, :], axis=2)
            > OFFICIAL_MIN_DELTA_E
        ).all(axis=1),
        index=c.track_id,
    )
    outlier |= black
    resolve_side = side_team(outlier)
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
            else:
                assigned[tid] = resolve_side(tid, x)
    return assigned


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
    med, c, result = _candidates(colours, positions, pitch_length, pitch_width)
    fit = _fit_kits(c, 6)
    if fit is None:
        return result, defaults
    features, km_labels, centres = fit
    labels = pd.Series(km_labels, index=c.track_id)
    home = _home_cluster(positions, labels)

    def side_team(outlier):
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

        def resolve(tid, x):
            if periods:
                # Compare only with the team averages of the period the track is in.
                track = by_track.get_group(tid)
                where = _period_index(track.frame, periods)
                if not (where >= 0).any():
                    return "unknown"
                period = int(np.bincount(where[where >= 0]).argmax())
                here = float(track.x[where == period].median())
                side = side_by_period[period]
                cluster = (
                    min(side.index, key=lambda k: abs(side[k] - here))
                    if len(side) == 2
                    else labels[tid]
                )
            else:
                # Same side as the team's mean formation, regardless of kit colour.
                cluster = (
                    min(side_x.index, key=lambda k: abs(side_x[k] - x))
                    if len(side_x)
                    else labels[tid]
                )
            return "home" if cluster == home else "away"

        return resolve

    assigned = _classify(
        positions,
        med,
        c,
        labels,
        centres,
        _spread(features, km_labels, centres),
        _kit_medians(features, km_labels),
        home,
        pitch_length,
        pitch_width,
        side_team,
    )
    result["role"] = result.track_id.map(assigned).fillna("unknown")
    return result, {
        "home_colour": _hex(centres[home]),
        "away_colour": _hex(centres[1 - home]),
    }


def roles_from_kits(
    colours: pd.DataFrame,
    positions: pd.DataFrame,
    kits: Kits,
    home_side: str | None = None,
    pitch_length: float = 105.0,
    pitch_width: float = 68.0,
) -> pd.DataFrame:
    """Give every track a role from fixed `kits`; works for a block with few players.

    `home_side` ("left" or "right") is the side of the goal the home team defends. A
    goalkeeper or odd-coloured player near a goal belongs to the team defending it. Without
    `home_side` that player is `unknown`, not a guess.
    """
    if home_side not in ("left", "right", None):
        raise ValueError(
            f"home_side must be 'left', 'right' or None, not {home_side!r}"
        )
    med, c, result = _candidates(colours, positions, pitch_length, pitch_width)
    if c.empty:
        return result
    centres = np.array([kits.home, kits.away], float)
    features = c[["L", "a", "b"]].to_numpy()
    nearest = np.linalg.norm(features[:, None, :] - centres[None, :, :], axis=2).argmin(
        axis=1
    )
    labels = pd.Series(nearest, index=c.track_id)

    def side_team(_outlier):
        def resolve(_tid, x):
            if home_side is None:
                return "unknown"
            home_x_is_negative = home_side == "left"
            return "home" if (x < 0) == home_x_is_negative else "away"

        return resolve

    assigned = _classify(
        positions,
        med,
        c,
        labels,
        centres,
        np.array([kits.home_spread, kits.away_spread]),
        centres,
        0,
        pitch_length,
        pitch_width,
        side_team,
    )
    result["role"] = result.track_id.map(assigned).fillna("unknown")
    return result
