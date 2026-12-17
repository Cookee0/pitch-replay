"""Match periods: format (step 1), directions (steps 2-4), command (step 5)."""

import json

import pandas as pd
import pytest
from test_stats import point

from pitch_replay import stats
from pitch_replay.tracking import (
    FRAME_COLUMNS,
    Clip,
    MatchMeta,
    Period,
    TeamMeta,
    TrackingFormatError,
    load_clip,
    save_clip,
)


def meta(n_frames=100, periods=None, home_attacks=None):
    return MatchMeta(
        25.0,
        TeamMeta("Home", "#E63946"),
        TeamMeta("Away", "#2A6FDB"),
        "test",
        n_frames,
        [],
        home_attacks=home_attacks,
        periods=periods or [],
    )


def one_player():
    return pd.DataFrame(
        [(0, 0.0, 1, "home", 0.0, 0.0, True, 1.0)], columns=FRAME_COLUMNS
    )


def two_halves():
    return [
        Period("first_half", 0, 49, "right"),
        Period("second_half", 50, 99, "left"),
    ]


# --- step 1: the format -------------------------------------------------------


def test_periods_round_trip(tmp_path):
    clip = Clip(meta(periods=two_halves()), one_player())
    save_clip(clip, tmp_path)
    loaded = load_clip(tmp_path)
    assert loaded.meta.periods == two_halves()
    assert loaded.meta == clip.meta


def test_period_without_direction_round_trip(tmp_path):
    periods = [Period("first_half", 0, 49, None)]
    save_clip(Clip(meta(periods=periods), one_player()), tmp_path)
    assert load_clip(tmp_path).meta.periods == periods


def test_old_match_json_without_periods_loads(tmp_path):
    save_clip(Clip(meta(), one_player()), tmp_path)
    data = json.loads((tmp_path / "match.json").read_text(encoding="utf-8"))
    data.pop("periods", None)
    (tmp_path / "match.json").write_text(json.dumps(data), encoding="utf-8")
    assert load_clip(tmp_path).meta.periods == []


def test_clip_without_periods_is_saved_without_the_key(tmp_path):
    """Older program versions must still open clips that have no periods."""
    save_clip(Clip(meta(), one_player()), tmp_path)
    data = json.loads((tmp_path / "match.json").read_text(encoding="utf-8"))
    assert "periods" not in data


def test_clip_with_periods_is_saved_with_the_key(tmp_path):
    save_clip(Clip(meta(periods=two_halves()), one_player()), tmp_path)
    data = json.loads((tmp_path / "match.json").read_text(encoding="utf-8"))
    assert data["periods"][0] == {
        "name": "first_half",
        "start_frame": 0,
        "end_frame": 49,
        "home_attacks": "right",
    }


@pytest.mark.parametrize(
    "periods",
    [
        [Period("first_half", 10, 5, None)],  # start after end
        [Period("first_half", -1, 5, None)],  # before the clip
        [Period("first_half", 0, 100, None)],  # end == n_frames
        [Period("first_half", 0, 49, "up")],  # not left, right or None
        [Period("first_half", 0, 49, None), Period("first_half", 50, 99, None)],  # name
        [
            Period("second_half", 50, 99, None),
            Period("first_half", 0, 49, None),
        ],  # order
        [
            Period("first_half", 0, 50, None),
            Period("second_half", 50, 99, None),
        ],  # overlap
        [Period("", 0, 49, None)],  # empty name
    ],
)
def test_invalid_periods_are_rejected(periods):
    with pytest.raises(TrackingFormatError):
        Clip(meta(periods=periods), one_player())


def test_adjacent_periods_are_valid():
    Clip(meta(periods=two_halves()), one_player())


