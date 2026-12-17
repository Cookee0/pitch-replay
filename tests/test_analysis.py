import json
import os
import subprocess
import sys
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

import pitch_replay
from pitch_replay import analysis as an
from pitch_replay.analysis import (
    EVENT_COLUMNS,
    Analysis,
    AnalysisFormatError,
    clip_fingerprint,
    empty_events,
    list_analyses,
    load_analysis,
    run_analysis,
    save_analysis,
    validate_events,
)
from pitch_replay.synthetic import synthetic_clip
from pitch_replay.tracking import Clip, load_clip, save_clip, write_meta


@pytest.fixture
def folder(tmp_path):
    path = tmp_path / "clip"
    save_clip(synthetic_clip(0.4), path)
    return path


@pytest.fixture
def clip(folder):
    return load_clip(folder)


def event(**changes):
    row = {
        "event_id": 1,
        "type": "pass",
        "team": "home",
        "start_frame": 2,
        "end_frame": 5,
        "x_start": 1.0,
        "y_start": -2.0,
        "x_end": 4.0,
        "y_end": 3.0,
        "outcome": None,
        "source": "auto",
        "confidence": 0.5,
    }
    row.update(changes)
    return pd.DataFrame([row])


# --- events table -----------------------------------------------------------


def test_empty_events_has_all_columns_and_types(clip):
    events = empty_events()
    assert list(events.columns) == EVENT_COLUMNS
    assert len(events) == 0
    assert events.event_id.dtype == "int32"
    assert events.start_frame.dtype == "int32"
    assert events.x_start.dtype == "float32"
    assert events.confidence.dtype == "float32"
    assert events.type.dtype == "string"
    assert len(validate_events(events, clip.meta)) == 0


def test_validate_events_accepts_a_good_row_and_fixes_types(clip):
    result = validate_events(event(), clip.meta)
    assert list(result.columns) == EVENT_COLUMNS
    assert result.event_id.dtype == "int32"
    assert result.x_end.dtype == "float32"
    assert result.outcome.isna().all()


def test_validate_events_accepts_unknown_team_coordinates_and_confidence(clip):
    row = event(
        team=None, x_start=None, y_start=None, x_end=np.nan, y_end=None, confidence=None
    )
    result = validate_events(row, clip.meta)
    assert result.team.isna().all()
    assert result.x_start.isna().all()
    assert result.confidence.isna().all()


@pytest.mark.parametrize(
    "changes",
    [
        {"event_id": 1.5},
        {"type": ""},
        {"type": None},
        {"team": "referee"},
        {"start_frame": -1},
        {"start_frame": 6, "end_frame": 5},
        {"end_frame": 10_000},
        {"x_start": float("inf")},
        {"source": "guess"},
        {"confidence": 1.5},
        {"outcome": 3},
    ],
)
def test_validate_events_rejects_bad_values(clip, changes):
    with pytest.raises(AnalysisFormatError):
        validate_events(event(**changes), clip.meta)


def test_validate_events_rejects_wrong_columns_and_duplicate_ids(clip):
    with pytest.raises(AnalysisFormatError, match="columns"):
        validate_events(event().drop(columns=["source"]), clip.meta)
    with pytest.raises(AnalysisFormatError, match="columns"):
        validate_events(event().assign(extra=1), clip.meta)
    twice = pd.concat([event(), event()], ignore_index=True)
    with pytest.raises(AnalysisFormatError, match="event_id"):
        validate_events(twice, clip.meta)


def test_analysis_format_error_is_a_value_error():
    assert issubclass(AnalysisFormatError, ValueError)


# --- fingerprint ------------------------------------------------------------


def test_fingerprint_is_stable_and_hex(folder):
    first = clip_fingerprint(folder)
    assert first == clip_fingerprint(folder)
    assert len(first) == 64 and int(first, 16) >= 0


def test_fingerprint_changes_with_match_json(folder, clip):
    before = clip_fingerprint(folder)
    write_meta(folder, replace(clip.meta, source="edited"))
    assert clip_fingerprint(folder) != before


def test_fingerprint_changes_with_frames(folder, clip):
    before = clip_fingerprint(folder)
    frames = clip.frames.copy()
    frames.loc[frames.index[0], "x"] += 1.0
    frames.to_parquet(folder / "frames.parquet", index=False)
    assert clip_fingerprint(folder) != before


