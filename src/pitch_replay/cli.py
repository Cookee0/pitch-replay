"""Command-line entry point for the viewer half of pitch-replay."""

import argparse
import json
import re
import sys
from pathlib import Path

from kloppy.exceptions import KloppyError

from .export import render_video
from .importers import import_open_data
from .renderer import RenderOptions
from .stats import summary
from .synthetic import synthetic_clip
from .tracking import load_clip, save_clip
from .viewer import run_viewer


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _size(value):
    if not re.fullmatch(r"[1-9]\d*x[1-9]\d*", value):
        raise ValueError("size must be WIDTHxHEIGHT with positive even dimensions")
    width, height = map(int, value.split("x"))
    if width % 2 or height % 2:
        raise ValueError("size must have even dimensions")
    return width, height


def _parser():
    parser = _Parser(prog="pitch-replay", description="Replay football tracking data")
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="download open data, or use the offline demo")
    demo.add_argument("--offline", action="store_true")
    demo.add_argument("--no-view", action="store_true")
    demo.add_argument("-o", type=Path, default=Path("build/demo"))
    importer = sub.add_parser("import", help="import open tracking data")
    importer.add_argument("provider", choices=("metrica", "skillcorner"))
    importer.add_argument("--match-id", required=True)
    importer.add_argument("--start", type=float, default=0.0)
    importer.add_argument("--end", type=float, default=60.0)
    importer.add_argument("-o", type=Path, required=True)
    for command in ("view", "stats", "render"):
        p = sub.add_parser(command)
        p.add_argument("folder", type=Path)
        if command in ("view", "render"):
            p.add_argument("--control", action="store_true")
            p.add_argument("--lines", action="store_true")
            p.add_argument("--labels", choices=("id", "speed", "off"), default="id")
            p.add_argument(
                "--no-labels", dest="labels", action="store_const", const="off"
            )
        if command == "render":
            p.add_argument("-o", type=Path, required=True)
            p.add_argument("--size")
            p.add_argument("--side-by-side", action="store_true")
            p.add_argument("--video", type=Path)
            p.add_argument("--start", type=float, default=0.0)
            p.add_argument("--end", type=float)
            p.add_argument("--trails", action="store_true")
            p.add_argument("--shape", action="store_true")
            p.add_argument("--heatmap", choices=("home", "away"))
            p.add_argument("--no-hud", action="store_true")

    for command in ("calibrate", "extract"):
        p = sub.add_parser(command)
        p.add_argument("video", type=Path)
        p.add_argument("-o", type=Path, required=True)
        p.add_argument("--start", type=float, default=0.0)
        p.add_argument("--end", type=float)
        if command == "calibrate":
            p.add_argument("--every", type=float, default=4.0)
        else:
            group = p.add_mutually_exclusive_group(required=True)
            group.add_argument("--calibration", type=Path)
            group.add_argument("--pitch-weights", type=Path)
            p.add_argument(
                "--detector", choices=["rfdetr", "ultralytics"], default="rfdetr"
            )
            p.add_argument("--detector-weights", type=Path)
            p.add_argument("--model-size", default="nano")
            p.add_argument("--resolution", type=int, default=768)
            p.add_argument(
                "--device", choices=["auto", "mps", "cuda", "cpu"], default="auto"
            )
            p.add_argument("--no-cache", action="store_true")
            p.add_argument("--home-attacks", choices=["left", "right"])
            p.add_argument(
                "--detect-stride",
                type=int,
                default=1,
                help="detect every Nth frame and interpolate tracks between",
            )

    live = sub.add_parser(
        "live",
        help="detect a live stream (e.g. OBS over SRT) as it arrives, then extract",
    )
    live.add_argument(
        "url", help="srt://127.0.0.1:9000 (OBS connects), rtmp://, rtsp://, http://"
    )
    live.add_argument("-o", type=Path, required=True)
    live.add_argument(
        "--pitch-weights",
        type=Path,
        help="analyse after the stream; without it only the session is saved "
        "(then run live-finish)",
    )
    live.add_argument("--detect-stride", type=int, default=2)
    live.add_argument("--max-seconds", type=float)
    live.add_argument(
        "--stall-timeout",
        type=float,
        default=30.0,
        help="seconds without frames before the connection counts as lost",
    )
    live.add_argument(
        "--reconnect-timeout",
        type=float,
        default=900.0,
        help="seconds to wait for a new connection before the session ends",
    )
    live.add_argument("--model-size", default="nano")
    live.add_argument("--resolution", type=int, default=768)
    live.add_argument(
        "--device", choices=["auto", "mps", "cuda", "cpu"], default="auto"
    )
    live.add_argument("--home-attacks", choices=["left", "right"])

    finish = sub.add_parser(
        "live-finish",
        help="analyse a saved live session without detecting again",
    )
    finish.add_argument("folder", type=Path, help="the -o folder of the live command")
    group = finish.add_mutually_exclusive_group(required=True)
    group.add_argument("--calibration", type=Path)
    group.add_argument("--pitch-weights", type=Path)
    finish.add_argument(
        "--device", choices=["auto", "mps", "cuda", "cpu"], default="auto"
    )
    finish.add_argument("--home-attacks", choices=["left", "right"])
    return parser


