import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

SPEC = importlib.util.spec_from_file_location(
    "bench_detect", Path(__file__).parents[1] / "tools" / "bench_detect.py"
)
bench = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bench)


def table(rows):
    return pd.DataFrame(
        rows, columns=["frame", "x1", "y1", "x2", "y2", "confidence", "cls"]
    )


def people(n, frame=0, shift=0.0):
    return [
        (frame, 10 * i + shift, 0, 10 * i + 8 + shift, 20, 0.9, "person")
        for i in range(n)
    ]


def test_iou_matrix():
    a = np.array([[0, 0, 10, 10.0]])
    b = np.array([[0, 0, 10, 10.0], [5, 0, 15, 10.0], [20, 20, 30, 30.0]])
    assert bench.iou_matrix(a, b).round(3).tolist() == [[1.0, 0.333, 0.0]]
    assert bench.iou_matrix(a, np.zeros((0, 4))).shape == (1, 0)


def test_matched_fraction_uses_each_box_once():
    ref = table(people(2))
    assert bench.matched_fraction(ref, table(people(2))) == 1.0
    assert bench.matched_fraction(ref, table(people(1))) == 0.5
    assert bench.matched_fraction(ref, table([])) == 0.0
    assert bench.matched_fraction(ref, table(people(2, shift=4))) == 0.0


def test_same_result_checks_counts_and_boxes():
    ball = [(f, 0, 0, 2, 2, 0.5, "ball") for f in range(100)]
    ref = table([r for f in range(100) for r in people(14, f)] + ball)
    assert bench.same_result(ref, ref, 100)["ok"]
    no_ball = ref.loc[ref.cls.ne("ball")]
    assert not bench.same_result(ref, no_ball, 100)["ball_ok"]
    fewer = ref.loc[~(ref.cls.eq("person") & ref.x1.eq(0) & ref.frame.lt(50))]
    assert not bench.same_result(ref, fewer, 100)[
        "ok"
    ]  # 50 of 1400 people missing (3.6%)
