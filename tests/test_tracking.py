
from types import SimpleNamespace

import pytest

from ai.detector import track_video


class FakeTensor:
    def __init__(self, values):
        self.values = values

    def cpu(self):
        return self

    def tolist(self):
        return self.values


class FakeBoxes:
    def __init__(self, track_ids=None):
        coordinates = [[100, 100, 200, 200]] if track_ids else []

        self.xyxy = FakeTensor(coordinates)
        self.conf = FakeTensor([0.95] if track_ids else [])
        self.cls = FakeTensor([0] if track_ids else [])
        self.id = FakeTensor(track_ids) if track_ids is not None else None

    def __len__(self):
        return len(self.xyxy.values)


def create_frame(track_ids=None):
    return SimpleNamespace(
        orig_shape=(480, 640),
        boxes=FakeBoxes(track_ids),
        names={0: "person"},
    )


class FakeModel:
    def __init__(self, frames):
        self.frames = frames
        self.received_args = None

    def track(self, **kwargs):
        self.received_args = kwargs
        return iter(self.frames)


def test_video_frames_are_processed():
    model = FakeModel([
        create_frame([10]),
        create_frame([11]),
    ])

    results = list(track_video(model, "sample.mp4"))

    assert len(results) == 2
    assert results[0]["frame_index"] == 0
    assert results[1]["frame_index"] == 1


def test_tracking_ids_are_preserved():
    model = FakeModel([
        create_frame([42]),
    ])

    results = list(track_video(model, "sample.mp4"))

    detection = results[0]["detections"][0]
    assert detection["track_id"] == 42


def test_empty_video_frame():
    model = FakeModel([
        create_frame(None),
    ])

    results = list(track_video(model, "sample.mp4"))

    assert len(results) == 1
    assert results[0]["detections"] == []


def test_bytetrack_configuration_is_used():
    model = FakeModel([])

    list(track_video(model, "sample.mp4", confidence=0.4))

    assert model.received_args["tracker"] == "bytetrack.yaml"
    assert model.received_args["persist"] is True
    assert model.received_args["stream"] is True
    assert model.received_args["conf"] == 0.4


def test_invalid_confidence():
    model = FakeModel([])

    with pytest.raises(ValueError):
        list(track_video(model, "sample.mp4", confidence=1.5))

    assert model.received_args is None


def test_empty_video():
    model = FakeModel([])

    results = list(track_video(model, "sample.mp4"))

    assert results == []
