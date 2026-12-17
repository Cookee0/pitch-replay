"""Live stream input: an FFmpeg pipe with a drop-oldest buffer, and a live session.

OpenCV's bundled FFmpeg cannot open srt:// URLs, so frames come from the FFmpeg
executable that imageio-ffmpeg ships (the same one the exporter uses). While
decoding, FFmpeg also copies the undecoded stream to a file, so the finished
session can be run through the normal extraction pipeline.
"""

import re
import shutil
import subprocess
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

from .live_store import LiveStore


def safe_url(url: str) -> str:
    """The URL without credentials, query and path: those can hold a stream key."""
    if "://" not in url:
        return url
    parts = urlsplit(url)
    host = parts.netloc.rpartition("@")[2]
    return f"{parts.scheme}://{host}" + ("/..." if parts.path.strip("/") else "")


def redact(text: str, url: str) -> str:
    """Replace the stream URL, as typed or as FFmpeg prints it, with its safe form."""
    for secret in sorted({stream_url(url), url}, key=len, reverse=True):
        text = text.replace(secret, safe_url(url))
    return text


def stream_url(url: str) -> str:
    """OBS connects as an SRT caller, so we listen unless told otherwise."""
    if url.startswith("srt://") and "mode=" not in url:
        return url + ("&" if "?" in url else "?") + "mode=listener"
    return url


@dataclass
class LiveStats:
    received: int = 0  # frames decoded from the stream
    dropped: int = 0  # wanted frames discarded because detection fell behind
    detected: int = 0  # frames that went through the detector


class LiveSource:
    """Decode a stream on a background thread; consumers only ever see fresh frames.

    ``frames()`` yields ``(index, bgr)`` where index counts every decoded frame,
    including ones dropped for a slow consumer, so it matches the recording.
    Only frames with ``index % stride == 0`` are queued; the buffer keeps the
    newest ``buffer`` of them and drops the oldest.
    """

    def __init__(
        self,
        url: str,
        record_to: Path | None = None,
        stride: int = 1,
        buffer: int = 8,
        open_timeout_s: float = 60.0,
    ):
        import imageio_ffmpeg

        self.url, self.record_to = stream_url(url), record_to
        self.stride, self.stats = stride, LiveStats()
        self._queue: deque = deque(maxlen=buffer)
        self._cond = threading.Condition()
        self._ended = False
        self._error: str | None = None
        self._stop = threading.Event()
        self._secret_url = url
        self._stderr: list[str] = []
        self._header = threading.Event()
        self.width = self.height = 0
        self.fps = 0.0
        command = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-y"]
        if "://" in self.url:  # low-latency probing breaks local files
            command += ["-fflags", "nobuffer"]
        command += ["-i", self.url, "-map", "0:v:0", "-an", "-fps_mode", "passthrough"]
        command += ["-pix_fmt", "bgr24", "-f", "rawvideo", "pipe:1"]
        if record_to is not None:
            command += ["-map", "0:v:0", "-c", "copy", "-f", "mpegts", str(record_to)]
        self._process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,  # "q" lets FFmpeg finish the recording
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        threading.Thread(target=self._read_stderr, daemon=True).start()
        if not self._header.wait(open_timeout_s) or not self.width:
            self.close()
            raise ValueError(
                f"No video stream from {safe_url(url)} after {open_timeout_s:g}s"
                + (f": {self._stderr[-1]}" if self._stderr else "")
            )
        threading.Thread(target=self._read_frames, daemon=True).start()

    def _read_stderr(self):
        for raw in iter(self._process.stderr.readline, b""):
            line = redact(raw.decode(errors="replace").strip(), self._secret_url)
            self._stderr.append(line)
            if not self._header.is_set() and "Video:" in line and "Stream #0" in line:
                size = re.search(r"[, ](\d{2,5})x(\d{2,5})[, \[]", line)
                fps = re.search(r"([\d.]+) fps", line)
                if size:
                    self.width, self.height = int(size[1]), int(size[2])
                    self.fps = float(fps[1]) if fps else 30.0
            # Output #0 follows the input description, so the input is complete.
            if line.startswith("Output #0") and self.width:
                self._header.set()
        self._header.set()

    def _read_frames(self):
        size = self.width * self.height * 3
        try:
            while not self._stop.is_set():
                data = self._read_exact(size)
                if data is None:
                    break
                index = self.stats.received
                self.stats.received += 1
                if index % self.stride:
                    continue
                image = np.frombuffer(data, np.uint8).reshape(
                    self.height, self.width, 3
                )
                with self._cond:
                    if len(self._queue) == self._queue.maxlen:
                        self.stats.dropped += 1
                    self._queue.append((index, image))
                    self._cond.notify()
        finally:
            with self._cond:
                self._ended = True
                self._cond.notify_all()

    def _read_exact(self, size: int):
        buffer = bytearray(size)
        view, got = memoryview(buffer), 0
        while got < size:
            n = self._process.stdout.readinto(view[got:])
            if not n:
                return None
            got += n
        return bytes(buffer)

    def frames(
        self, timeout_s: float | None = None
    ) -> Iterator[tuple[int, np.ndarray]]:
        while True:
            with self._cond:
                while not self._queue and not self._ended:
                    if not self._cond.wait(timeout_s):
                        return
                if not self._queue:
                    return
                item = self._queue.popleft()
            yield item

    @property
    def ended(self) -> bool:
        return self._ended

    def stop(self, timeout_s: float = 10.0):
        """Ask FFmpeg to finish and keep counting frames until its output ends.

        Killing it instead would cut the recording at a different frame than the
        count, and the two numbers would differ for no real reason.
        """
        try:
            self._process.stdin.write(b"q")
            self._process.stdin.flush()
        except (OSError, ValueError):
            pass
        with self._cond:
            self._cond.wait_for(lambda: self._ended, timeout_s)

    def close(self):
        self._stop.set()
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(5)
            except subprocess.TimeoutExpired:
                self._process.kill()
        for stream in (self._process.stdin, self._process.stdout, self._process.stderr):
            if stream:
                stream.close()


