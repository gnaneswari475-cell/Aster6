
import json
from pathlib import Path


SEVERITY_PRIORITY = {
    "UNKNOWN": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
}


def get_final_severity(severity_counts):
    """Return the maximum observed severity."""
    observed = [
        severity
        for severity, count in severity_counts.items()
        if count > 0 and severity in SEVERITY_PRIORITY
        and severity != "UNKNOWN"
    ]

    if not observed:
        return "UNKNOWN"

    return max(observed, key=lambda s: SEVERITY_PRIORITY[s])


def get_dominant_severity(severity_counts):
    """Return the most frequently observed severity."""
    observed = {
        severity: count
        for severity, count in severity_counts.items()
        if severity in SEVERITY_PRIORITY and severity != "UNKNOWN"
        and count > 0
    }

    if not observed:
        return "UNKNOWN"

    # In a tie, choose the more severe category.
    return max(
        observed,
        key=lambda s: (observed[s], SEVERITY_PRIORITY[s]),
    )


def build_batch_payload(
    source_video,
    total_frames,
    total_detections,
    hazard_records,
):
    """Convert existing hazard records into the backend contract."""

    hazards = []

    for record in hazard_records:
        severity_counts = record.get("severity_counts", {})

        hazard = {
            "tracker_id": record["track_id"],
            "hazard_type": record["class_name"],
            "detection_confidence": record["average_confidence"],
            "severity": get_final_severity(severity_counts),
            "dominant_severity": get_dominant_severity(severity_counts),
            "severity_observations": severity_counts,
            "first_detected_frame": record["first_seen_frame"],
            "last_detected_frame": record["last_seen_frame"],
            "latitude": record.get("latitude"),
            "longitude": record.get("longitude"),
            "location_source": record.get(
                "location_source", "unavailable"
            ),
        }

        hazards.append(hazard)

    return {
        "source_video": source_video,
        "processing_metadata": {
            "total_frames": total_frames,
            "total_detections": total_detections,
            "unique_hazards": len(hazards),
        },
        "hazards": hazards,
    }


def export_batch(
    input_path,
    output_path,
    source_video,
    total_frames,
    total_detections,
):
    """Read existing hazard JSON and export backend batch payload."""

    with open(input_path, "r", encoding="utf-8") as file:
        records = json.load(file)

    payload = build_batch_payload(
        source_video=source_video,
        total_frames=total_frames,
        total_detections=total_detections,
        hazard_records=records,
    )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=4)

    return payload