def test_fingerprint_includes_the_file_name(tmp_path):
    # an empty view file must not hash like a missing one, and bytes moved to another
    # file must not hash like the original
    a, b, c = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    for path in (a, b, c):
        path.mkdir()
        (path / "match.json").write_bytes(b"x")
        (path / "frames.parquet").write_bytes(b"y")
    (b / "view.parquet").write_bytes(b"")
    (c / "frames.parquet").write_bytes(b"")
    (c / "view.parquet").write_bytes(b"y")
    assert len({clip_fingerprint(p) for p in (a, b, c)}) == 3


def test_fingerprint_ignores_other_files(folder):
    before = clip_fingerprint(folder)
    (folder / "boxes.parquet").write_bytes(b"whatever")
    (folder / "notes.txt").write_text("hello")
    assert clip_fingerprint(folder) == before


def test_fingerprint_of_a_missing_clip_fails(tmp_path):
    with pytest.raises(OSError):
        clip_fingerprint(tmp_path)


# --- running ----------------------------------------------------------------


def test_run_analysis_collects_summary_and_no_events(clip):
    result = run_analysis(clip, label="First Try")
    assert isinstance(result, Analysis)
    assert result.label == "First Try"
    assert result.parameters == {}
    assert result.results["summary"]["pass_count"] == clip_summary(clip)["pass_count"]
    assert len(result.events) == 0
    assert result.package_version == pitch_replay.__version__
    assert result.clip_fingerprint == clip_fingerprint(clip._folder)
    assert result.created_at.endswith("Z")


def clip_summary(clip):
    from pitch_replay.stats import summary

    return summary(clip)


def test_run_analysis_rejects_unknown_parameters(clip):
    with pytest.raises(ValueError, match="unknown parameter.*speed"):
        run_analysis(clip, {"speed": 3})


def test_run_analysis_needs_a_saved_clip():
    with pytest.raises(ValueError, match="saved"):
        run_analysis(synthetic_clip(0.2))


# --- saving and loading -----------------------------------------------------


def test_round_trip(folder, clip):
    original = run_analysis(clip, label="First Try")
    path = save_analysis(original, folder)
    assert path.parent == folder / "analyses"
    assert path.name.endswith("-first-try")
    assert (path / "analysis.json").is_file()
    assert (path / "events.parquet").is_file()
    loaded = load_analysis(path)
    assert loaded.name == path.name
    assert loaded.label == "First Try"
    assert loaded.created_at == original.created_at
    assert loaded.clip_fingerprint == original.clip_fingerprint
    assert loaded.package_version == original.package_version
    assert loaded.parameters == {}
    assert loaded.results == json.loads(json.dumps(original.results))
    assert list(loaded.events.columns) == EVENT_COLUMNS
    assert len(loaded.events) == 0


def test_json_has_the_documented_keys(folder, clip):
    path = save_analysis(run_analysis(clip), folder)
    data = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
    assert list(data) == [
        "analysis_version",
        "package_version",
        "created_at",
        "label",
        "clip_fingerprint",
        "parameters",
        "results",
    ]
    assert data["analysis_version"] == 1


def test_none_stays_null_and_nan_becomes_null(folder, clip):
    analysis = run_analysis(clip)
    analysis.results["unknown"] = None
    analysis.results["not_a_number"] = float("nan")
    analysis.results["nested"] = {"a": [1.0, float("inf"), np.float64("nan")]}
    path = save_analysis(analysis, folder)
    text = (path / "analysis.json").read_text(encoding="utf-8")
    assert "NaN" not in text and "Infinity" not in text
    loaded = load_analysis(path).results
    assert loaded["unknown"] is None and loaded["not_a_number"] is None
    assert loaded["nested"] == {"a": [1.0, None, None]}


def test_events_survive_a_round_trip(folder, clip):
    analysis = run_analysis(clip)
    analysis.events = validate_events(event(outcome="won"), clip.meta)
    loaded = load_analysis(save_analysis(analysis, folder))
    assert loaded.events.loc[0, "outcome"] == "won"
    assert loaded.events.loc[0, "type"] == "pass"
    assert loaded.events.event_id.dtype == "int32"
    assert loaded.events.confidence.dtype == "float32"