def _remux(recording: Path, target: Path, ffmpeg: str):
    """Stream copy into an mp4 so frame counts and seeking are exact."""
    from .pipeline import _replacing

    with _replacing(target) as temporary:
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(recording),
                "-c",
                "copy",
                "-f",
                "mp4",
                str(temporary),
            ],
            check=True,
        )


def _video_frames(path: Path) -> int:
    from .video import VideoReader

    with VideoReader(path) as reader:
        return reader.info.n_frames


class _NoDetector:
    """Detections of a live session are already saved; running a detector is a bug."""

    def detect(self, frames):
        raise RuntimeError("live sessions are never detected a second time")


def ensure_video(store: LiveStore, part: int, status=None) -> Path:
    """The mp4 of a part, made from the recording if it is missing."""
    import imageio_ffmpeg

    video = store.part_dir(part) / "recording.mp4"
    if video.is_file():
        return video
    recording = store.recording(part)
    if not recording.is_file() or recording.stat().st_size == 0:
        raise FileNotFoundError(f"Part {part} has no recording: {recording}")
    if status:
        status(f"part {part}: making {video.name}")
    _remux(recording, video, imageio_ffmpeg.get_ffmpeg_exe())
    return video


def check_frame_count(
    part: dict, video_frames: int, state: str, last_detected: int | None
):
    """Stop if the video and the stream disagree: boxes would sit on wrong frames.

    A finished part must match the number of frames the stream delivered, give or
    take one. A killed process never wrote the final number, so the video must at
    least reach the last detected frame.
    """
    name = f"part {part['part']}"
    if state == "recording":
        needed = (last_detected + 1) if last_detected is not None else 0
        needed = max(needed, part["received"])
        if video_frames < needed - 1:
            raise ValueError(
                f"{name}: the video has {video_frames} frames, but detections or "
                f"counts reach {needed}; the boxes would be drawn on wrong frames"
            )
    elif abs(video_frames - part["received"]) > 1:
        raise ValueError(
            f"{name}: the video has {video_frames} frames, but the stream delivered "
            f"{part['received']}; the boxes would be drawn on wrong frames"
        )


