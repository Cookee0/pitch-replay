"""Saved analyses: statistics and events of a clip, stored next to the clip.

An analysis is a folder `CLIP_FOLDER/analyses/<UTC time>-<label>/` with `analysis.json` and
`events.parquet`. It never needs the video. The format is described in docs/tracking-format.md.
Later plans add one entry per statistic to `run_analysis`.
"""

import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import __version__
from .stats import summary
from .tracking import Clip, MatchMeta

ANALYSIS_VERSION = 1
ANALYSES_DIR = "analyses"
ANALYSIS_FILE = "analysis.json"
EVENTS_FILE = "events.parquet"

# Files that make up a clip for the fingerprint. `view.parquet` is optional.
FINGERPRINT_FILES = ("match.json", "frames.parquet", "view.parquet")

# Parameter names that `run_analysis` knows. Later plans add their names here.
PARAMETERS: dict[str, object] = {}

EVENT_COLUMNS = [
    "event_id",
    "type",
    "team",
    "start_frame",
    "end_frame",
    "x_start",
    "y_start",
    "x_end",
    "y_end",
    "outcome",
    "source",
    "confidence",
]
_INT_COLUMNS = ("event_id", "start_frame", "end_frame")
_FLOAT_COLUMNS = ("x_start", "y_start", "x_end", "y_end", "confidence")
_TEXT_COLUMNS = ("type", "team", "outcome", "source")
_TEAMS = ("home", "away")
_SOURCES = ("auto", "manual")
_INT32 = np.iinfo(np.int32)
_JSON_KEYS = (
    "analysis_version",
    "package_version",
    "created_at",
    "label",
    "clip_fingerprint",
    "parameters",
    "results",
)


class AnalysisFormatError(ValueError):
    """A saved analysis, or an events table, does not follow the format."""


@dataclass
class Analysis:
    package_version: str
    created_at: str
    label: str
    clip_fingerprint: str
    parameters: dict
    results: dict
    events: pd.DataFrame = field(default_factory=lambda: empty_events())
    analysis_version: int = ANALYSIS_VERSION
    name: str | None = None  # folder name; set by save_analysis and load_analysis


@dataclass
class AnalysisEntry:
    """One folder in `analyses/`: readable (analysis set) or not (error set).

    `analysis.events` is empty here on purpose; call `load_analysis(path)` to read the events.
    """

    name: str
    analysis: Analysis | None
    error: str | None
    outdated: bool | None


# --- events -----------------------------------------------------------------


def empty_events() -> pd.DataFrame:
    """A table without rows that has every column in its final type."""
    frame = pd.DataFrame(
        {
            **{c: pd.Series([], dtype="int32") for c in _INT_COLUMNS},
            **{c: pd.Series([], dtype="string") for c in _TEXT_COLUMNS},
            **{c: pd.Series([], dtype="float32") for c in _FLOAT_COLUMNS},
        }
    )
    return frame[EVENT_COLUMNS]


def _fail(message: str):
    raise AnalysisFormatError(f"invalid events: {message}")


def validate_events(df: pd.DataFrame, meta: MatchMeta) -> pd.DataFrame:
    """Check an events table and return it in the documented column types."""
    return _validate_events(df, meta.n_frames)


def _validate_events(df: pd.DataFrame, n_frames: int) -> pd.DataFrame:
    if list(df.columns) != EVENT_COLUMNS:
        _fail(f"columns must be {EVENT_COLUMNS}, found {list(df.columns)}")
    result = {}
    for column in _INT_COLUMNS:
        values = pd.to_numeric(df[column], errors="coerce")
        whole = values.notna() & (values == np.floor(values.fillna(0)))
        if not whole.all():
            _fail(f"{column} must contain whole numbers and no gaps")
        if values.min() < _INT32.min or values.max() > _INT32.max:
            _fail(f"{column} is out of the int32 range")
        result[column] = values.astype("int32")
    for column in _FLOAT_COLUMNS:
        try:
            values = pd.to_numeric(df[column], errors="raise")
        except (TypeError, ValueError):
            _fail(f"{column} must be numbers or empty")
        if np.isinf(values.astype("float64")).any():
            _fail(f"{column} must be finite or empty")
        result[column] = values.astype("float32")
    for column in _TEXT_COLUMNS:
        values = df[column]
        if not all(isinstance(v, str) or pd.isna(v) for v in values):
            _fail(f"{column} must be text or empty")
        result[column] = values.astype("string")
    frame = pd.DataFrame(result)[EVENT_COLUMNS]

    if frame.event_id.duplicated().any():
        _fail("event_id must be unique")
    if frame.type.isna().any() or (frame.type.fillna("") == "").any():
        _fail("type must not be empty")
    if not (frame.team.isna() | frame.team.isin(_TEAMS)).all():
        _fail(f"team must be one of {_TEAMS} or empty")
    if not frame.source.isin(_SOURCES).all():
        _fail(f"source must be one of {_SOURCES}")
    if (frame.start_frame < 0).any() or (frame.end_frame >= n_frames).any():
        _fail(f"frames must lie in 0..{n_frames - 1}")
    if (frame.start_frame > frame.end_frame).any():
        _fail("start_frame must not be after end_frame")
    confidence = frame.confidence.dropna()
    if ((confidence < 0) | (confidence > 1)).any():
        _fail("confidence must be between 0 and 1")
    return frame.reset_index(drop=True)


