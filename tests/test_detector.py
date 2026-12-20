
from types import SimpleNamespace

import pytest

from ai.detector import parse_yolo_result


class FakeTensor:
    def __init__(self, values):
        self.values = values

    def cpu(self):
        return self

    def tolist(self):
        return self.values


class FakeBoxes:
    def __init__(self, coordinates, confidences, class_ids, track_ids=None):
        self.xyxy = FakeTensor(coordinates)
        self.conf = FakeTensor(confidences)
        self.cls = FakeTensor(class_ids)
        self.id = FakeTensor(track_ids) if track_ids is not None else None

    def __len__(self):
        return len(self.xyxy.values)


def create_fake_result(
    coordinates,
    confidences,
    class_ids,
    names,
    track_ids=None,
):
    boxes = FakeBoxes(
        coordinates,
        confidences,
        class_ids,
        track_ids,
    )

    return SimpleNamespace(
        orig_shape=(480, 640),
        boxes=boxes,
        names=names,
    )


def test_parse_car_detection():
    result = create_fake_result(
        [[100, 100, 300, 300]],
        [0.92],
        [2],
        {2: "car"},
    )

    detections = parse_yolo_result(result)

    assert len(detections) == 1
    assert detections[0]["class_name"] == "car"
    assert detections[0]["confidence"] == 0.92
    assert detections[0]["track_id"] is None
    assert "severity" not in detections[0]



def test_parse_pothole_detection():
    result = create_fake_result(
        [[100, 100, 200, 200]],
        [0.88],
        [0],
        {0: "pothole"},
    )

    detections = parse_yolo_result(result)

    assert detections[0]["class_name"] == "pothole"
    assert detections[0]["severity"]["severity"] == "MEDIUM"


def test_tracking_id_is_preserved():
    result = create_fake_result(
        [[100, 100, 200, 200]],
        [0.95],
        [0],
        {0: "person"},
        [42],
    )

    detections = parse_yolo_result(result)

    assert detections[0]["track_id"] == 42


def test_empty_detection_result():
    result = create_fake_result(
        [],
        [],
        [],
        {0: "person"},
    )

    assert parse_yolo_result(result) == []


def test_invalid_frame_dimensions():
    result = create_fake_result(
        [[100, 100, 200, 200]],
        [0.9],
        [0],
        {0: "person"},
    )

    result.orig_shape = (0, 640)

    with pytest.raises(ValueError):
        parse_yolo_result(result)