def test_invalid_periods_in_match_json_are_rejected(tmp_path):
    save_clip(Clip(meta(periods=two_halves()), one_player()), tmp_path)
    data = json.loads((tmp_path / "match.json").read_text(encoding="utf-8"))
    data["periods"][1]["start_frame"] = 40  # overlaps the first half
    (tmp_path / "match.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(TrackingFormatError):
        load_clip(tmp_path)


def test_unknown_period_key_in_match_json_is_rejected(tmp_path):
    save_clip(Clip(meta(periods=two_halves()), one_player()), tmp_path)
    data = json.loads((tmp_path / "match.json").read_text(encoding="utf-8"))
    data["periods"][0]["extra"] = 1
    (tmp_path / "match.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(TrackingFormatError):
        load_clip(tmp_path)


# --- step 2: directions per period --------------------------------------------


def teams(frames, mirrored_from=None, y_shift=0.0):
    """Four home players left of the centre and four away players right of it.

    From `mirrored_from` on the teams have changed ends. Home then starts on the
    right, so it attacks left; before, home attacks right.
    """
    rows_ = []
    for f in frames:
        flip = -1 if mirrored_from is not None and f >= mirrored_from else 1
        for j, (role, side) in enumerate([("home", -1), ("away", 1)]):
            for i in range(4):
                rows_.append(
                    point(
                        f,
                        flip * side * (10 + i),
                        (0, 10, 3, 12)[i] + y_shift,
                        i + 1 + j * 10,
                        role,
                    )
                )
    return pd.DataFrame(rows_, columns=FRAME_COLUMNS)


def two_half_clip(periods, n=100, mirrored_from=50):
    return Clip(meta(n, periods), teams(range(n), mirrored_from))


def test_opposite_directions_in_two_halves():
    clip = two_half_clip(two_halves())
    assert stats.attack_directions_at(clip, 10) == {"home": 1, "away": -1}
    assert stats.attack_directions_at(clip, 49) == {"home": 1, "away": -1}
    assert stats.attack_directions_at(clip, 50) == {"home": -1, "away": 1}
    assert stats.attack_directions_at(clip, 99) == {"home": -1, "away": 1}


def test_frame_between_periods_or_outside_the_clip_has_no_direction():
    periods = [
        Period("first_half", 0, 39, "right"),
        Period("second_half", 60, 99, "left"),
    ]
    clip = two_half_clip(periods)
    assert stats.attack_directions_at(clip, 39) == {"home": 1, "away": -1}
    assert stats.attack_directions_at(clip, 40) is None  # half-time
    assert stats.attack_directions_at(clip, 59) is None
    assert stats.attack_directions_at(clip, 60) == {"home": -1, "away": 1}
    assert stats.attack_directions_at(clip, -1) is None
    assert stats.attack_directions_at(clip, 100) is None


def test_period_without_direction_is_inferred_from_its_own_frames():
    periods = [Period("first_half", 0, 49, None), Period("second_half", 50, 99, None)]
    clip = two_half_clip(periods)
    assert stats.attack_directions(clip) is None  # one value for both halves fails
    assert stats.attack_directions_at(clip, 10) == {"home": 1, "away": -1}
    assert stats.attack_directions_at(clip, 80) == {"home": -1, "away": 1}


def test_one_unknown_half_does_not_affect_the_other():
    data = teams(range(100), mirrored_from=50)
    data.loc[data.frame >= 50, "x"] = 0.0  # second half: both teams on the same spot
    periods = [Period("first_half", 0, 49, None), Period("second_half", 50, 99, None)]
    clip = Clip(meta(100, periods), data)
    assert stats.attack_directions_at(clip, 10) == {"home": 1, "away": -1}
    assert stats.attack_directions_at(clip, 80) is None


def test_stated_direction_wins_over_the_players_positions():
    periods = [Period("first_half", 0, 49, "left"), Period("second_half", 50, 99, None)]
    clip = two_half_clip(periods)
    assert stats.attack_directions_at(clip, 10) == {"home": -1, "away": 1}
    assert stats.attack_directions_at(clip, 80) == {"home": -1, "away": 1}


def test_without_periods_the_result_is_attack_directions():
    inferred = Clip(meta(100), teams(range(100)))
    stated = Clip(meta(100, home_attacks="left"), teams(range(100)))
    unknown = Clip(meta(100), teams(range(100), mirrored_from=50))
    for clip in (inferred, stated, unknown):
        for frame in (0, 49, 99):
            assert stats.attack_directions_at(clip, frame) == stats.attack_directions(
                clip
            )
    assert stats.attack_directions_at(unknown, 10) is None


def test_directions_are_computed_once_per_period_not_once_per_frame(monkeypatch):
    clip = two_half_clip(
        [Period("first_half", 0, 49, None), Period("second_half", 50, 99, None)]
    )
    calls = []
    original = stats._usable_rows
    monkeypatch.setattr(stats, "_usable_rows", lambda c: calls.append(1) or original(c))
    for frame in range(100):
        stats.attack_directions_at(clip, frame)
    assert len(calls) <= 2


def test_cache_follows_changes_of_the_periods():
    clip = two_half_clip(two_halves())
    assert stats.attack_directions_at(clip, 10) == {"home": 1, "away": -1}
    clip.meta.periods = [Period("first_half", 0, 49, "left")]
    assert stats.attack_directions_at(clip, 10) == {"home": -1, "away": 1}
    assert stats.attack_directions_at(clip, 80) is None


def test_period_without_direction_and_without_players_is_unknown():
    clip = Clip(
        meta(100, two_halves()[:1] + [Period("second_half", 50, 99, None)]),
        one_player(),
    )
    assert stats.attack_directions_at(clip, 80) is None
    assert stats.attack_directions_at(clip, 10) == {"home": 1, "away": -1}


# --- step 3: the statistics use the direction of the shown frame --------------


def with_keepers(data, mirrored_from=50):
    """Add one keeper per team at its own goal; they swap ends with the teams."""
    extra = []
    for f in sorted(data.frame.unique()):
        flip = -1 if f >= mirrored_from else 1
        extra.append(point(int(f), flip * -50.0, 0, 9, "home"))
        extra.append(point(int(f), flip * 50.0, 0, 19, "away"))
    return pd.concat(
        [data, pd.DataFrame(extra, columns=FRAME_COLUMNS)], ignore_index=True
    )


def mirrored_clip(periods):
    return Clip(meta(100, periods), with_keepers(teams(range(100), mirrored_from=50)))


@pytest.mark.parametrize(
    "periods",
    [
        two_halves(),
        [Period("first_half", 0, 49, None), Period("second_half", 50, 99, None)],
    ],
)
def test_line_height_is_equal_when_the_second_half_is_mirrored(periods):
    series = stats.position_series(mirrored_clip(periods))
    for role in ("home", "away"):
        line = series[f"{role}_line"]
        # Outfield players 10-13 m from the centre; the keeper at the goal is excluded.
        assert line[:50].to_numpy() == pytest.approx(39.5)
        assert line[50:].to_numpy() == pytest.approx(39.5)


def test_without_periods_a_change_of_ends_gives_no_line():
    series = stats.position_series(mirrored_clip([]))
    assert series.home_line.isna().all() and series.away_line.isna().all()


def test_single_frame_functions_use_the_direction_of_their_frame():
    clip = mirrored_clip(two_halves())
    for frame in (10, 80):
        for role in ("home", "away"):
            assert stats.defensive_line(clip, frame, role)["height_m"] == pytest.approx(
                39.5
            )
            shape = stats.team_shape(clip, frame, role)
            assert shape["n"] == 4  # the keeper is not part of the shape
            assert len(stats.team_shape_hull(clip, frame, role)) >= 3


def test_frames_outside_every_period_have_no_line_and_keep_the_keeper():
    clip = mirrored_clip([Period("first_half", 0, 39, "right")])
    assert stats.defensive_line(clip, 70, "home") is None
    assert stats.team_shape(clip, 70, "home")["n"] == 5
    assert stats.team_shape(clip, 10, "home")["n"] == 4


def test_position_series_cache_follows_the_periods():
    clip = mirrored_clip(two_halves())
    assert stats.position_series(clip).home_line.notna().all()
    clip.meta.periods = []
    assert stats.position_series(clip).home_line.isna().all()


# --- step 4: summary and the "direction inferred" note ------------------------


def test_summary_keeps_attack_directions_and_adds_periods():
    clip = mirrored_clip(
        [Period("first_half", 0, 49, None), Period("second_half", 50, 99, "left")]
    )
    result = stats.summary(clip)
    assert "attack_directions" in result  # the old key stays
    assert result["periods"] == [
        {
            "name": "first_half",
            "start_frame": 0,
            "end_frame": 49,
            "home": 1,
            "away": -1,
            "source": "inferred",
        },
        {
            "name": "second_half",
            "start_frame": 50,
            "end_frame": 99,
            "home": -1,
            "away": 1,
            "source": "metadata",
        },
    ]
    json.dumps(result, allow_nan=False)


def test_summary_period_with_unknown_direction_has_no_home_away():
    data = teams(range(100))
    data["x"] = 0.0
    clip = Clip(meta(100, [Period("first_half", 0, 99, None)]), data)
    (entry,) = stats.summary(clip)["periods"]
    assert entry == {
        "name": "first_half",
        "start_frame": 0,
        "end_frame": 99,
        "source": None,
    }


def test_summary_of_a_clip_without_periods_has_an_empty_list():
    result = stats.summary(Clip(meta(100), teams(range(100))))
    assert result["periods"] == []
    assert result["attack_directions"] == {"home": 1, "away": -1, "source": "inferred"}


@pytest.mark.parametrize("compact", [False, True])
def test_inferred_note_follows_the_shown_frame(compact, monkeypatch):
    from test_position_rendering import capture_text

    from pitch_replay.renderer import Renderer, RenderOptions

    clip = mirrored_clip(
        [Period("first_half", 0, 49, None), Period("second_half", 50, 99, "left")]
    )
    renderer = Renderer(clip)
    texts = capture_text(renderer, monkeypatch)
    opts = RenderOptions(lines=True, compact_hud=compact)
    renderer.frame_image(10, opts)  # first half: inferred
    first = [t for t, _ in texts]
    texts.clear()
    renderer.frame_image(80, opts)  # second half: stated
    second = [t for t, _ in texts]
    assert "direction inferred" in first
    assert any(t.endswith(" m*") for t in first)
    assert "direction inferred" not in second
    assert any(t.endswith(" m") for t in second) and not any(
        t.endswith(" m*") for t in second
    )


# --- step 5: the `periods` command ---------------------------------------------


def saved_clip(tmp_path, periods=None, n=100):
    folder = tmp_path / "clip"
    save_clip(
        Clip(meta(n, periods or []), teams(range(n), mirrored_from=n // 2)), folder
    )
    return folder


def run_periods(folder, *args):
    from pitch_replay.cli import main

    return main(["periods", str(folder), *map(str, args)])


def test_periods_command_sets_both_halves(tmp_path):
    folder = saved_clip(tmp_path)  # 100 frames at 25 fps = 4 s
    frames_before = (folder / "frames.parquet").read_bytes()
    code = run_periods(
        folder,
        "--first-half",
        0,
        2,
        "--second-half",
        2,
        4,
        "--home-attacks-first",
        "right",
    )
    assert code == 0
    assert load_clip(folder).meta.periods == [
        Period("first_half", 0, 49, "right"),
        Period("second_half", 50, 99, "left"),
    ]
    assert (folder / "frames.parquet").read_bytes() == frames_before
    assert sorted(p.name for p in folder.iterdir()) == ["frames.parquet", "match.json"]


def test_periods_command_second_half_gets_the_opposite_direction(tmp_path):
    folder = saved_clip(tmp_path)
    run_periods(
        folder,
        "--first-half",
        0,
        2,
        "--second-half",
        2,
        4,
        "--home-attacks-first",
        "left",
    )
    first, second = load_clip(folder).meta.periods
    assert (first.home_attacks, second.home_attacks) == ("left", "right")


def test_periods_command_without_direction_leaves_it_unknown(tmp_path):
    folder = saved_clip(tmp_path)
    assert run_periods(folder, "--first-half", 0, 2, "--second-half", 2, 4) == 0
    assert [p.home_attacks for p in load_clip(folder).meta.periods] == [None, None]


def test_periods_command_prints_the_periods_without_times(tmp_path, capsys):
    folder = saved_clip(tmp_path, two_halves())
    before = (folder / "match.json").read_bytes()
    assert run_periods(folder) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed == [
        {
            "name": "first_half",
            "start_frame": 0,
            "end_frame": 49,
            "home_attacks": "right",
        },
        {
            "name": "second_half",
            "start_frame": 50,
            "end_frame": 99,
            "home_attacks": "left",
        },
    ]
    assert (folder / "match.json").read_bytes() == before


def test_periods_command_prints_an_empty_list_for_an_old_clip(tmp_path, capsys):
    assert run_periods(saved_clip(tmp_path)) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_periods_command_replaces_existing_periods(tmp_path):
    folder = saved_clip(tmp_path, two_halves())
    assert run_periods(folder, "--first-half", 0, 1) == 0
    assert load_clip(folder).meta.periods == [Period("first_half", 0, 24, None)]


@pytest.mark.parametrize(
    "args",
    [
        ["--first-half", 0, 5],  # beyond the 4 s clip
        ["--first-half", 3, 2],  # end before start
        ["--first-half", 2, 2],  # empty
        ["--first-half", -1, 2],
        ["--first-half", 0, 3, "--second-half", 2, 4],  # overlap
        ["--first-half", 2, 4, "--second-half", 0, 2],  # second half before the first
        ["--first-half", 0, "nan"],
        ["--home-attacks-first", "right"],  # a direction without a half
        ["--first-half", 0, 2, "--home-attacks-first", "up"],
        ["--first-half", 0],  # END missing
    ],
)
def test_periods_command_rejects_bad_input_and_changes_nothing(tmp_path, capsys, args):
    folder = saved_clip(tmp_path, two_halves())
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    assert run_periods(folder, *args) == 2
    err = capsys.readouterr().err
    assert "pitch-replay:" in err
    assert (
        "invalid choice: 'periods'" not in err
    )  # the command must exist; the input is at fault
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before


def test_periods_command_on_a_missing_folder_returns_2(tmp_path, capsys):
    assert run_periods(tmp_path / "missing", "--first-half", 0, 1) == 2
    assert "invalid choice: 'periods'" not in capsys.readouterr().err


def test_stats_after_the_periods_command_uses_the_periods(tmp_path, capsys):
    from pitch_replay.cli import main

    folder = saved_clip(tmp_path)
    run_periods(
        folder,
        "--first-half",
        0,
        2,
        "--second-half",
        2,
        4,
        "--home-attacks-first",
        "right",
    )
    capsys.readouterr()
    assert main(["stats", str(folder)]) == 0
    out = capsys.readouterr()
    assert [p["source"] for p in json.loads(out.out)["periods"]] == [
        "metadata",
        "metadata",
    ]
    assert "first_half: metadata" in out.err and "second_half: metadata" in out.err
