"""Command-line entry point for the viewer half of pitch-replay."""

import argparse
import json
import math
import re
import sys
from dataclasses import asdict, replace
from pathlib import Path

from kloppy.exceptions import KloppyError

from .analysis import (
    list_analyses,
    load_analysis,
    run_analysis,
    safe_analysis_path,
    save_analysis,
)
from .export import render_video
from .importers import import_open_data
from .renderer import RenderOptions
from .stats import summary
from .synthetic import synthetic_clip
from .tracking import (
    Period,
    frame_range,
    load_clip,
    save_clip,
    validate_periods,
    write_meta,
)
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


def _add_period_arguments(parser):
    """The halves, in seconds of the clip. Used by `periods` and `extract`."""
    parser.add_argument(
        "--first-half", nargs=2, type=float, metavar=("START", "END"), help="seconds"
    )
    parser.add_argument(
        "--second-half", nargs=2, type=float, metavar=("START", "END"), help="seconds"
    )
    parser.add_argument(
        "--home-attacks-first",
        choices=["left", "right"],
        help="direction of the home team in the first half; the second half gets the opposite",
    )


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

    periods = sub.add_parser(
        "periods",
        help="set or show the halves of a saved clip (without times: show them)",
    )
    periods.add_argument("folder", type=Path)
    _add_period_arguments(periods)

    analyse = sub.add_parser(
        "analyse", help="calculate and save an analysis next to the clip"
    )
    analyse.add_argument("folder", type=Path)
    analyse.add_argument("--label", help="a short name, part of the folder name")
    analyse.add_argument(
        "--again",
        metavar="NAME",
        help="calculate again with the parameters of a saved analysis, as a new one",
    )
    analyses = sub.add_parser("analyses", help="list the saved analyses of a clip")
    analyses.add_argument("folder", type=Path)
    analyses.add_argument("--show", metavar="NAME", help="print analysis.json")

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
            _add_period_arguments(p)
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
    periods = _periods_from_arguments(args, reader.info.n_frames, fps) or []
    if periods and args.home_attacks:
        raise ValueError("use --home-attacks-first with the halves, not --home-attacks")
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
        periods=periods,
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


def _period_from_seconds(n_frames, fps, name, start_s, end_s, home_attacks):
    duration = n_frames / fps
    if not all(math.isfinite(v) for v in (start_s, end_s)):
        raise ValueError(f"{name}: times must be finite numbers")
    if not 0 <= start_s < end_s <= duration + 1e-6:
        raise ValueError(
            f"{name}: times must satisfy 0 <= START < END <= clip length ({duration:g} s)"
        )
    first, stop = frame_range(n_frames, fps, start_s, end_s)
    if stop <= first:
        raise ValueError(f"{name}: no frame lies between START and END")
    return Period(name, first, stop - 1, home_attacks)


def _periods_from_arguments(args, n_frames, fps):
    """The halves given on the command line, as frames; None if none were given."""
    if args.first_half is None and args.second_half is None:
        if args.home_attacks_first:
            raise ValueError("--home-attacks-first needs --first-half or --second-half")
        return None
    first_direction = args.home_attacks_first
    second_direction = (
        None
        if first_direction is None
        else "left"
        if first_direction == "right"
        else "right"
    )
    periods = [
        _period_from_seconds(n_frames, fps, name, *window, direction)
        for name, window, direction in (
            ("first_half", args.first_half, first_direction),
            ("second_half", args.second_half, second_direction),
        )
        if window is not None
    ]
    validate_periods(periods, n_frames)  # e.g. overlapping halves, before any work
    return periods


def _periods_command(args):
    meta = load_clip(args.folder).meta
    periods = _periods_from_arguments(args, meta.n_frames, meta.fps)
    if periods is None:
        print(json.dumps([asdict(p) for p in meta.periods], indent=2))
        return
    write_meta(args.folder, replace(meta, periods=periods))


def _analyse_command(args):
    parameters, label = None, args.label or ""
    if args.again is not None:
        saved = load_analysis(safe_analysis_path(args.folder, args.again), False)
        parameters = saved.parameters
        label = args.label if args.label is not None else saved.label
    clip = load_clip(args.folder)
    print(save_analysis(run_analysis(clip, parameters, label), args.folder))


def _analyses_command(args):
    if args.show is not None:
        path = safe_analysis_path(args.folder, args.show)
        print((path / "analysis.json").read_text(encoding="utf-8"), end="")
        return
    if not (args.folder / "match.json").is_file():
        raise ValueError(f"{args.folder} is not a clip folder (no match.json)")
    entries = list_analyses(args.folder)
    if not entries:
        print("No analyses yet. Create one with: pitch-replay analyse FOLDER")
    for entry in entries:
        if entry.analysis is None:
            print(f"{entry.name}  unreadable: {entry.error}")
            continue
        state = {True: "outdated", False: "current", None: "unknown"}[entry.outdated]
        a = entry.analysis
        print(
            f"{entry.name}  {a.created_at}  {a.label or '-'}  v{a.package_version}  {state}"
        )


def _direction_note(result):
    """The stderr line of `stats`: where the attack directions came from."""
    label = {"metadata": "metadata", None: "unknown"}
    if result["periods"]:
        return (
            "per period ("
            + ", ".join(
                f"{p['name']}: {label.get(p['source'], 'inferred')}"
                for p in result["periods"]
            )
            + ")"
        )
    return label.get(result["attack_directions"]["source"], "inferred")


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
        elif args.command == "periods":
            _periods_command(args)
        elif args.command == "analyse":
            _analyse_command(args)
        elif args.command == "analyses":
            _analyses_command(args)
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
                print("Attack directions: " + _direction_note(result), file=sys.stderr)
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