# --- fingerprint ------------------------------------------------------------


def clip_fingerprint(folder: Path) -> str:
    """SHA-256 over the name and the bytes of the clip's data files.

    An analysis whose fingerprint differs from the clip's is outdated. Other files in the
    folder (boxes, analyses, the video) are not part of it.
    """
    folder = Path(folder)
    digest = hashlib.sha256()
    for name in FINGERPRINT_FILES:
        path = folder / name
        if not path.exists():
            if name == "view.parquet":
                continue
            raise FileNotFoundError(f"{path} is missing; is this a clip folder?")
        digest.update(name.encode("utf-8") + b"\0")
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    return digest.hexdigest()


# --- running ----------------------------------------------------------------


def run_analysis(
    clip: Clip, parameters: dict | None = None, label: str = ""
) -> Analysis:
    """Calculate everything for a clip that was saved to or loaded from a folder."""
    parameters = dict(parameters or {})
    unknown = sorted(set(parameters) - set(PARAMETERS))
    if unknown:
        known = ", ".join(sorted(PARAMETERS)) or "none"
        raise ValueError(
            f"unknown parameter: {', '.join(unknown)} (known parameters: {known})"
        )
    if clip._folder is None:
        raise ValueError(
            "the clip must be saved to a folder first, so the analysis can name its data"
        )
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return Analysis(
        package_version=__version__,
        created_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        label=label.strip(),
        clip_fingerprint=clip_fingerprint(clip._folder),
        parameters=parameters,
        results={"summary": summary(clip)},
        events=validate_events(empty_events(), clip.meta),
    )


# --- saving and loading -----------------------------------------------------


