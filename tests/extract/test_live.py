import json
import subprocess
from types import SimpleNamespace

import imageio_ffmpeg
import numpy as np
import pandas as pd
import pytest
from synthetic_broadcast import make_broadcast
from test_calibration import calibration

from pitch_replay.extract import live
from pitch_replay.extract.calibration import KeyframeFlowMapper
from pitch_replay.extract.detect import DET_COLUMNS
from pitch_replay.extract.live import (
    LiveSource,
    LiveStats,
    check_frame_count,
    ensure_video,
    finish_live,
    run_live,
    safe_url,
)
from pitch_replay.extract.live_store import LiveStore
from pitch_replay.extract.pipeline import ExtractConfig
from pitch_replay.synthetic import synthetic_clip
from pitch_replay.tracking import load_clip

SECRET_URL = "srt://127.0.0.1:9000?passphrase=TOPSECRET123&streamid=KEY456"


class FakeSource:
    """Stands in for LiveSource: yields numbered blank frames, no FFmpeg."""

    def __init__(self, n_frames=8, width=64, height=48, fps=25.0, stalls=False):
        self.n_frames = n_frames
        self.ended = not stalls  # a stalled source ends its frames without ending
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
        rows = [(f, 1.0, 2.0, 3.0, 4.0, 0.9, "person") for f, _ in frames]
        return pd.DataFrame(rows, columns=DET_COLUMNS)


def use_source(monkeypatch, source):
    created = []

    def factory(url, record_to=None, stride=1, buffer=8, open_timeout_s=60.0):
        created.append((url, record_to, stride))
        if record_to is not None:
            record_to.write_bytes(b"ts")  # what FFmpeg would write
        return source

    monkeypatch.setattr(live, "LiveSource", factory)
    return created


def use_sources(monkeypatch, *sources):
    """One source per connection. An exception in the list is raised instead."""
    queue = list(sources)
    monkeypatch.setattr(live, "_RETRY_SLEEP_S", 0.0)

    def factory(url, record_to=None, stride=1, buffer=8, open_timeout_s=60.0):
        if not queue:
            raise ValueError("No video stream")
        item = queue.pop(0)
        if isinstance(item, BaseException):
            raise item
        if record_to is not None:
            record_to.write_bytes(b"ts")
        return item

    monkeypatch.setattr(live, "LiveSource", factory)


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


def fake_video(monkeypatch, frames):
    """Replace FFmpeg: the 'remuxed' video is an empty file with a known frame count."""

    def remux(recording, target, ffmpeg):
        target.write_bytes(b"x")

    monkeypatch.setattr(live, "_remux", remux)
    monkeypatch.setattr(live, "_video_frames", lambda path: frames)


def test_without_a_mapper_the_session_is_saved_and_the_next_command_printed(
    tmp_path, monkeypatch
):
    use_source(monkeypatch, FakeSource(n_frames=6))
    fake_video(monkeypatch, 6)
    messages = []
    result = run_live(
        SECRET_URL,
        tmp_path,
        config_for(FakeDetector()),
        status=messages.append,
        reconnect_timeout_s=0,
    )
    assert result is None
    assert (tmp_path / "live" / "part-001" / "recording.mp4").is_file()
    assert LiveStore.open(tmp_path / "live").state == "complete"
    text = "\n".join(messages)
    assert "live-finish" in text and str(tmp_path) in text
    assert "TOPSECRET123" not in text


class Boom:
    """A detector that must never run."""

    calls = 0

    def detect(self, frames):
        Boom.calls += 1
        raise AssertionError("live-finish must not detect again")


def test_live_finish_on_an_unfinished_session_never_detects(tmp_path):
    truth = synthetic_clip(6.1, 10)
    video = tmp_path / "source.mp4"
    homographies, boxes = make_broadcast(truth, video)
    detections = pd.concat(
        [
            FakeDetector_boxes(boxes, f)
            for f in range(truth.meta.n_frames)  # one chunk per frame
        ]
    )
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    part = store.start_part(960, 540, 10.0)
    store.append(detections)  # state stays "recording": the process was killed
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-loglevel", "error", "-y", "-i", str(video),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-f", "mpegts",
            str(store.recording(part)),
        ],
        check=True,
    )  # fmt: skip
    config = ExtractConfig(
        detector=Boom(),
        mapper=KeyframeFlowMapper(calibration(homographies, 10, [0, 30, 60])),
    )

    clips = finish_live(tmp_path, config)

    assert Boom.calls == 0
    assert len(clips) == 1
    clip = load_clip(store.part_dir(part) / "clip")
    assert sum(clip.usable(i) for i in range(61)) >= 0.9 * 61
    assert LiveStore.open(tmp_path / "live").state == "recording"


def FakeDetector_boxes(boxes, frame):
    from pitch_replay.extract.detect import FakeDetector

    return FakeDetector(boxes).detect([(frame, None)])


PART = {"part": 2, "received": 100}


def test_frame_count_may_differ_by_one():
    check_frame_count(PART, 100, "complete", 98)
    check_frame_count(PART, 101, "complete", 98)
    check_frame_count(PART, 99, "failed", 98)


@pytest.mark.parametrize("state", ["complete", "failed"])
@pytest.mark.parametrize("video_frames", [98, 102])
def test_a_finished_part_must_match_the_stream_count(state, video_frames):
    with pytest.raises(ValueError) as error:
        check_frame_count(PART, video_frames, state, 98)
    assert str(video_frames) in str(error.value) and "100" in str(error.value)
    assert "part 2" in str(error.value)


