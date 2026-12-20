
"""GPS log parsing and timestamp-based hazard location matching.

Supports GPX and CSV files.
Never generates or substitutes GPS coordinates.
"""

import csv
import math
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from pathlib import Path



def _parse_timestamp(value):
    """Convert an ISO timestamp or datetime into UTC."""

    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError("Timestamp must include a timezone")

        return value.astimezone(timezone.utc)

    if not isinstance(value, str) or not value.strip():
        raise ValueError("GPS timestamp must be a non-empty string")

    value = value.strip().replace("Z", "+00:00")
    timestamp = datetime.fromisoformat(value)

    if timestamp.tzinfo is None:
        raise ValueError("GPS timestamp must include a timezone")

    return timestamp.astimezone(timezone.utc)

def _validate_point(latitude, longitude):
    """Validate GPS coordinate ranges."""
    latitude = float(latitude)
    longitude = float(longitude)

    if not math.isfinite(latitude) or not math.isfinite(longitude):
        raise ValueError("GPS coordinates must be finite numbers")

    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90")

    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180")

    return latitude, longitude


def load_gpx(file_path):
    """Load timestamped GPS points from a GPX file."""
    root = ET.parse(file_path).getroot()
    points = []

    for element in root.iter():
        if not element.tag.endswith("trkpt") and not element.tag.endswith("wpt"):
            continue

        latitude = element.get("lat")
        longitude = element.get("lon")

        time_element = next(
            (child for child in element if child.tag.endswith("time")),
            None,
        )

        if latitude is None or longitude is None or time_element is None:
            continue

        lat, lon = _validate_point(latitude, longitude)

        points.append({
            "timestamp": _parse_timestamp(time_element.text),
            "latitude": lat,
            "longitude": lon,
        })

    return sorted(points, key=lambda point: point["timestamp"])


def load_csv(file_path):
    """Load timestamped GPS points from a CSV file.

    Expected columns:
    timestamp, latitude, longitude
    """
    points = []

    with open(file_path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)

        required = {"timestamp", "latitude", "longitude"}

        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(
                "CSV must contain timestamp, latitude, longitude columns"
            )

        for row in reader:
            lat, lon = _validate_point(
                row["latitude"],
                row["longitude"],
            )

            points.append({
                "timestamp": _parse_timestamp(row["timestamp"]),
                "latitude": lat,
                "longitude": lon,
            })

    return sorted(points, key=lambda point: point["timestamp"])


def load_gps_log(file_path):
    """Load GPS points from a GPX or CSV file."""
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"GPS file not found: {path}")

    extension = path.suffix.lower()

    if extension == ".gpx":
        return load_gpx(path)

    if extension == ".csv":
        return load_csv(path)

    raise ValueError("Only GPX and CSV files are supported")


def match_gps_point(
    gps_points,
    target_timestamp,
    tolerance_seconds=2.0,
):
    """Find the nearest GPS point within the allowed time tolerance."""
    if tolerance_seconds < 0:
        raise ValueError("Tolerance cannot be negative")

    if not gps_points:
        return None

    target = _parse_timestamp(target_timestamp)

    nearest = min(
        gps_points,
        key=lambda point: abs(
            (point["timestamp"] - target).total_seconds()
        ),
    )

    difference = abs(
        (nearest["timestamp"] - target).total_seconds()
    )

    if difference > tolerance_seconds:
        return None

    return {
        "latitude": nearest["latitude"],
        "longitude": nearest["longitude"],
        "location_source": "gps_log",
        "time_difference_seconds": difference,
    }


def frame_to_timestamp(frame_index, fps, recording_start):
    """Convert a video frame index into an absolute timestamp."""
    if isinstance(frame_index, bool) or not isinstance(frame_index, int):
        raise ValueError("Frame index must be an integer")

    if frame_index < 0:
        raise ValueError("Frame index cannot be negative")

    if not math.isfinite(fps) or fps <= 0:
        raise ValueError("FPS must be a positive finite number")

    start = _parse_timestamp(recording_start)

    from datetime import timedelta

    return start + timedelta(seconds=frame_index / fps)

def enrich_hazard_records(
    hazard_records,
    gps_points,
    fps,
    recording_start,
    tolerance_seconds=2.0,
):
    """
    Attach GPS coordinates to hazard records using their
    first detected frame and a verified recording start time.

    Returns copied records. Original records remain unchanged.
    Unmatched hazards retain unavailable GPS coordinates.
    """

    enriched_records = []

    for record in hazard_records:
        enriched = record.copy()

        frame_index = record.get("first_seen_frame")

        enriched["latitude"] = None
        enriched["longitude"] = None
        enriched["location_source"] = "unavailable"

        if frame_index is None or not gps_points:
            enriched_records.append(enriched)
            continue

        target_timestamp = frame_to_timestamp(
            frame_index=frame_index,
            fps=fps,
            recording_start=recording_start,
        )

        matched_point = match_gps_point(
            gps_points=gps_points,
            target_timestamp=target_timestamp,
            tolerance_seconds=tolerance_seconds,
        )

        if matched_point is not None:
            enriched["latitude"] = matched_point["latitude"]
            enriched["longitude"] = matched_point["longitude"]
            enriched["location_source"] = "gps_log"

        enriched_records.append(enriched)

    return enriched_records
