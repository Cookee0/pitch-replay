import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from pitch_replay.extract import live
from pitch_replay.extract.detect import DET_COLUMNS
from pitch_replay.extract.live import LiveStats, run_live, safe_url
from pitch_replay.extract.live_store import LiveStore

SECRET_URL = "srt://127.0.0.1:9000?passphrase=TOPSECRET123&streamid=KEY456"


class FakeSource:
    """Stands in for LiveSource: yields numbered blank frames, no FFmpeg."""

    def __init__(self, n_frames=8, width=64, height=48, fps=25.0):
        self.n_frames = n_frames
        self.width, self.height, self.fps = width, height, fps
        self.stats = LiveStats()
        self.closed = False

    def frames(self, timeout_s=None):
        image = np.zeros((self.height, self.width, 3), np.uint8)
        for index in range(self.n_frames):
            self.stats.received += 1
            yield index, image

    def stop(self, timeout_s=10.0):
        pass

    def close(self):
        self.closed = True


class FakeDetector:
    """One box per frame. Raises on call number ``fail_on`` (the warm-up is call 0)."""

    def __init__(self, batch=2, fail_on=None):
        self.batch, self.fail_on, self.calls = batch, fail_on, 0

    def detect(self, frames):
        call, self.calls = self.calls, self.calls + 1
        if call == self.fail_on:
            raise RuntimeError("detector crashed")
        rows = [(f, 1.0, 2.0, 3.0, 4.0, 0.9, 0) for f, _ in frames]
        return pd.DataFrame(rows, columns=DET_COLUMNS)


def use_source(monkeypatch, source):
    created = []

    def factory(url, record_to=None, stride=1, buffer=8, open_timeout_s=60.0):
        created.append((url, record_to, stride))
        return source

    monkeypatch.setattr(live, "LiveSource", factory)
    return created


def config_for(detector, stride=1):
    return SimpleNamespace(detector=detector, detect_stride=stride, mapper=None)


@pytest.mark.parametrize("chunk_seconds", [0.0, 1e9])
def test_detections_survive_a_detector_crash(tmp_path, monkeypatch, chunk_seconds):
    use_source(monkeypatch, FakeSource(n_frames=8))
    detector = FakeDetector(
        batch=2, fail_on=4
    )  # warm-up, then batches 0-1, 2-3, 4-5 pass
    with pytest.raises(RuntimeError, match="detector crashed"):
        run_live(
            "clip.mp4",
            tmp_path,
            config_for(detector),
            chunk_seconds=chunk_seconds,
        )
    store = LiveStore.open(tmp_path / "live")
    assert store.state == "failed"
    assert store.load_detections(1).frame.tolist() == [0, 1, 2, 3, 4, 5]
    assert store.parts[0]["received"] >= 6


def test_chunks_are_written_while_the_stream_runs(tmp_path, monkeypatch):
    seen = []

    class Watching(FakeDetector):
        def detect(self, frames):
            folder = tmp_path / "live" / "part-001"
            seen.append(len(list(folder.glob("detections-*.parquet"))))
            return super().detect(frames)

    use_source(monkeypatch, FakeSource(n_frames=10))
    with pytest.raises(RuntimeError):
        run_live(
            "clip.mp4",
            tmp_path,
            config_for(Watching(batch=2, fail_on=5)),
            chunk_seconds=0.0,
        )
    # Calls: warm-up, then batches 1 to 5. Before batch k, k - 1 chunks are already on disk.
    assert seen == [0, 0, 1, 2, 3, 4]


def test_the_session_never_records_the_stream_key(tmp_path, monkeypatch):
    use_source(monkeypatch, FakeSource(n_frames=4))
    messages = []
    with pytest.raises(RuntimeError):
        run_live(
            SECRET_URL,
            tmp_path,
            config_for(FakeDetector(batch=2, fail_on=2)),
            status=messages.append,
        )
    text = (tmp_path / "live" / "session.json").read_text(encoding="utf-8")
    assert "TOPSECRET123" not in text and "KEY456" not in text
    assert "TOPSECRET123" not in " ".join(messages)


def test_safe_url_drops_keys_and_credentials():
    assert safe_url(SECRET_URL) == "srt://127.0.0.1:9000"
    assert safe_url("rtmp://user:pw@host:1935/live/streamkey") == "rtmp://host:1935/..."
    assert safe_url("D:/video/match.mp4") == "D:/video/match.mp4"


def test_error_messages_do_not_contain_the_stream_key():
    text = live.redact(f"Input #0 from '{SECRET_URL}': failed", SECRET_URL)
    assert "TOPSECRET123" not in text and "KEY456" not in text
    assert "srt://127.0.0.1:9000" in text


def test_an_existing_session_is_not_overwritten(tmp_path, monkeypatch):
    use_source(monkeypatch, FakeSource(n_frames=2))
    LiveStore.create(tmp_path / "live", detect_stride=1).start_part(64, 48, 25.0)
    detector = FakeDetector()
    with pytest.raises(FileExistsError):
        run_live("clip.mp4", tmp_path, config_for(detector))
    assert detector.calls == 0  # it failed before loading anything
    session = json.loads((tmp_path / "live" / "session.json").read_text("utf-8"))
    assert len(session["parts"]) == 1


def test_a_stream_that_never_opens_leaves_a_failed_empty_session(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise ValueError("No video stream")

    monkeypatch.setattr(live, "LiveSource", refuse)
    with pytest.raises(ValueError, match="No video stream"):
        run_live("clip.mp4", tmp_path, config_for(FakeDetector()))
    store = LiveStore.open(tmp_path / "live")
    assert store.state == "failed" and store.parts == []
    # ...and trying again is allowed.
    use_source(monkeypatch, FakeSource(n_frames=2))
    with pytest.raises(RuntimeError):
        run_live("clip.mp4", tmp_path, config_for(FakeDetector(fail_on=1)))
