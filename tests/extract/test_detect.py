import builtins
import sys
import types

import numpy as np
import pandas as pd
import pytest

from pitch_replay.extract import ExtractNotInstalled
from pitch_replay.extract.detect import (
    DET_COLUMNS,
    FakeDetector,
    RFDetrDetector,
    UltralyticsDetector,
    to_rgb_tensors,
)


def test_fake_detector_columns():
    boxes = pd.DataFrame(
        [(0, 1, "home", 1, 2, 3, 4), (0, 24, "ball", 1, 2, 3, 4)],
        columns=["frame", "track_id", "role", "x1", "y1", "x2", "y2"],
    )
    out = FakeDetector(boxes).detect([(0, np.zeros((10, 10, 3), np.uint8))])
    assert list(out) == DET_COLUMNS and out.cls.tolist() == ["person", "ball"]
    assert len(FakeDetector(boxes, drop_ball_every=1).detect([(0, None)])) == 1


def test_rfdetr_rejects_non_apache_size():
    with pytest.raises(ValueError, match="nano.*small.*medium.*large"):
        RFDetrDetector("xlarge")


def test_ultralytics_missing_message(monkeypatch):
    original = builtins.__import__

    def blocked(name, *args, **kw):
        if name == "ultralytics":
            raise ImportError("missing")
        return original(name, *args, **kw)

    monkeypatch.setattr(builtins, "__import__", blocked)
    with pytest.raises(
        ExtractNotInstalled, match="AGPL-3.0.*not installed.*pip install ultralytics"
    ):
        UltralyticsDetector("x")


def test_rfdetr_rgb_thresholds_and_batches(monkeypatch):
    import supervision as sv

    detector = RFDetrDetector(device="cpu", batch=2)

    class Model:
        def predict(self, images, threshold, include_source_image=True):
            assert include_source_image is False
            assert all(im[0, 0].tolist() == [3, 2, 1] for im in images)
            return [
                sv.Detections(
                    xyxy=np.array([[1, 1, 4, 5]] * 4, float),
                    confidence=np.array([0.4, 0.2, 0.1, 0.9]),
                    class_id=np.array([1, 37, 37, 3]),
                )
                for _ in images
            ]

    detector._model = Model()
    out = detector.detect(
        (i, np.full((8, 8, 3), [1, 2, 3], np.uint8)) for i in range(3)
    )
    assert out.groupby("frame").size().tolist() == [2, 2, 2]
    assert out.cls.tolist() == ["person", "ball"] * 3


@pytest.mark.models
def test_rfdetr_runs_on_a_frame():
    out = RFDetrDetector(device="cpu").detect(
        [(0, np.full((540, 960, 3), (40, 120, 40), np.uint8))]
    )
    assert list(out) == DET_COLUMNS
    assert out.cls.isin(["person", "ball", "referee", "goalkeeper"]).all()


class _Fake:
    """Stands in for `rfdetr`: records how the model is built, optimised and called."""

    def __init__(self):
        self.built, self.optimised, self.batches, self.prepared = [], [], [], []
        fake = self

        class Model:
            def __init__(self, **kwargs):
                fake.built.append(kwargs)

            def optimize_for_inference(self, **kwargs):
                fake.optimised.append(kwargs)

            def predict(self, images, threshold, include_source_image=True):
                import supervision as sv

                fake.batches.append(len(images))
                empty = sv.Detections(
                    xyxy=np.zeros((0, 4)),
                    confidence=np.zeros(0),
                    class_id=np.zeros(0, int),
                )
                return [empty] * len(images)

        self.module = types.SimpleNamespace(RFDETRNano=Model)


@pytest.fixture
def fake_rfdetr(monkeypatch):
    fake = _Fake()
    monkeypatch.setitem(sys.modules, "rfdetr", fake.module)

    def prepared(images, device):  # no GPU needed: remember where frames would go
        fake.prepared.append(device)
        return images

    monkeypatch.setattr("pitch_replay.extract.detect.to_rgb_tensors", prepared)
    return fake


def test_rfdetr_is_optimised_in_half_precision_on_cuda_only(fake_rfdetr):
    import torch

    RFDetrDetector(device="cuda")._load()
    assert fake_rfdetr.optimised == [
        {"compile": False, "batch_size": 8, "dtype": torch.float16}
    ]
    RFDetrDetector(device="cpu")._load()
    RFDetrDetector(device="mps")._load()
    assert len(fake_rfdetr.optimised) == 1


