
from ai.hazard_tracker import HazardTracker


def make_detection(track_id, confidence=0.8, severity="LOW"):
    return {
        "track_id": track_id,
        "class_name": "pothole",
        "confidence": confidence,
        "severity": {
            "severity": severity,
            "severity_score": 20,
        },
    }


def test_same_track_id_creates_one_hazard():
    tracker = HazardTracker()

    tracker.update(0, [make_detection(1)])
    tracker.update(1, [make_detection(1)])
    tracker.update(2, [make_detection(1)])

    hazards = tracker.get_hazards()

    assert len(hazards) == 1
    assert hazards[0]["track_id"] == 1
    assert hazards[0]["detection_count"] == 3


def test_different_track_ids_create_separate_hazards():
    tracker = HazardTracker()

    tracker.update(
        0,
        [
            make_detection(1),
            make_detection(2),
        ],
    )

    hazards = tracker.get_hazards()

    assert len(hazards) == 2


def test_average_confidence():
    tracker = HazardTracker()

    tracker.update(0, [make_detection(1, 0.6)])
    tracker.update(1, [make_detection(1, 0.8)])

    hazard = tracker.get_hazards()[0]

    assert hazard["average_confidence"] == 0.7


def test_severity_counts():
    tracker = HazardTracker()

    tracker.update(0, [make_detection(1, severity="LOW")])
    tracker.update(1, [make_detection(1, severity="HIGH")])

    hazard = tracker.get_hazards()[0]

    assert hazard["severity_counts"]["LOW"] == 1
    assert hazard["severity_counts"]["HIGH"] == 1


def test_missing_track_id_is_ignored():
    tracker = HazardTracker()

    tracker.update(0, [make_detection(None)])

    assert tracker.get_hazards() == []


def test_empty_detections():
    tracker = HazardTracker()

    tracker.update(0, [])

    assert tracker.get_hazards() == []


def test_first_and_last_seen_frames():
    tracker = HazardTracker()

    tracker.update(5, [make_detection(1)])
    tracker.update(10, [make_detection(1)])

    hazard = tracker.get_hazards()[0]

    assert hazard["first_seen_frame"] == 5
    assert hazard["last_seen_frame"] == 10


def test_location_fields_remain_unavailable():
    tracker = HazardTracker()

    tracker.update(0, [make_detection(1)])

    hazard = tracker.get_hazards()[0]

    assert hazard["latitude"] is None
    assert hazard["longitude"] is None
    assert hazard["location_source"] == "unavailable"

