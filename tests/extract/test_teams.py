import cv2
import numpy as np
import pandas as pd
from synthetic_broadcast import make_broadcast

from pitch_replay.extract.teams import assign_roles, track_colours
from pitch_replay.extract.video import VideoReader
from pitch_replay.synthetic import synthetic_clip
from pitch_replay.tracking import DEFAULT_TEAM_COLOURS, Period


def lab(rgb):
    return cv2.cvtColor(np.array([[rgb]], np.float32) / 255, cv2.COLOR_RGB2LAB)[0, 0]


def squads(extra=None):
    colours = pd.DataFrame(
        [(i, *lab((230, 57, 70) if i < 11 else (42, 111, 219))) for i in range(1, 21)],
        columns=["track_id", "L", "a", "b"],
    )
    positions = pd.DataFrame(
        [(0, i, -25 if i < 11 else 25, 0) for i in range(1, 21)],
        columns=["frame", "track_id", "x", "y"],
    )
    if extra:
        colour, x = extra
        colours.loc[len(colours)] = [21, *lab(colour)]
        positions.loc[len(positions)] = [0, 21, x, 0]
    return colours, positions


def test_two_kits_split_cleanly():
    c, p = squads()
    c[["L", "a", "b"]] += np.random.default_rng(0).normal(0, 1.5, (len(c), 3))
    roles, meta = assign_roles(c, p)
    assert not roles.role.eq("referee").any()
    r = roles.set_index("track_id").role
    assert r.loc[1:10].eq("home").all() and r.loc[11:20].eq("away").all()
    assert (
        meta["home_colour"].startswith("#")
        and meta["home_colour"] != meta["away_colour"]
    )


def test_referee_outlier_in_midfield():
    c, p = squads(((255, 220, 30), 0))
    r, _ = assign_roles(c, p)
    assert r.set_index("track_id").role.loc[21] == "referee"


def test_goalkeeper_outlier_joins_side_team():
    c, p = squads(((255, 220, 30), -48))
    r, _ = assign_roles(c, p)
    assert r.set_index("track_id").role.loc[21] == "home"


def test_off_pitch_tracks_dropped():
    c, p = squads()
    p.loc[p.track_id == 1, "y"] = 37
    r, _ = assign_roles(c, p)
    assert 1 not in r.track_id.values


def test_similar_kits_fall_back_to_unknown():
    c, p = squads()
    c[["L", "a", "b"]] = [50, 2, 3]
    r, m = assign_roles(c, p)
    assert r.role.eq("unknown").all()
    assert m == {
        "home_colour": DEFAULT_TEAM_COLOURS["home"],
        "away_colour": DEFAULT_TEAM_COLOURS["away"],
    }


def test_fewer_than_six_tracks_unknown():
    c, p = squads()
    r, _ = assign_roles(c.iloc[:5], p[p.track_id <= 5])
    assert r.role.eq("unknown").all()


def test_detector_class_overrides_colour():
    c, p = squads()
    p["cls"] = "person"
    p.loc[p.track_id == 1, "cls"] = "referee"
    p.loc[p.track_id == 20, "cls"] = "goalkeeper"
    r, _ = assign_roles(c, p)
    r = r.set_index("track_id").role
    assert r[1] == "referee" and r[20] == "away"


def test_track_colours_ignore_grass(tmp_path):
    path = tmp_path / "fake.mp4"
    _, b = make_broadcast(synthetic_clip(1, 10), path)
    # Box width includes grass; torso extraction and masking should retain the kit.
    b["x1"] -= 6
    b["x2"] += 6
    with VideoReader(path) as reader:
        c = track_colours(b, reader)
    for r in c.itertuples():
        expected = lab(
            (230, 57, 70)
            if r.track_id <= 11
            else (42, 111, 219)
            if r.track_id <= 22
            else (247, 201, 72)
            if r.track_id == 23
            else (255, 255, 255)
        )
        assert np.linalg.norm(np.array([r.L, r.a, r.b]) - expected) < 15