def test_a_killed_part_is_checked_against_the_last_detected_frame():
    stale = {"part": 1, "received": 0}  # the last update came before the kill
    check_frame_count(stale, 100, "recording", 99)
    check_frame_count(stale, 5000, "recording", 99)  # more frames arrived since
    with pytest.raises(ValueError, match="90"):
        check_frame_count(stale, 90, "recording", 99)
    check_frame_count(stale, 10, "recording", None)  # nothing detected yet


def test_live_finish_skips_a_part_that_never_received_a_frame(tmp_path):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(64, 48, 25.0)
    store.finish("complete")
    messages = []
    assert finish_live(tmp_path, SimpleNamespace(), messages.append) == []
    assert "no frames" in " ".join(messages)


def test_live_finish_refuses_a_video_that_does_not_fit_the_detections(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(live, "_video_frames", lambda path: 300)
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.start_part(64, 48, 25.0)
    store.update(LiveStats(received=500, detected=500))
    store.finish("complete")
    store.recording(1).write_bytes(b"ts")
    (store.part_dir(1) / "recording.mp4").write_bytes(b"x")  # exists already
    with pytest.raises(RuntimeError, match="500"):
        finish_live(tmp_path, SimpleNamespace(), None)


@pytest.fixture
def test_stream(tmp_path):
    path = tmp_path / "stream.mp4"
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25", "-t", "4",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )  # fmt: skip
    return path


def test_the_recording_has_as_many_frames_as_were_counted(tmp_path, test_stream):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.part_dir(1).mkdir(parents=True)
    source = LiveSource(str(test_stream), store.recording(1), stride=1)
    for _ in source.frames(timeout_s=10):
        pass
    source.stop()
    source.close()
    store.start_part(source.width, source.height, source.fps)
    video = ensure_video(store, 1)
    assert source.stats.received == 100
    assert live._video_frames(video) == 100


def test_stopping_early_keeps_the_count_and_the_recording_in_step(
    tmp_path, test_stream
):
    store = LiveStore.create(tmp_path / "live", detect_stride=1)
    store.part_dir(1).mkdir(parents=True)
    source = LiveSource(str(test_stream), store.recording(1), stride=1)
    next(iter(source.frames(timeout_s=10)))  # take one frame, then stop
    source.stop()
    source.close()
    store.start_part(source.width, source.height, source.fps)
    video = ensure_video(store, 1)
    received = source.stats.received
    assert received >= 1
    assert abs(live._video_frames(video) - received) <= 1


def run_quietly(tmp_path, monkeypatch, *sources, **options):
    use_sources(monkeypatch, *sources)
    fake_video(monkeypatch, options.pop("video_frames", 4))
    messages = []
    options.setdefault("reconnect_timeout_s", 0.05)
    run_live(
        "srt://127.0.0.1:9000",
        tmp_path,
        config_for(FakeDetector()),
        status=messages.append,
        **options,
    )
    return LiveStore.open(tmp_path / "live"), "\n".join(messages)


def test_a_stall_ends_the_part_and_a_new_connection_starts_the_next(
    tmp_path, monkeypatch
):
    store, text = run_quietly(
        tmp_path,
        monkeypatch,
        FakeSource(n_frames=4, stalls=True),
        FakeSource(n_frames=4, width=96, height=54, fps=50.0),
    )
    assert store.state == "complete"
    assert [(p["part"], p["width"], p["received"]) for p in store.parts] == [
        (1, 64, 4),
        (2, 96, 4),
    ]
    assert store.load_detections(1).frame.tolist() == [0, 1, 2, 3]
    assert store.load_detections(2).frame.tolist() == [0, 1, 2, 3]  # counted from 0
    assert "no frames" in text and "waiting" in text and "part 2" in text


def test_reconnecting_gives_up_after_the_timeout(tmp_path, monkeypatch):
    store, text = run_quietly(tmp_path, monkeypatch, FakeSource(n_frames=4))
    assert len(store.parts) == 1 and store.state == "complete"
    assert "gave up" in text


def test_ctrl_c_while_waiting_ends_the_session_cleanly(tmp_path, monkeypatch):
    store, text = run_quietly(
        tmp_path,
        monkeypatch,
        FakeSource(n_frames=4),
        KeyboardInterrupt(),
        reconnect_timeout_s=900,
    )
    assert store.state == "complete" and len(store.parts) == 1
    assert store.load_detections(1).frame.tolist() == [0, 1, 2, 3]
    assert "stopping" in text


def test_max_seconds_does_not_wait_for_a_new_connection(tmp_path, monkeypatch):
    store, text = run_quietly(
        tmp_path,
        monkeypatch,
        FakeSource(n_frames=40),
        FakeSource(n_frames=4),
        max_seconds=0,
        reconnect_timeout_s=900,
        video_frames=1,
    )
    assert len(store.parts) == 1
    assert "new connection" not in text


def test_the_time_limit_also_ends_the_wait_for_a_new_connection():
    def never(open_timeout_s):
        raise AssertionError("the limit has passed; no new attempt")

    past = live.time.perf_counter() - 1
    assert live._wait_for_connection(never, None, 900.0, past) is None


def test_free_disk_space_is_printed_and_low_space_warned(tmp_path, monkeypatch):
    from collections import namedtuple

    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(live.shutil, "disk_usage", lambda path: usage(1, 1, 8 * 10**9))
    _, text = run_quietly(tmp_path, monkeypatch, FakeSource(n_frames=4))
    assert "8 GB free" in text and "warning" in text.lower()

    monkeypatch.setattr(live.shutil, "disk_usage", lambda path: usage(1, 1, 90 * 10**9))
    _, text = run_quietly(tmp_path / "again", monkeypatch, FakeSource(n_frames=4))
    assert "90 GB free" in text and "warning" not in text.lower()
