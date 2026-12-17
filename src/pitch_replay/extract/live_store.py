"""The session folder of a live recording: detections saved while the stream runs.

Layout inside the session folder (``<output>/live``)::

    session.json
    part-001/recording.ts
    part-001/detections-00001.parquet
    part-002/...

A *part* is one connection; a reconnect starts a new part and its frames count from 0
again. Every file is written to a temporary path and then replaced, so a crash leaves
either the old file or the new one. The stream URL is never stored, because it can
contain a key or passphrase.
"""

import json
from pathlib import Path

import pandas as pd

from .detect import DET_COLUMNS
from .pipeline import _atomic_parquet, _replacing

SESSION_VERSION = 1
STATES = ("recording", "complete", "failed")
_PART_FIELDS = ("received", "detected", "dropped")


class LiveStore:
    def __init__(self, folder: Path, detect_stride: int, state: str, parts: list):
        self.folder = Path(folder)
        self.detect_stride = detect_stride
        self.state = state
        self.parts = parts

    @classmethod
    def create(cls, folder: Path, detect_stride: int) -> "LiveStore":
        """Start a new session. An existing session is never overwritten."""
        if detect_stride < 1:
            raise ValueError("detect_stride must be positive")
        folder = Path(folder)
        if cls.has_parts(folder):
            raise FileExistsError(f"{folder} already holds a live session")
        folder.mkdir(parents=True, exist_ok=True)
        store = cls(folder, detect_stride, "recording", [])
        store._write()
        return store

    @classmethod
    def has_parts(cls, folder: Path) -> bool:
        """True if a session in this folder has received a connection already.

        A session whose first connection never opened holds nothing, so a new
        session may replace it.
        """
        if not (Path(folder) / "session.json").is_file():
            return False
        return bool(cls.open(folder).parts)

    @classmethod
    def open(cls, folder: Path) -> "LiveStore":
        folder = Path(folder)
        path = folder / "session.json"
        if not path.is_file():
            raise FileNotFoundError(f"No live session in {folder}")
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("session_version") != SESSION_VERSION:
            raise ValueError(
                f"Unsupported session_version {data.get('session_version')!r} in {path}"
            )
        return cls(folder, data["detect_stride"], data["state"], data["parts"])

    @property
    def next_part(self) -> int:
        return len(self.parts) + 1

    def part_dir(self, part: int) -> Path:
        return self.folder / f"part-{part:03d}"

    def recording(self, part: int) -> Path:
        return self.part_dir(part) / "recording.ts"

    def start_part(self, width: int, height: int, fps: float) -> int:
        number = self.next_part
        self.part_dir(number).mkdir(parents=True, exist_ok=True)
        self.parts.append(
            {
                "part": number,
                "width": int(width),
                "height": int(height),
                "fps": float(fps),
                "received": 0,
                "detected": 0,
                "dropped": 0,
            }
        )
        self._write()
        return number

    def append(self, detections: pd.DataFrame):
        """Save one chunk of detections to the current part."""
        if not self.parts:
            raise ValueError("call start_part before append")
        if list(detections.columns) != DET_COLUMNS:
            raise ValueError(
                f"detection columns must be {DET_COLUMNS}, got {list(detections.columns)}"
            )
        folder = self.part_dir(len(self.parts))
        existing = [_chunk_number(p) for p in _chunks(folder)]
        number = max(existing, default=0) + 1
        _atomic_parquet(_typed(detections), folder / f"detections-{number:05d}.parquet")

    def update(self, stats):
        """Store the counters of the current part. ``stats`` is a ``LiveStats``."""
        if not self.parts:
            raise ValueError("call start_part before update")
        for field in _PART_FIELDS:
            self.parts[-1][field] = int(getattr(stats, field))
        self._write()

    def finish(self, state: str):
        if state not in STATES:
            raise ValueError(f"state must be one of {STATES}, got {state!r}")
        self.state = state
        self._write()

    def load_detections(self, part: int) -> pd.DataFrame:
        if not 1 <= part <= len(self.parts):
            raise ValueError(
                f"part {part} does not exist; the session has {len(self.parts)}"
            )
        tables = [pd.read_parquet(p) for p in _chunks(self.part_dir(part))]
        tables = [t for t in tables if len(t)]
        if not tables:
            return _typed(pd.DataFrame(columns=DET_COLUMNS))
        return pd.concat(tables, ignore_index=True)

    def _write(self):
        data = {
            "session_version": SESSION_VERSION,
            "state": self.state,
            "detect_stride": self.detect_stride,
            "parts": self.parts,
        }
        with _replacing(self.folder / "session.json") as temporary:
            temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _chunks(folder: Path) -> list[Path]:
    """Finished chunks in order. Temporary files of an interrupted write do not match."""
    return sorted(
        p
        for p in folder.glob("detections-*.parquet")
        if p.stem.removeprefix("detections-").isdigit()
    )


def _chunk_number(path: Path) -> int:
    return int(path.stem.removeprefix("detections-"))


def _typed(detections: pd.DataFrame) -> pd.DataFrame:
    """Fix the column types, so an empty chunk reads back like a full one."""
    types = {c: "float64" for c in DET_COLUMNS}
    types.update(frame="int64", cls="object")  # cls is a name such as "person"
    return detections.astype(types).reset_index(drop=True)