def finish_live(out_dir: Path, config, status: Callable[[str], None] | None = None):
    """Analyse every part of a saved session into ``part-NNN/clip``.

    Works on a session in any state, also one whose process was killed. The saved
    detections are used as they are; nothing is detected again. Parts never join:
    they can differ in size and frame rate.
    """
    from copy import copy

    from .pipeline import run_extract

    store = LiveStore.open(Path(out_dir) / "live")
    clips, failures = [], []
    for info in store.parts:
        part = info["part"]
        try:
            detections = store.load_detections(part)
            if not info["received"] and not len(detections):
                if status:
                    status(f"part {part}: no frames, skipped")
                continue
            video = ensure_video(store, part, status)
            check_frame_count(
                info,
                _video_frames(video),
                store.state,
                int(detections.frame.max()) if len(detections) else None,
            )
            part_config = copy(config)
            part_config.detections = detections
            part_config.detector = _NoDetector()
            part_config.detect_stride = store.detect_stride
            if status:
                status(f"part {part}: extracting")
            clips.append(run_extract(video, store.part_dir(part) / "clip", part_config))
        except Exception as exc:  # one broken part must not hide the others
            failures.append(f"part {part}: {' '.join(str(exc).split())}")
            if status:
                status(failures[-1])
    if failures:
        raise RuntimeError("; ".join(failures))
    return clips


def _record_part(
    source,
    store: LiveStore,
    detector,
    batch: int,
    stride: int,
    deadline: float | None,
    chunk_seconds: float,
    stall_timeout_s: float,
    status,
) -> str:
    """Detect one connection and save its chunks. Returns why it ended.

    ``"limit"``: the time limit passed. ``"ended"``: the sender closed the stream.
    ``"stalled"``: no frames for ``stall_timeout_s`` seconds.
    """
    number = store.start_part(source.width, source.height, source.fps)
    rows, pending = [], []
    reason = "ended"

    def detect_pending():
        rows.append(detector.detect(pending))
        source.stats.detected += len(pending)
        pending.clear()

    def save_chunk():
        if rows:
            store.append(pd.concat(rows, ignore_index=True))
            rows.clear()
        store.update(source.stats)

    started = last = last_chunk = time.perf_counter()
    if status:
        status(
            f"part {number}: receiving {source.width}x{source.height} @ "
            f"{source.fps:g} fps; detecting every {stride} frame(s); Ctrl+C to finish"
        )
    try:
        for item in source.frames(timeout_s=stall_timeout_s):
            pending.append(item)
            if len(pending) >= batch:
                detect_pending()
            now = time.perf_counter()
            if now - last_chunk >= chunk_seconds:
                save_chunk()
                last_chunk = now
            if status and now - last >= 5:
                s = source.stats
                status(
                    f"{s.received} frames in, {s.detected} detected, "
                    f"{s.dropped} dropped, {now - started:.0f}s"
                )
                last = now
            if deadline is not None and now >= deadline:
                reason = "limit"
                break
        else:
            reason = "ended" if source.ended else "stalled"
        if pending:
            detect_pending()
    finally:
        try:
            source.stop()
        finally:
            source.close()
        save_chunk()
        if status:
            s = source.stats
            status(
                f"part {number} finished: {s.received} frames, {s.detected} detected, "
                f"{s.dropped} dropped"
            )
    return reason


_RETRY_SLEEP_S = 2.0


def _wait_for_connection(open_source, store, reconnect_timeout_s, deadline):
    """Try to open the stream again until ``reconnect_timeout_s`` or the time limit."""
    give_up = time.perf_counter() + reconnect_timeout_s
    if deadline is not None:
        give_up = min(give_up, deadline)
    while True:
        remaining = give_up - time.perf_counter()
        if remaining <= 0:
            return None
        store.part_dir(store.next_part).mkdir(parents=True, exist_ok=True)
        try:
            return open_source(min(60.0, remaining))
        except ValueError:
            time.sleep(min(_RETRY_SLEEP_S, max(0.0, give_up - time.perf_counter())))