def test_invalid_events_are_not_saved(folder, clip):
    analysis = run_analysis(clip)
    analysis.events = event(source="guess")
    with pytest.raises(AnalysisFormatError):
        save_analysis(analysis, folder)
    assert not (folder / "analyses").exists() or not list(
        (folder / "analyses").iterdir()
    )


def test_two_saves_in_one_second_make_two_folders(folder, clip):
    analysis = run_analysis(clip, label="same")
    first = save_analysis(analysis, folder)
    second = save_analysis(analysis, folder)
    third = save_analysis(analysis, folder)
    assert first.name != second.name != third.name
    assert second.name == first.name + "-2"
    assert third.name == first.name + "-3"
    assert (first / "analysis.json").is_file()


def test_a_failed_write_leaves_no_partial_analysis(folder, clip, monkeypatch):
    def broken(self, *args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(pd.DataFrame, "to_parquet", broken)
    with pytest.raises(OSError, match="disk full"):
        save_analysis(run_analysis(clip), folder)
    root = folder / "analyses"
    assert not root.exists() or list(root.iterdir()) == []
    assert list_analyses(folder) == []


def test_unknown_analysis_version_is_rejected(folder, clip):
    path = save_analysis(run_analysis(clip), folder)
    data = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
    data["analysis_version"] = 2
    (path / "analysis.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AnalysisFormatError, match="analysis_version"):
        load_analysis(path)


def test_broken_files_are_rejected_as_format_errors(folder, clip, tmp_path):
    path = save_analysis(run_analysis(clip), folder)
    (path / "analysis.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(AnalysisFormatError):
        load_analysis(path)
    with pytest.raises(AnalysisFormatError):
        load_analysis(tmp_path / "missing")


@pytest.mark.parametrize(
    "key", ["clip_fingerprint", "created_at", "label", "package_version"]
)
def test_a_null_text_value_is_rejected(folder, clip, key):
    path = save_analysis(run_analysis(clip), folder)
    data = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
    data[key] = None
    (path / "analysis.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AnalysisFormatError, match=key):
        load_analysis(path)


def test_a_boolean_version_is_rejected(folder, clip):
    path = save_analysis(run_analysis(clip), folder)
    data = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
    data["analysis_version"] = True
    (path / "analysis.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AnalysisFormatError, match="analysis_version"):
        load_analysis(path)


def test_missing_keys_are_rejected(folder, clip):
    path = save_analysis(run_analysis(clip), folder)
    data = json.loads((path / "analysis.json").read_text(encoding="utf-8"))
    del data["clip_fingerprint"]
    (path / "analysis.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AnalysisFormatError, match="clip_fingerprint"):
        load_analysis(path)


@pytest.mark.parametrize(
    ("label", "ending"),
    [
        ("First try!", "first-try"),
        ("  Ärger  & Co. ", "rger-co"),
        ("../../evil", "evil"),
        ("", None),
        ("***", None),
        ("a" * 80, "a" * 40),
    ],
)
def test_label_is_cleaned_for_the_folder_name(folder, clip, label, ending):
    path = save_analysis(run_analysis(clip, label=label), folder)
    stamp = path.name[:15]
    assert len(stamp) == 15 and stamp[8] == "-" and stamp.replace("-", "").isdigit()
    rest = path.name[16:]
    assert rest == (ending or "")
    assert path.parent == folder / "analyses"
    assert load_analysis(path).label == label.strip()


def test_folder_name_uses_the_creation_time_in_utc(folder, clip):
    analysis = replace(run_analysis(clip, label="x"), created_at="2026-12-17T20:30:00Z")
    assert save_analysis(analysis, folder).name == "20261217-203000-x"


# --- listing ----------------------------------------------------------------


def test_list_is_sorted_and_marks_outdated(folder, clip):
    older = replace(run_analysis(clip, label="a"), created_at="2026-12-17T20:30:00Z")
    newer = replace(run_analysis(clip, label="b"), created_at="2026-12-17T20:31:00Z")
    save_analysis(newer, folder)
    save_analysis(older, folder)
    entries = list_analyses(folder)
    assert [e.name for e in entries] == ["20261217-203000-a", "20261217-203100-b"]
    assert [e.outdated for e in entries] == [False, False]
    write_meta(folder, replace(clip.meta, source="edited"))
    assert [e.outdated for e in list_analyses(folder)] == [True, True]


def test_list_without_analyses_is_empty(folder, tmp_path):
    assert list_analyses(folder) == []
    assert list_analyses(tmp_path / "nothing") == []


def test_list_reports_unreadable_ones_and_ignores_leftovers(folder, clip):
    good = save_analysis(run_analysis(clip, label="ok"), folder)
    bad = folder / "analyses" / "20200101-000000-broken"
    bad.mkdir()
    (bad / "analysis.json").write_text("{", encoding="utf-8")
    (folder / "analyses" / ".tmp-leftover").mkdir()
    (folder / "analyses" / "stray-file.txt").write_text("x")
    entries = list_analyses(folder)
    assert [e.name for e in entries] == [bad.name, good.name]
    assert entries[0].analysis is None and entries[0].error
    assert entries[1].analysis is not None and entries[1].error is None


def test_analysis_works_without_the_video_file(folder):
    # the video is not part of the fingerprint and is never opened
    from dataclasses import replace as _replace

    clip = load_clip(folder)
    write_meta(folder, _replace(clip.meta, source_video="missing/renamed.mp4"))
    clip = load_clip(folder)
    save_analysis(run_analysis(clip), folder)
    assert [e.outdated for e in list_analyses(folder)] == [False]


def test_module_has_no_extract_imports():
    code = (
        "import sys, pitch_replay.analysis, pitch_replay.cli;"
        "bad = [m for m in ('cv2','torch','rfdetr','supervision','ultralytics') if m in sys.modules];"
        "print(bad)"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "[]"


def test_load_validates_the_events_table(folder, clip):
    path = save_analysis(run_analysis(clip), folder)
    bad = event(start_frame=6, end_frame=5)  # the file is edited by hand
    bad.to_parquet(path / "events.parquet", index=False)
    with pytest.raises(AnalysisFormatError, match="start_frame"):
        load_analysis(path)
    event(team="referee").to_parquet(path / "events.parquet", index=False)
    with pytest.raises(AnalysisFormatError, match="team"):
        load_analysis(path)
    event(end_frame=10_000).to_parquet(path / "events.parquet", index=False)
    with pytest.raises(AnalysisFormatError, match="frames"):
        load_analysis(path)


def test_a_missing_events_file_is_rejected_when_loading_and_listing(folder, clip):
    path = save_analysis(run_analysis(clip), folder)
    (path / "events.parquet").unlink()
    with pytest.raises(AnalysisFormatError, match="events.parquet"):
        load_analysis(path)
    entry = list_analyses(folder)[0]
    assert entry.analysis is None and "events.parquet" in entry.error


def test_fingerprint_changes_with_the_view_table(folder, clip):
    before = clip_fingerprint(folder)
    view = pd.DataFrame(
        {
            "frame": [0],
            "polygon": [[-10.0, -10.0, 10.0, -10.0, 10.0, 10.0, -10.0, 10.0]],
        }
    )
    save_clip(Clip(clip.meta, clip.frames, view), folder)
    assert (folder / "view.parquet").exists()
    assert clip_fingerprint(folder) != before


def test_saving_retries_when_windows_briefly_refuses_the_rename(
    folder, clip, monkeypatch
):
    real, calls = os.rename, []

    def flaky(source, target):
        calls.append(target)
        if len(calls) < 3:
            raise PermissionError("held by a scanner")
        real(source, target)

    monkeypatch.setattr(an.os, "rename", flaky)
    monkeypatch.setattr(an.time, "sleep", lambda s: None)
    path = save_analysis(run_analysis(clip), folder)
    assert len(calls) == 3 and (path / "analysis.json").is_file()


def test_saving_gives_up_on_a_permanent_permission_error(folder, clip, monkeypatch):
    def refuse(source, target):
        raise PermissionError("denied")

    monkeypatch.setattr(an.os, "rename", refuse)
    monkeypatch.setattr(an.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        save_analysis(run_analysis(clip), folder)
    assert list((folder / "analyses").iterdir()) == []
