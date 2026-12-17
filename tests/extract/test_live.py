import subprocess

import imageio_ffmpeg
import numpy as np

from pitch_replay.extract.live import LiveSource, stream_url


def test_srt_url_listens_unless_a_mode_is_given():
    assert stream_url("srt://127.0.0.1:9000") == "srt://127.0.0.1:9000?mode=listener"
    assert stream_url("srt://h:1?latency=50") == "srt://h:1?latency=50&mode=listener"
    assert stream_url("srt://h:1?mode=caller") == "srt://h:1?mode=caller"
    assert stream_url("rtmp://h/live") == "rtmp://h/live"


def _clip(path, n=20):
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=size=320x240:rate=10:duration={n / 10}",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
    )


def test_live_source_reads_frames_with_stream_indices(tmp_path):
    _clip(tmp_path / "in.mp4")
    source = LiveSource(str(tmp_path / "in.mp4"), tmp_path / "rec.ts", stride=2)
    try:
        got = list(source.frames(timeout_s=10))
    finally:
        source.close()
    assert (source.width, source.height) == (320, 240)
    assert source.stats.received == 20
    assert len(got) + source.stats.dropped == 10
    assert all(i % 2 == 0 for i, _ in got)
    assert got[0][1].shape == (240, 320, 3) and got[0][1].dtype == np.uint8
    assert (tmp_path / "rec.ts").stat().st_size > 0


def test_slow_consumer_drops_oldest_frames(tmp_path):
    _clip(tmp_path / "in.mp4", 60)
    source = LiveSource(str(tmp_path / "in.mp4"), buffer=2)
    try:
        import time

        time.sleep(2)  # consumer is absent while the whole file decodes
        got = [i for i, _ in source.frames(timeout_s=5)]
    finally:
        source.close()
    assert source.stats.dropped > 0 and len(got) == 2
    assert got[-1] >= 55  # the newest frames survive