def _folder_name(analysis: Analysis) -> str:
    try:
        moment = datetime.strptime(analysis.created_at, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise AnalysisFormatError(
            f"invalid created_at: {analysis.created_at!r}"
        ) from exc
    label = re.sub(r"[^a-z0-9]+", "-", analysis.label.lower()).strip("-")
    label = label[:40].strip("-")
    stamp = moment.strftime("%Y%m%d-%H%M%S")
    return f"{stamp}-{label}" if label else stamp


def _nan_to_none(value):
    """Unknown is null in JSON. A NaN or infinite float from a statistic becomes None."""
    if isinstance(value, dict):
        return {k: _nan_to_none(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_nan_to_none(v) for v in value]
    if isinstance(value, (float, np.floating)) and not np.isfinite(value):
        return None
    return value


def _json_text(analysis: Analysis) -> str:
    data = _nan_to_none(
        {
            "analysis_version": analysis.analysis_version,
            "package_version": analysis.package_version,
            "created_at": analysis.created_at,
            "label": analysis.label,
            "clip_fingerprint": analysis.clip_fingerprint,
            "parameters": analysis.parameters,
            "results": analysis.results,
        }
    )
    return json.dumps(data, indent=2, allow_nan=False) + "\n"


def save_analysis(analysis: Analysis, clip_folder: Path) -> Path:
    """Write a new analysis folder and return it. An existing one is never touched."""
    clip_folder = Path(clip_folder)
    events = _validate_events(analysis.events, _n_frames(clip_folder))
    text = _json_text(analysis)
    base = _folder_name(analysis)
    root = clip_folder / ANALYSES_DIR
    root.mkdir(exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".tmp-", dir=root))
    try:
        (temporary / ANALYSIS_FILE).write_text(text, encoding="utf-8")
        events.to_parquet(temporary / EVENTS_FILE, index=False)
        number = 1
        while True:
            name = base if number == 1 else f"{base}-{number}"
            target = root / name
            if not target.exists():
                try:
                    _rename(temporary, target)
                except OSError:
                    if target.exists():  # somebody else was faster; try the next name
                        number += 1
                        continue
                    raise
                break
            number += 1
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    analysis.name = name
    return target


def _rename(source: Path, target: Path) -> None:
    """Rename a folder. On Windows a virus scanner or indexer may briefly hold a new file."""
    for attempt in range(5):
        try:
            os.rename(source, target)
            return
        except PermissionError:
            if attempt == 4 or target.exists():
                raise
            time.sleep(0.05 * (attempt + 1))


def _n_frames(clip_folder: Path) -> int:
    """Read only the frame count; loading the whole clip would be slow for a match."""
    try:
        data = json.loads((clip_folder / "match.json").read_text(encoding="utf-8"))
        return int(data["n_frames"])
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise AnalysisFormatError(
            f"cannot read match.json of {clip_folder}: {exc}"
        ) from exc


def load_analysis(folder: Path, with_events: bool = True) -> Analysis:
    """Read one analysis folder; raises AnalysisFormatError if it cannot be used."""
    folder = Path(folder)
    try:
        data = json.loads((folder / ANALYSIS_FILE).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise AnalysisFormatError("analysis.json must contain an object")
        version = data.get("analysis_version")
        if isinstance(version, bool) or version != ANALYSIS_VERSION:
            raise AnalysisFormatError(
                f"unsupported analysis_version: {data.get('analysis_version')}"
            )
        missing = [k for k in _JSON_KEYS if k not in data]
        if missing:
            raise AnalysisFormatError(f"analysis.json lacks: {', '.join(missing)}")
        if not isinstance(data["parameters"], dict) or not isinstance(
            data["results"], dict
        ):
            raise AnalysisFormatError("parameters and results must be objects")
        if not (folder / EVENTS_FILE).is_file():
            raise AnalysisFormatError(f"{EVENTS_FILE} is missing")
        events = empty_events()
        if with_events:
            events = _validate_events(
                pd.read_parquet(folder / EVENTS_FILE), _frames_of_clip_around(folder)
            )
        for key in ("package_version", "created_at", "label", "clip_fingerprint"):
            if not isinstance(data[key], str):
                raise AnalysisFormatError(f"{key} must be text")
        return Analysis(
            package_version=data["package_version"],
            created_at=data["created_at"],
            label=data["label"],
            clip_fingerprint=data["clip_fingerprint"],
            parameters=data["parameters"],
            results=data["results"],
            events=events,
            analysis_version=data["analysis_version"],
            name=folder.name,
        )
    except AnalysisFormatError:
        raise
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise AnalysisFormatError(f"invalid analysis: {exc}") from exc


def _frames_of_clip_around(folder: Path) -> int:
    """The clip's frame count for the range check; without the clip, no upper limit."""
    try:
        return _n_frames(folder.parent.parent)
    except AnalysisFormatError:
        return int(_INT32.max) + 1


def list_analyses(clip_folder: Path) -> list[AnalysisEntry]:
    """All analyses of a clip, oldest first. Unreadable folders are listed with their error."""
    root = Path(clip_folder) / ANALYSES_DIR
    if not root.is_dir():
        return []
    try:
        current = clip_fingerprint(clip_folder)
    except OSError:
        current = None
    entries = []
    for path in sorted(root.iterdir()):
        if not path.is_dir() or path.name.startswith("."):
            continue
        try:
            loaded = load_analysis(path, with_events=False)
        except AnalysisFormatError as exc:
            entries.append(AnalysisEntry(path.name, None, str(exc), None))
            continue
        outdated = None if current is None else loaded.clip_fingerprint != current
        entries.append(AnalysisEntry(path.name, loaded, None, outdated))
    return entries


def safe_analysis_path(clip_folder: Path, name: str) -> Path:
    """The folder of a named analysis. Names with a path are rejected."""
    if (
        not name
        or name.startswith(".")
        or name != Path(name).name
        or any(c in name for c in "/\\:")
    ):
        raise ValueError(f"not an analysis name: {name!r}")
    path = Path(clip_folder) / ANALYSES_DIR / name
    if not path.is_dir():
        raise ValueError(f"no analysis named {name!r} in {clip_folder}")
    return path


__all__ = [
    "ANALYSIS_VERSION",
    "Analysis",
    "AnalysisEntry",
    "AnalysisFormatError",
    "EVENT_COLUMNS",
    "clip_fingerprint",
    "empty_events",
    "list_analyses",
    "load_analysis",
    "run_analysis",
    "safe_analysis_path",
    "save_analysis",
    "validate_events",
]
