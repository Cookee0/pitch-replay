import json

import pandas as pd
import pytest

from pitch_replay.extract.detect import DET_COLUMNS
from pitch_replay.extract.live import LiveStats
from pitch_replay.extract.live_store import LiveStore


def detections(frames, cls=0):
    return pd.DataFrame(
        {
            "frame": list(frames),
            "x1": 10.0,
            "y1": 20.0,
            "x2": 30.0,
            "y2": 60.0,
            "confidence": 0.9,
            "cls": cls,
        }
    )[DET_COLUMNS]


def test_round_trip(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=2)
    assert store.start_part(1280, 720, 30.0) == 1
    store.append(detections([0, 2, 4]))
    store.append(detections([6, 8], cls=1))
    store.update(LiveStats(received=10, dropped=1, detected=5))
    store.finish("complete")

    again = LiveStore.open(tmp_path / "live")
    assert again.state == "complete"
    assert again.detect_stride == 2
    assert again.parts == [
        {
            "part": 1,
            "width": 1280,
            "height": 720,
            "fps": 30.0,
            "received": 10,
            "detected": 5,
            "dropped": 1,
        }
    ]
    loaded = again.load_detections(1)
    assert list(loaded.columns) == DET_COLUMNS
    assert loaded.frame.tolist() == [0, 2, 4, 6, 8]
    assert loaded.cls.tolist() == [0, 0, 0, 1, 1]
    assert loaded.frame.dtype.kind == "i" and loaded.cls.dtype.kind == "i"


def test_session_json_has_only_known_fields(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(640, 360, 25.0)
    store.update(LiveStats(received=3))
    session = json.loads((tmp_path / "live" / "session.json").read_text("utf-8"))
    assert set(session) == {"session_version", "state", "detect_stride", "parts"}
    assert session["session_version"] == 1
    assert session["state"] == "recording"
    assert set(session["parts"][0]) == {
        "part",
        "width",
        "height",
        "fps",
        "received",
        "detected",
        "dropped",
    }


def test_empty_chunk_keeps_columns(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(640, 360, 25.0)
    store.append(pd.DataFrame(columns=DET_COLUMNS))
    loaded = LiveStore.open(tmp_path / "live").load_detections(1)
    assert len(loaded) == 0
    assert list(loaded.columns) == DET_COLUMNS
    assert loaded.frame.dtype.kind == "i"


def test_part_without_chunks_loads_empty_table(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(640, 360, 25.0)
    loaded = store.load_detections(1)
    assert len(loaded) == 0
    assert list(loaded.columns) == DET_COLUMNS


def test_leftover_temporary_files_are_ignored(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(640, 360, 25.0)
    store.append(detections([0, 1]))
    # What a crash in the middle of a write leaves behind.
    (store.part_dir(1) / "tmp1a2b3c4d.parquet").write_bytes(b"half a file")
    (tmp_path / "live" / "tmp9z8y7x6w.json").write_text("{", encoding="utf-8")

    again = LiveStore.open(tmp_path / "live")
    assert again.load_detections(1).frame.tolist() == [0, 1]
    again.append(detections([2]))
    assert again.load_detections(1).frame.tolist() == [0, 1, 2]


def test_reconnect_starts_a_new_part(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    assert store.start_part(1280, 720, 30.0) == 1
    store.append(detections([0, 1, 2]))
    store.update(LiveStats(received=3, detected=3))
    assert store.start_part(1920, 1080, 50.0) == 2
    store.append(detections([0, 1]))  # frames count from 0 again

    assert store.part_dir(1) != store.part_dir(2)
    assert store.load_detections(1).frame.tolist() == [0, 1, 2]
    assert store.load_detections(2).frame.tolist() == [0, 1]
    again = LiveStore.open(tmp_path / "live")
    assert [p["part"] for p in again.parts] == [1, 2]
    assert again.parts[0]["received"] == 3
    assert (again.parts[1]["width"], again.parts[1]["fps"]) == (1920, 50.0)


def test_update_changes_only_the_current_part(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(640, 360, 25.0)
    store.update(LiveStats(received=7, detected=7))
    store.start_part(640, 360, 25.0)
    store.update(LiveStats(received=2))
    assert [p["received"] for p in store.parts] == [7, 2]


def test_a_session_with_data_is_never_overwritten(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(640, 360, 25.0)
    assert LiveStore.has_parts(tmp_path / "live")
    with pytest.raises(FileExistsError):
        LiveStore.create(tmp_path / "live", detect_stride=1)


def test_a_session_without_parts_can_be_started_again(tmp_path):
    # The first connection never opened, so there is nothing to lose.
    LiveStore.create(tmp_path / "live", detect_stride=1).finish("failed")
    assert not LiveStore.has_parts(tmp_path / "live")
    again = LiveStore.create(tmp_path / "live", detect_stride=2)
    assert again.state == "recording" and again.detect_stride == 2
    assert again.next_part == 1
    again.start_part(640, 360, 25.0)
    assert again.next_part == 2


def test_open_without_session_fails(tmp_path):
    with pytest.raises(FileNotFoundError):
        LiveStore.open(tmp_path / "live")


def test_open_rejects_an_unknown_version(tmp_path):
    folder = tmp_path / "live"
    folder.mkdir()
    (folder / "session.json").write_text(
        json.dumps({"session_version": 2, "state": "complete"}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="session_version"):
        LiveStore.open(folder)


def test_rejects_bad_input(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    with pytest.raises(ValueError, match="start_part"):
        store.append(detections([0]))
    store.start_part(640, 360, 25.0)
    with pytest.raises(ValueError, match="columns"):
        store.append(detections([0]).drop(columns="cls"))
    with pytest.raises(ValueError, match="state"):
        store.finish("done")
    with pytest.raises(ValueError, match="part"):
        store.load_detections(5)
    with pytest.raises(ValueError, match="detect_stride"):
        LiveStore.create(tmp_path / "other", detect_stride=0)