def test_identical_player_kits_with_special_kits_unknown():
    c, p = squads()
    c[["L", "a", "b"]] = [50, 60, 30]
    for tid, x in [(21, -48), (22, 0)]:
        c.loc[len(c)] = [tid, 10, 0, 0]
        p.loc[len(p)] = [0, tid, x, 0]
    r, _ = assign_roles(c, p)
    assert r.role.eq("unknown").all()


def test_sideline_tracks_and_majority_outside_are_dropped():
    c, p = squads()
    p = p.astype({"x": float, "y": float})
    p.loc[p.track_id == 1, "y"] = 34.6
    p.loc[p.track_id == 2, "x"] = 53.1
    # Median x/y inside on opposite sides; most observations outside.
    p = p[p.track_id != 3]
    extra = pd.DataFrame(
        [(f, 3, x, y) for f, x, y in [(0, 54, 0), (1, 0, 36), (2, -54, 0), (3, 0, 0)]],
        columns=p.columns,
    )
    p = pd.concat([p, extra])
    roles, _ = assign_roles(c, p)
    assert set(roles.track_id).isdisjoint({1, 2, 3})


def test_colour_sampling_is_one_sequential_pass(tmp_path):
    path = tmp_path / "fake.mp4"
    _, boxes = make_broadcast(synthetic_clip(2, 10), path)

    class SequentialReader:
        def __init__(self, r):
            self.r = r
            self.seen = []

        def __iter__(self):
            for f, im in self.r:
                self.seen.append(f)
                yield f, im

        def read(self, f):
            raise AssertionError("random seek during colour sampling")

    with VideoReader(path) as r:
        reader = SequentialReader(r)
        assert not track_colours(boxes, reader, samples_per_track=3).empty
        assert reader.seen == list(range(20))


def test_yellow_and_green_kits_are_not_mistaken_for_grass():
    """Both hues fall inside the broad grass range; the turf beside them does not match."""

    def bgr(hsv):
        return cv2.cvtColor(np.uint8([[hsv]]), cv2.COLOR_HSV2BGR)[0, 0]

    light, dark = (45, 170, 130), (45, 190, 100)
    kits = {1: (30, 216, 232), 2: (88, 148, 76)}
    image = np.zeros((200, 300, 3), np.uint8)
    for x in range(0, 300, 40):  # mown stripes crossing the players
        image[:, x : x + 40] = bgr(light if x % 80 else dark)
    boxes = []
    for tid, x in [(1, 65), (2, 185)]:
        # The body fills only part of its box, so grass must still be removed.
        cv2.rectangle(
            image, (x + 9, 60), (x + 21, 120), tuple(map(int, bgr(kits[tid]))), -1
        )
        boxes.append((0, tid, x, 55, x + 30, 125))
    tracks = pd.DataFrame(boxes, columns=["frame", "track_id", "x1", "y1", "x2", "y2"])
    colours = track_colours(tracks, [(0, image)]).set_index("track_id")
    assert set(colours.index) == {1, 2}
    for tid, hsv in kits.items():
        expected = lab([int(v) for v in bgr(hsv)[::-1]])
        assert np.linalg.norm(colours.loc[tid] - expected) < 5


def green_and_yellow_squads(extra):
    """Dark green spreads towards black, as on real footage; extra: (id, Lab, x, y)."""
    rng = np.random.default_rng(1)
    rows, places = [], []
    for i in range(1, 21):
        base, noise = ((86, -19, 77), 3) if i < 11 else ((42, -16, 1), 5)
        rows.append((i, *(np.array(base) + rng.normal(0, noise, 3))))
        places.append((0, i, -20.0 if i < 11 else 20.0, 0.0))
    for tid, colour, x, y in extra:
        rows.append((tid, *colour))
        places.append((0, tid, x, y))
    return (
        pd.DataFrame(rows, columns=["track_id", "L", "a", "b"]),
        pd.DataFrame(places, columns=["frame", "track_id", "x", "y"]),
    )


