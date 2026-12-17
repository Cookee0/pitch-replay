import json
from pathlib import Path
from unittest.mock import Mock

import imageio_ffmpeg
import pytest

from pitch_replay.cli import main
from pitch_replay.synthetic import synthetic_clip
from pitch_replay.tracking import load_clip, save_clip


def test_stats_prints_json(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    assert main(["stats", str(tmp_path)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {
        "possession_share",
        "pass_count",
        "tracks",
        "teams",
        "attack_directions",
        "periods",
    }


def test_render_writes_file(tmp_path):
    save_clip(synthetic_clip(0.2), tmp_path / "clip")
    out = tmp_path / "out.mp4"
    assert (
        main(
            [
                "render",
                str(tmp_path / "clip"),
                "-o",
                str(out),
                "--size",
                "320x180",
                "--trails",
                "--shape",
                "--heatmap",
                "away",
                "--no-hud",
                "--no-labels",
            ]
        )
        == 0
    )
    assert imageio_ffmpeg.count_frames_and_secs(str(out))[0] == 5


def test_missing_folder_returns_2(tmp_path, capsys):
    assert main(["stats", str(tmp_path / "missing")]) == 2
    error = capsys.readouterr().err
    assert len(error.splitlines()) == 1 and "Traceback" not in error


def test_bad_size_returns_2(tmp_path, capsys):
    assert (
        main(
            ["render", str(tmp_path), "-o", str(tmp_path / "o.mp4"), "--size", "banana"]
        )
        == 2
    )
    error = capsys.readouterr().err
    assert "size" in error and "Traceback" not in error


def test_demo_offline_saves_clip(tmp_path, monkeypatch):
    viewer = Mock()
    monkeypatch.setattr("pitch_replay.cli.run_viewer", viewer)
    assert main(["demo", "--offline", "-o", str(tmp_path)]) == 0
    assert load_clip(tmp_path).meta.n_frames == 250
    viewer.assert_called_once()


def test_demo_no_view(tmp_path, monkeypatch):
    viewer = Mock()
    monkeypatch.setattr("pitch_replay.cli.run_viewer", viewer)
    assert main(["demo", "--offline", "--no-view", "-o", str(tmp_path)]) == 0
    viewer.assert_not_called()


def test_demo_falls_back_when_network_unavailable(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "pitch_replay.cli.import_open_data", Mock(side_effect=OSError("offline"))
    )
    assert main(["demo", "--no-view", "-o", str(tmp_path)]) == 0
    assert load_clip(tmp_path).meta.source.startswith("Synthetic")


def test_import_and_view_dispatch(tmp_path, monkeypatch):
    importer = Mock(return_value=synthetic_clip(0.2))
    viewer = Mock()
    monkeypatch.setattr("pitch_replay.cli.import_open_data", importer)
    monkeypatch.setattr("pitch_replay.cli.run_viewer", viewer)
    assert (
        main(
            [
                "import",
                "metrica",
                "--match-id",
                "1",
                "--start",
                "3",
                "--end",
                "4",
                "-o",
                str(tmp_path),
            ]
        )
        == 0
    )
    importer.assert_called_once_with("metrica", "1", 3.0, 4.0)
    assert main(["view", str(tmp_path)]) == 0
    viewer.assert_called_once()


def test_invalid_clip_returns_2(tmp_path, capsys):
    (tmp_path / "match.json").write_text("bad json")
    assert main(["view", str(tmp_path)]) == 2
    error = capsys.readouterr().err
    assert len(error.splitlines()) == 1 and "Traceback" not in error


def test_non_object_metadata_returns_2(tmp_path, capsys):
    for root in [[], None, 5, "metadata"]:
        (tmp_path / "match.json").write_text(json.dumps(root))
        assert main(["stats", str(tmp_path)]) == 2
        error = capsys.readouterr().err
        assert len(error.splitlines()) == 1 and "Traceback" not in error


def test_nonfinite_import_window_returns_2(tmp_path, capsys):
    assert (
        main(
            [
                "import",
                "metrica",
                "--match-id",
                "1",
                "--end",
                "inf",
                "-o",
                str(tmp_path),
            ]
        )
        == 2
    )
    error = capsys.readouterr().err
    assert len(error.splitlines()) == 1 and "time window" in error


def test_kloppy_error_returns_one_line_and_2(tmp_path, monkeypatch, capsys):
    from kloppy.exceptions import KloppyError

    monkeypatch.setattr(
        "pitch_replay.cli.import_open_data",
        Mock(side_effect=KloppyError("invalid match\nid")),
    )
    assert (
        main(["import", "skillcorner", "--match-id", "bad", "-o", str(tmp_path)]) == 2
    )
    error = capsys.readouterr().err
    assert error == "pitch-replay: invalid match id\n"


def test_extract_requires_calibration_or_weights(capsys, tmp_path):
    assert (
        main(["extract", str(tmp_path / "missing.mp4"), "-o", str(tmp_path / "out")])
        == 2
    )
    assert "calibration" in capsys.readouterr().err


def test_extract_missing_video_returns_2(capsys, tmp_path):
    assert (
        main(
            [
                "extract",
                str(tmp_path / "missing.mp4"),
                "-o",
                str(tmp_path / "out"),
                "--calibration",
                str(tmp_path / "cal.json"),
            ]
        )
        == 2
    )
    assert "video" in capsys.readouterr().err.lower()


def test_extract_missing_extra_one_line(tmp_path, monkeypatch, capsys):
    from pitch_replay.extract import ExtractNotInstalled

    video = tmp_path / "exists.mp4"
    video.touch()

    def missing():
        raise ExtractNotInstalled(
            'Install extraction support: pip install "pitch-replay[extract]"'
        )

    monkeypatch.setattr("pitch_replay.extract.require_extract", missing)
    assert (
        main(
            [
                "extract",
                str(video),
                "-o",
                str(tmp_path / "out"),
                "--calibration",
                "none.json",
            ]
        )
        == 2
    )
    assert "pip install" in capsys.readouterr().err


def test_live_without_pitch_weights_only_records(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    run = Mock()
    monkeypatch.setattr("pitch_replay.extract.live.run_live", run)
    monkeypatch.setattr("pitch_replay.extract.detect.RFDetrDetector", Mock())
    assert main(["live", "srt://127.0.0.1:9000", "-o", str(tmp_path)]) == 0
    assert run.call_args.args[2].mapper is None
    assert run.call_args.kwargs["stall_timeout_s"] == 30.0
    assert run.call_args.kwargs["reconnect_timeout_s"] == 900.0


def test_live_timeouts_can_be_set(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    run = Mock()
    monkeypatch.setattr("pitch_replay.extract.live.run_live", run)
    monkeypatch.setattr("pitch_replay.extract.detect.RFDetrDetector", Mock())
    args = ["live", "srt://127.0.0.1:9000", "-o", str(tmp_path)]
    assert main([*args, "--stall-timeout", "10", "--reconnect-timeout", "60"]) == 0
    assert run.call_args.kwargs["stall_timeout_s"] == 10.0
    assert run.call_args.kwargs["reconnect_timeout_s"] == 60.0


def test_live_finish_needs_calibration_or_weights(tmp_path, capsys):
    assert main(["live-finish", str(tmp_path)]) == 2
    assert "calibration" in capsys.readouterr().err


def test_live_finish_analyses_the_saved_session(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    finish = Mock()
    monkeypatch.setattr("pitch_replay.extract.live.finish_live", finish)
    monkeypatch.setattr("pitch_replay.extract.calibration.load_calibration", Mock())
    monkeypatch.setattr("pitch_replay.extract.calibration.KeyframeFlowMapper", Mock())
    assert main(["live-finish", str(tmp_path), "--calibration", "c.json"]) == 0
    assert finish.call_args.args[0] == tmp_path
    assert finish.call_args.args[1].mapper is not None


# --- plan 004: saved analyses ----------------------------------------------


def _analyse(folder, capsys, label=None):
    """Run `analyse`, check that it worked, and return the new analysis folder."""
    capsys.readouterr()
    args = ["analyse", str(folder)] + (["--label", label] if label else [])
    assert main(args) == 0, capsys.readouterr().err
    return Path(capsys.readouterr().out.strip())


def _unknown_command(text):
    return "invalid choice" in text or "unrecognized arguments" in text


def test_analyse_saves_and_prints_the_path(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    assert main(["analyse", str(tmp_path), "--label", "First try"]) == 0
    path = Path(capsys.readouterr().out.strip())
    assert path.parent == tmp_path / "analyses"
    assert path.name.endswith("-first-try")
    data = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
    assert data["label"] == "First try"
    assert set(data["results"]) == {"summary"}
    assert (path / "events.parquet").is_file()


def test_stats_output_is_unchanged_by_analyses(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    assert main(["stats", str(tmp_path)]) == 0
    before = capsys.readouterr().out
    assert main(["analyse", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["stats", str(tmp_path)]) == 0
    assert capsys.readouterr().out == before


def test_analyses_lists_and_shows(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    assert main(["analyses", str(tmp_path)]) == 0
    assert "no analyses" in capsys.readouterr().out.lower()
    name = _analyse(tmp_path, capsys, "alpha").name
    assert main(["analyses", str(tmp_path)]) == 0
    listing = capsys.readouterr().out
    assert name in listing and "alpha" in listing and "0.1.0" in listing
    assert "outdated" not in listing
    assert main(["analyses", str(tmp_path), "--show", name]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["label"] == "alpha" and shown["analysis_version"] == 1


def test_analyses_marks_an_analysis_of_a_changed_clip_as_outdated(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    _analyse(tmp_path, capsys)
    before = load_clip(tmp_path).meta
    args = ["periods", str(tmp_path), "--first-half", "0", "0.1"]
    assert main(args + ["--home-attacks-first", "left"]) == 0
    assert load_clip(tmp_path).meta != before
    capsys.readouterr()
    assert main(["analyses", str(tmp_path)]) == 0
    assert "outdated" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["../x", "..", ".", "a/b", "a\\b", "C:evil", ""])
def test_show_rejects_names_with_a_path(tmp_path, capsys, name):
    save_clip(synthetic_clip(0.2), tmp_path)
    assert main(["analyses", str(tmp_path), "--show", name]) == 2
    err = capsys.readouterr().err
    assert err.startswith("pitch-replay: ") and not _unknown_command(err)
    assert "not an analysis name" in err


def test_show_rejects_a_missing_analysis(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    assert main(["analyses", str(tmp_path), "--show", "nope"]) == 2
    err = capsys.readouterr().err
    assert "no analysis named" in err and not _unknown_command(err)


def test_again_makes_a_new_analysis_with_the_saved_parameters(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    first = _analyse(tmp_path, capsys, "first")
    assert main(["analyse", str(tmp_path), "--again", first.name]) == 0
    second = Path(capsys.readouterr().out.strip())
    assert second != first and first.is_dir() and second.is_dir()
    one = json.loads((first / "analysis.json").read_text(encoding="utf-8"))
    two = json.loads((second / "analysis.json").read_text(encoding="utf-8"))
    assert two["parameters"] == one["parameters"]
    assert two["label"] == "first"
    assert two["results"] == one["results"]


def test_again_with_a_label_uses_the_new_label(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    first = _analyse(tmp_path, capsys, "first")
    assert main(["analyse", str(tmp_path), "--again", first.name, "--label", "b"]) == 0
    assert Path(capsys.readouterr().out.strip()).name.endswith("-b")


def test_again_rejects_unknown_parameters_of_a_saved_analysis(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    path = _analyse(tmp_path, capsys)
    data = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
    data["parameters"] = {"speed": 3}
    (path / "analysis.json").write_text(json.dumps(data), encoding="utf-8")
    assert main(["analyse", str(tmp_path), "--again", path.name]) == 2
    err = capsys.readouterr().err
    assert "unknown parameter" in err and not _unknown_command(err)
    assert len(list((tmp_path / "analyses").iterdir())) == 1


def test_again_rejects_a_path_name(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    assert main(["analyse", str(tmp_path), "--again", "../x"]) == 2
    assert "not an analysis name" in capsys.readouterr().err


def test_analyse_does_not_need_the_video(tmp_path, capsys):
    clip = synthetic_clip(0.2)
    clip.meta.source_video = "gone/renamed.mp4"
    save_clip(clip, tmp_path)
    assert main(["analyse", str(tmp_path)]) == 0
    assert "pitch-replay:" not in capsys.readouterr().err


def test_analyse_of_a_folder_that_is_no_clip_fails_cleanly(tmp_path, capsys):
    assert main(["analyse", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("pitch-replay: ") and not _unknown_command(err)
    assert not (tmp_path / "analyses").exists()


def test_analyses_of_a_folder_that_is_no_clip_fails(tmp_path, capsys):
    assert main(["analyses", str(tmp_path / "typo")]) == 2
    err = capsys.readouterr().err
    assert "not a clip folder" in err and not _unknown_command(err)


def test_analyses_lists_unreadable_folders(tmp_path, capsys):
    save_clip(synthetic_clip(0.2), tmp_path)
    broken = tmp_path / "analyses" / "20200101-000000-broken"
    broken.mkdir(parents=True)
    (broken / "analysis.json").write_text("{", encoding="utf-8")
    assert main(["analyses", str(tmp_path)]) == 0
    assert "20200101-000000-broken" in capsys.readouterr().out