def test_rfdetr_optimisation_can_be_switched_off_or_kept_in_float32(fake_rfdetr):
    import torch

    RFDetrDetector(device="cuda", optimize=False)._load()
    assert fake_rfdetr.optimised == []
    RFDetrDetector(device="cuda", half=False, batch=3)._load()
    assert fake_rfdetr.optimised == [
        {"compile": False, "batch_size": 3, "dtype": torch.float32}
    ]


def test_rfdetr_loads_the_model_once(fake_rfdetr):
    detector = RFDetrDetector(device="cuda")
    assert detector._load() is detector._load()
    assert len(fake_rfdetr.built) == 1 and len(fake_rfdetr.optimised) == 1


def test_rfdetr_default_batch_depends_on_the_device(monkeypatch):
    assert RFDetrDetector(device="cuda").batch == 8
    assert RFDetrDetector(device="cpu").batch == 4
    assert RFDetrDetector(device="mps").batch == 4
    assert RFDetrDetector(device="cuda", batch=2).batch == 2
    assert RFDetrDetector(device="cpu", batch=16).batch == 16
    monkeypatch.setattr("pitch_replay.extract.detect.select_device", lambda d: "cuda")
    assert RFDetrDetector().batch == 8  # "auto" is resolved before the first detect()
    monkeypatch.setattr("pitch_replay.extract.detect.select_device", lambda d: "cpu")
    assert RFDetrDetector().batch == 4


def test_rfdetr_batch_must_be_positive():
    with pytest.raises(ValueError, match="positive"):
        RFDetrDetector(device="cuda", batch=0)


def test_rfdetr_short_last_batch_returns_every_frame(fake_rfdetr):
    detector = RFDetrDetector(device="cuda")
    frames = [(i, np.zeros((8, 8, 3), np.uint8)) for i in range(10)]
    out = detector.detect(frames)
    assert fake_rfdetr.batches == [8, 2]  # no padding with fake images
    assert list(out) == DET_COLUMNS and out.empty


def test_rfdetr_frame_numbers_survive_a_short_last_batch():
    import supervision as sv

    detector = RFDetrDetector(device="cpu", batch=8)

    class Model:
        def predict(self, images, threshold, include_source_image=True):
            return [
                sv.Detections(
                    xyxy=np.array([[1, 1, 4, 5]], float),
                    confidence=np.array([0.9]),
                    class_id=np.array([1]),
                )
                for _ in images
            ]

    detector._model = Model()
    out = detector.detect((i, np.zeros((8, 8, 3), np.uint8)) for i in range(10))
    assert out.frame.tolist() == list(range(10))


def test_to_rgb_tensors_flips_bgr_and_scales_to_unit_range():
    import torch

    image = np.zeros((2, 3, 3), np.uint8)
    image[0, 0] = [255, 51, 0]  # BGR
    (tensor,) = to_rgb_tensors([image], "cpu")
    assert tensor.shape == (3, 2, 3) and tensor.dtype == torch.float32
    assert tensor[:, 0, 0].tolist() == pytest.approx([0.0, 0.2, 1.0])
    assert 0 <= tensor.min() and tensor.max() <= 1
    assert image[0, 0].tolist() == [255, 51, 0]  # the caller's frame is not changed


def test_to_rgb_tensors_accepts_images_that_are_not_contiguous():
    view = np.zeros((4, 6, 3), np.uint8)[:, ::2]
    (tensor,) = to_rgb_tensors([view], "cpu")
    assert tensor.shape == (3, 4, 3)


def test_rfdetr_prepares_frames_on_the_gpu_only_when_optimised(fake_rfdetr):
    frames = [(i, np.zeros((8, 8, 3), np.uint8)) for i in range(2)]
    RFDetrDetector(device="cuda").detect(frames)
    assert fake_rfdetr.prepared == ["cuda"]
    RFDetrDetector(device="cuda", optimize=False).detect(frames)
    RFDetrDetector(device="cpu").detect(frames)
    assert fake_rfdetr.prepared == ["cuda"]  # unchanged for float32 and for the CPU