def _check_disk(path: Path, status):
    free = shutil.disk_usage(path).free
    if status:
        status(f"{free / 1e9:.0f} GB free on the disk of {path}")
        if free < 20 * 10**9:
            status(
                "warning: less than 20 GB free. 90 minutes at 6 Mbit/s need about 4 GB "
                "for the recording and as much again for the MP4 copy"
            )


def run_live(
    url: str,
    out_dir: Path,
    config,
    max_seconds: float | None = None,
    status: Callable[[str], None] | None = None,
    chunk_seconds: float = 30.0,
    stall_timeout_s: float = 30.0,
    reconnect_timeout_s: float = 900.0,
):
    """Detect a live stream as it arrives and save the detections as it goes.

    Detection (the slow stage) keeps pace with the stream by running on every
    ``config.detect_stride``-th frame and dropping the oldest backlog when it
    still falls behind. Every ``chunk_seconds`` the detections are written to
    the session folder ``out_dir/live``, so a crash loses at most one chunk.

    A stall (no frames for ``stall_timeout_s``) or a lost connection ends the
    part; then a new connection is awaited for ``reconnect_timeout_s`` and
    starts the next part. Ctrl+C, ``max_seconds`` or giving up ends the session.
    Afterwards each part is analysed on its recorded copy, if ``config.mapper``
    is set; otherwise the session is only saved.
    """
    from .detect import RFDetrDetector

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    session = out_dir / "live"
    if LiveStore.has_parts(session):
        raise FileExistsError(f"{session} already holds a live session")
    _check_disk(out_dir, status)
    detector = config.detector or RFDetrDetector(device=config.device)
    stride = config.detect_stride
    batch = max(1, getattr(detector, "batch", 4))
    if status:
        status("loading detector")
    # Load weights and warm the GPU before the stream opens, or the first
    # batch stalls long enough to overflow the buffer.
    blank = np.zeros((720, 1280, 3), np.uint8)
    detector.detect([(i, blank) for i in range(batch)])
    store = LiveStore.create(session, stride)
    deadline = None if max_seconds is None else time.perf_counter() + max_seconds

    def open_source(open_timeout_s):
        return LiveSource(
            url,
            store.recording(store.next_part),
            stride,
            buffer=2 * batch,
            open_timeout_s=open_timeout_s,
        )

    state = "failed"
    try:
        store.part_dir(store.next_part).mkdir(parents=True, exist_ok=True)
        if status:
            status(f"waiting for the stream at {safe_url(url)}")
        source = open_source(60.0)
        while source is not None:
            reason = _record_part(
                source,
                store,
                detector,
                batch,
                stride,
                deadline,
                chunk_seconds,
                stall_timeout_s,
                status,
            )
            if reason == "limit":
                break
            if status:
                status(
                    f"no frames for {stall_timeout_s:g} s (stalled)"
                    if reason == "stalled"
                    else "the stream ended"
                    if reconnect_timeout_s <= 0
                    else "connection lost"
                )
                if reconnect_timeout_s > 0:
                    status(
                        f"waiting up to {reconnect_timeout_s:g} s for a new "
                        "connection; Ctrl+C to finish"
                    )
            source = _wait_for_connection(
                open_source, store, reconnect_timeout_s, deadline
            )
            if source is None and status and reconnect_timeout_s > 0:
                status("no new connection: gave up, finishing the session")
        state = "complete"
    except KeyboardInterrupt:
        if status:
            status("stopping")
        state = "complete"
    finally:
        store.finish(state)
    received = sum(p["received"] for p in store.parts)
    if not received:
        raise ValueError("The stream delivered no frames")
    if status:
        status(f"session finished: {len(store.parts)} part(s), {received} frames")
    if config.mapper is None:
        for info in store.parts:
            if info["received"]:
                ensure_video(store, info["part"], status)
        if status:
            status(
                f"saved in {session}. Analyse it with: pitch-replay live-finish "
                f'"{out_dir}" --calibration FILE   (or --pitch-weights FILE)'
            )
        return None
    return finish_live(out_dir, config, status)