def test_black_officials_are_not_the_dark_green_team():
    c, p = green_and_yellow_squads(
        [(21, (27, 0, -4), 14.0, -5.0), (22, (25, 5, -10), -35.0, -33.2)]
    )
    r = assign_roles(c, p)[0].set_index("track_id").role
    assert r[21] == "referee"  # in midfield
    assert r[22] == "referee"  # assistant on the touchline, level with the box
    assert r.loc[1:10].eq("home").all() and r.loc[11:20].eq("away").all()


def test_dark_goalkeeper_and_player_on_the_touchline_stay_in_their_team():
    c, p = green_and_yellow_squads(
        [(21, (27, 0, -4), -48.0, 1.0), (22, (84, -17, 74), -30.0, 33.5)]
    )
    r = assign_roles(c, p)[0].set_index("track_id").role
    assert r[21] == "home" and r[22] == "home"


def test_black_kit_is_a_team_not_officials():
    c, p = squads()
    c.loc[c.track_id > 10, ["L", "a", "b"]] = [25, 0, -2]
    r = assign_roles(c, p)[0].set_index("track_id").role
    assert r.loc[11:20].eq("away").all()


# --- plan 003: goalkeepers after the teams change ends --------------------------


def two_halves_squads():
    """Frames 0-9: red left, blue right. Frames 10-19: they have swapped ends.

    A track is a visible fragment, so every half has its own track ids.
    Track 21 is a yellow keeper on the left in half one, track 22 one on the left in half two.
    """
    red, blue, yellow = (230, 57, 70), (42, 111, 219), (255, 220, 30)
    rows, colours = [], []
    for ids, kit, x, frames in [
        (range(1, 11), red, -25, range(0, 10)),
        (range(11, 21), blue, 25, range(0, 10)),
        (range(31, 41), red, 25, range(10, 20)),
        (range(41, 51), blue, -25, range(10, 20)),
    ]:
        for tid in ids:
            colours.append((tid, *lab(kit)))
            rows += [(f, tid, x, 0, "person") for f in frames]
    for tid, frames in [(21, range(0, 10)), (22, range(10, 20))]:
        colours.append((tid, *lab(yellow)))
        rows += [(f, tid, -48, 0, "goalkeeper") for f in frames]
    return (
        pd.DataFrame(colours, columns=["track_id", "L", "a", "b"]),
        pd.DataFrame(rows, columns=["frame", "track_id", "x", "y", "cls"]),
    )


HALVES = [Period("first_half", 0, 9, None), Period("second_half", 10, 19, None)]


def test_keeper_on_the_same_side_belongs_to_different_teams_in_the_two_halves():
    c, p = two_halves_squads()
    roles, _ = assign_roles(c, p, periods=HALVES)
    r = roles.set_index("track_id").role
    assert r[21] == "home"  # left in half one: next to the red team
    assert r[22] == "away"  # left in half two: next to the blue team
    assert r.loc[1:10].eq("home").all() and r.loc[31:40].eq("home").all()
    assert r.loc[11:20].eq("away").all() and r.loc[41:50].eq("away").all()


def test_keeper_is_unknown_outside_every_period():
    c, p = two_halves_squads()
    roles, _ = assign_roles(c, p, periods=[Period("first_half", 0, 9, None)])
    r = roles.set_index("track_id").role
    assert r[21] == "home"
    assert r[22] == "unknown"  # no period to compare with; do not guess a team


def test_keeper_uses_the_period_where_most_of_its_frames_lie():
    c, p = two_halves_squads()
    p.loc[(p.track_id == 22) & (p.frame < 12), "frame"] += 8  # frames 10-11 -> 18-19
    # Now the track is entirely in the second half, and still belongs to the away team.
    roles, _ = assign_roles(c, p, periods=HALVES)
    assert roles.set_index("track_id").role[22] == "away"


def test_without_periods_the_roles_are_unchanged():
    c, p = squads(((255, 220, 30), -48))
    expected, _ = assign_roles(c, p)
    for empty in (None, []):
        actual, _ = assign_roles(c, p, periods=empty)
        pd.testing.assert_frame_equal(actual, expected)