def _live_command(args):
    from .extract import require_extract

    require_extract()
    from .extract.auto_pitch import KeypointModelMapper
    from .extract.detect import RFDetrDetector
    from .extract.live import run_live
    from .extract.pipeline import ExtractConfig

    if args.detect_stride < 1:
        raise ValueError("--detect-stride must be positive")
    cfg = ExtractConfig(
        device=args.device,
        detector=RFDetrDetector(args.model_size, args.resolution, args.device),
        mapper=(
            KeypointModelMapper(args.pitch_weights, args.device)
            if args.pitch_weights
            else None
        ),
        home_attacks=args.home_attacks,
        detect_stride=args.detect_stride,
    )
    run_live(
        args.url,
        args.o,
        cfg,
        args.max_seconds,
        status=lambda m: print(m, flush=True),
        stall_timeout_s=args.stall_timeout,
        reconnect_timeout_s=args.reconnect_timeout,
    )


def _live_finish_command(args):
    from .extract import require_extract

    require_extract()
    from .extract.auto_pitch import KeypointModelMapper
    from .extract.calibration import KeyframeFlowMapper, load_calibration
    from .extract.live import finish_live
    from .extract.pipeline import ExtractConfig

    mapper = (
        KeyframeFlowMapper(load_calibration(args.calibration))
        if args.calibration
        else KeypointModelMapper(args.pitch_weights, args.device)
    )
    cfg = ExtractConfig(
        device=args.device, mapper=mapper, home_attacks=args.home_attacks
    )
    finish_live(args.folder, cfg, status=lambda m: print(m, flush=True))


def _extract_command(args):
    if not args.video.is_file():
        raise ValueError(f"Unreadable video: {args.video}")
    from .extract import require_extract

    require_extract()
    from .extract.video import VideoReader

    # Read the video first so an invalid source has one clear diagnostic.
    with VideoReader(args.video, args.start, args.end) as reader:
        if args.command == "calibrate":
            from .extract.calibrate_ui import _run_calibrate

            _run_calibrate(reader, args.o, args.every)
            return
    fps = reader.info.fps
    from .extract.auto_pitch import KeypointModelMapper
    from .extract.calibration import KeyframeFlowMapper, load_calibration
    from .extract.detect import RFDetrDetector, UltralyticsDetector
    from .extract.pipeline import ExtractConfig, run_extract

    mapper = (
        KeyframeFlowMapper(load_calibration(args.calibration))
        if args.calibration
        else KeypointModelMapper(args.pitch_weights, args.device)
    )
    if isinstance(mapper, KeyframeFlowMapper) and not __import__("math").isclose(
        mapper.calibration.fps, fps, rel_tol=0.001
    ):
        raise ValueError(
            f"calibration fps {mapper.calibration.fps:g} does not match video fps {fps:g}"
        )
    if args.detector == "ultralytics":
        if args.detector_weights is None:
            raise ValueError("--detector-weights required for ultralytics")
        detector = UltralyticsDetector(args.detector_weights, args.device)
    else:
        detector = RFDetrDetector(
            args.model_size, args.resolution, args.device, weights=args.detector_weights
        )
    cfg = ExtractConfig(
        args.start,
        args.end,
        args.device,
        detector,
        mapper,
        home_attacks=args.home_attacks,
        detect_stride=args.detect_stride,
    )

    def progress(stage, i, n):
        print(f"{stage}: {i}/{n}", flush=True)

    if args.no_cache:
        import tempfile

        with tempfile.TemporaryDirectory(prefix="pitch-replay-") as temp:
            cfg.cache_dir = Path(temp)
            run_extract(args.video, args.o, cfg, progress)
    else:
        run_extract(args.video, args.o, cfg, progress)


def main(argv: list[str] | None = None) -> int:
    try:
        args = _parser().parse_args(argv)
        if args.command == "demo":
            if args.offline:
                clip = synthetic_clip()
            else:
                try:
                    clip = import_open_data("metrica", 1, end_s=10.0)
                except Exception as exc:
                    print(
                        f"Open data unavailable ({' '.join(str(exc).split())}); using synthetic demo",
                        file=sys.stderr,
                    )
                    clip = synthetic_clip()
            save_clip(clip, args.o)
            if not args.no_view:
                run_viewer(clip)
        elif args.command == "import":
            save_clip(
                import_open_data(args.provider, args.match_id, args.start, args.end),
                args.o,
            )
        elif args.command in ("calibrate", "extract"):
            _extract_command(args)
        elif args.command == "live":
            _live_command(args)
        elif args.command == "live-finish":
            _live_finish_command(args)
        else:
            dimensions = (
                _size(args.size or ("3840x1080" if args.side_by_side else "1920x1080"))
                if args.command == "render"
                else None
            )
            clip = load_clip(args.folder)
            if args.command == "view":
                run_viewer(
                    clip,
                    RenderOptions(
                        control=args.control, lines=args.lines, labels=args.labels
                    ),
                )
            elif args.command == "stats":
                result = summary(clip)
                print(json.dumps(result, indent=2, allow_nan=False))
                source = result["attack_directions"]["source"]
                print(
                    "Attack directions: "
                    + (
                        "metadata"
                        if source == "metadata"
                        else "inferred"
                        if source
                        else "unknown"
                    ),
                    file=sys.stderr,
                )
            else:
                opts = RenderOptions(
                    width=dimensions[0],
                    height=dimensions[1],
                    trails=args.trails,
                    shape=args.shape,
                    heatmap=args.heatmap,
                    hud=not args.no_hud,
                    labels=args.labels,
                    control=args.control,
                    lines=args.lines,
                )
                render_video(
                    clip,
                    args.o,
                    opts,
                    args.start,
                    args.end,
                    side_by_side=args.side_by_side,
                    video=args.video,
                )
        return 0
    except (ValueError, OSError, RuntimeError, KloppyError) as exc:
        print(f"pitch-replay: {' '.join(str(exc).split())}", file=sys.stderr)
        return 2
    except SystemExit as exc:
        return int(exc.code or 0)


if __name__ == "__main__":
    sys.exit(main())
