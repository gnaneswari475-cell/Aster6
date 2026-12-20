from ai.gps_matcher import enrich_hazard_records
from ai.gps_matcher import load_gpx, load_csv, load_gps_log
import pytest
from datetime import datetime, timezone

from ai.gps_matcher import (
    _validate_point,
    frame_to_timestamp,
    match_gps_point,
)


@pytest.fixture
def sample_gps_points():
    """Synthetic test data only; not real road coordinates."""
    return [
        {
            "timestamp": datetime(
                2026, 12, 20, 10, 0, 0, tzinfo=timezone.utc
            ),
            "latitude": 12.0,
            "longitude": 77.0,
        },
        {
            "timestamp": datetime(
                2026, 12, 20, 10, 0, 2, tzinfo=timezone.utc
            ),
            "latitude": 12.001,
            "longitude": 77.001,
        },
    ]


# TEST 1: Find the nearest GPS point
def test_match_nearest_gps_point(sample_gps_points):
    result = match_gps_point(
        sample_gps_points,
        "2026-12-20T10:00:01Z",
    )

    assert result is not None
    assert result["location_source"] == "gps_log"
    assert result["latitude"] in (12.0, 12.001)


# TEST 2: Reject a GPS point outside the time tolerance
def test_no_match_outside_tolerance(sample_gps_points):
    result = match_gps_point(
        sample_gps_points,
        "2026-12-20T10:01:00Z",
        tolerance_seconds=2,
    )

    assert result is None


# TEST 3: Handle an empty GPS log
def test_empty_gps_log():
    result = match_gps_point(
        [],
        "2026-12-20T10:00:00Z",
    )

    assert result is None


# TEST 4: Reject invalid latitude
def test_invalid_latitude():
    with pytest.raises(ValueError):
        _validate_point(95, 77)


# TEST 5: Reject invalid longitude
def test_invalid_longitude():
    with pytest.raises(ValueError):
        _validate_point(12, 190)


# TEST 6: Convert video frame into timestamp
def test_frame_to_timestamp():
    result = frame_to_timestamp(
        frame_index=250,
        fps=25,
        recording_start="2026-12-20T10:00:00Z",
    )

    assert result.isoformat() == "2026-12-20T10:00:10+00:00"


# TEST 7: Reject invalid FPS
def test_invalid_fps():
    with pytest.raises(ValueError):
        frame_to_timestamp(
            frame_index=100,
            fps=0,
            recording_start="2026-12-20T10:00:00Z",
        )

def test_load_csv_file(tmp_path):
    csv_file = tmp_path / "sample_gps.csv"
    csv_file.write_text(
        "timestamp,latitude,longitude\n"
        "2026-12-20T10:00:00Z,12.0,77.0\n"
        "2026-12-20T10:00:02Z,12.001,77.001\n",
        encoding="utf-8",
    )

    points = load_csv(csv_file)

    assert len(points) == 2
    assert points[0]["latitude"] == 12.0
    assert points[0]["longitude"] == 77.0


def test_load_gpx_file(tmp_path):
    gpx_file = tmp_path / "sample_gps.gpx"
    gpx_file.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <gpx version="1.1" creator="Aster6">
            <trk>
                <trkseg>
                    <trkpt lat="12.0" lon="77.0">
                        <time>2026-12-20T10:00:00Z</time>
                    </trkpt>
                </trkseg>
            </trk>
        </gpx>
        """,
        encoding="utf-8",
    )

    points = load_gpx(gpx_file)

    assert len(points) == 1
    assert points[0]["latitude"] == 12.0
    assert points[0]["longitude"] == 77.0


def test_load_gps_log_csv(tmp_path):
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text(
        "timestamp,latitude,longitude\n"
        "2026-12-20T10:00:00Z,12.0,77.0\n",
        encoding="utf-8",
    )

    points = load_gps_log(csv_file)

    assert len(points) == 1


def test_load_gps_log_unsupported_extension(tmp_path):
    file_path = tmp_path / "sample.txt"
    file_path.write_text("sample", encoding="utf-8")

    with pytest.raises(ValueError):
        load_gps_log(file_path)


def test_load_csv_missing_columns(tmp_path):
    csv_file = tmp_path / "invalid.csv"
    csv_file.write_text(
        "latitude,longitude\n12.0,77.0\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        load_csv(csv_file)

def test_enrich_hazard_with_matching_gps(sample_gps_points):
    hazards = [
        {
            "track_id": 1,
            "first_seen_frame": 25,
            "latitude": None,
            "longitude": None,
            "location_source": "unavailable",
        }
    ]

    enriched = enrich_hazard_records(
        hazard_records=hazards,
        gps_points=sample_gps_points,
        fps=25,
        recording_start="2026-12-20T10:00:00Z",
        tolerance_seconds=2,
    )

    assert enriched[0]["latitude"] is not None
    assert enriched[0]["longitude"] is not None
    assert enriched[0]["location_source"] == "gps_log"


def test_enrich_hazard_without_gps_match(sample_gps_points):
    hazards = [
        {
            "track_id": 2,
            "first_seen_frame": 250,
        }
    ]

    enriched = enrich_hazard_records(
        hazard_records=hazards,
        gps_points=sample_gps_points,
        fps=25,
        recording_start="2026-12-20T10:00:00Z",
        tolerance_seconds=1,
    )

    assert enriched[0]["latitude"] is None
    assert enriched[0]["longitude"] is None
    assert enriched[0]["location_source"] == "unavailable"


def test_enrich_hazard_with_empty_gps_log():
    hazards = [
        {
            "track_id": 3,
            "first_seen_frame": 25,
        }
    ]

    enriched = enrich_hazard_records(
        hazard_records=hazards,
        gps_points=[],
        fps=25,
        recording_start="2026-12-20T10:00:00Z",
    )

    assert enriched[0]["latitude"] is None
    assert enriched[0]["longitude"] is None
    assert enriched[0]["location_source"] == "unavailable"


def test_enrichment_does_not_modify_original_hazards(sample_gps_points):
    hazards = [
        {
            "track_id": 4,
            "first_seen_frame": 25,
        }
    ]

    enriched = enrich_hazard_records(
        hazard_records=hazards,
        gps_points=sample_gps_points,
        fps=25,
        recording_start="2026-12-20T10:00:00Z",
    )

    assert "latitude" not in hazards[0]
    assert enriched[0]["latitude"] is not None

