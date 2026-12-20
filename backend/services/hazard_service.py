import json

from datetime import datetime, timezone
from backend.database import get_db


def create_hazard(hazard):
    if (hazard.latitude is None) != (hazard.longitude is None):
        raise ValueError("Latitude and longitude must both be provided or both be absent.")

    if hazard.location_source == "unavailable":
        if hazard.latitude is not None:
            raise ValueError("Unavailable location source cannot contain coordinates.")

    if hazard.location_source in ("gps_track", "simulated"):
        if hazard.latitude is None or hazard.longitude is None:
            raise ValueError("This location source requires latitude and longitude.")

    if hazard.location_source == "simulated" and hazard.gps_accuracy_m is not None:
        raise ValueError("Simulated coordinates must not claim GPS accuracy.")

    with get_db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO hazards (
                hazard_type, detection_confidence, severity,
                risk_score, risk_category, latitude, longitude,
                location_source, gps_accuracy_m,
                video_timestamp_seconds, explanation, detected_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                hazard.hazard_type,
                hazard.detection_confidence,
                hazard.severity,
                hazard.risk_score,
                hazard.risk_category,
                hazard.latitude,
                hazard.longitude,
                hazard.location_source,
                hazard.gps_accuracy_m,
                hazard.video_timestamp_seconds,
                json.dumps(hazard.explanation),
                hazard.detected_at.isoformat()
            )
        )

        hazard_id = cursor.lastrowid

    return get_hazard_by_id(hazard_id)


def get_hazard_by_id(hazard_id):
    with get_db() as connection:
        row = connection.execute(
            "SELECT * FROM hazards WHERE id = ?",
            (hazard_id,)
        ).fetchone()

    return dict(row) if row else None


def list_hazards(severity=None, hazard_type=None):
    query = "SELECT * FROM hazards WHERE 1=1"
    parameters = []

    if severity:
        query += " AND severity = ?"
        parameters.append(severity.upper())

    if hazard_type:
        query += " AND hazard_type = ?"
        parameters.append(hazard_type)

    query += " ORDER BY detected_at DESC"

    with get_db() as connection:
        rows = connection.execute(query, parameters).fetchall()

    results = []

    for row in rows:
        item = dict(row)
        item["explanation"] = json.loads(item["explanation"] or "[]")
        results.append(item)

    return results



def create_ai_batch(payload):
    metadata = payload.processing_metadata
    hazards = payload.hazards

    # Validate batch metadata.
    if metadata.unique_hazards != len(hazards):
        raise ValueError(
            "unique_hazards must match the number of hazard records."
        )

    # Validate tracker IDs and individual records.
    tracker_ids = set()

    for hazard in hazards:
        if hazard.tracker_id in tracker_ids:
            raise ValueError(
                f"Duplicate tracker_id: {hazard.tracker_id}"
            )

        tracker_ids.add(hazard.tracker_id)

        if hazard.first_detected_frame > hazard.last_detected_frame:
            raise ValueError(
                f"Invalid frame range for tracker_id {hazard.tracker_id}."
            )

        if hazard.last_detected_frame >= metadata.total_frames:
            raise ValueError(
                f"Frame number exceeds total frames for tracker_id "
                f"{hazard.tracker_id}."
            )

        if (hazard.latitude is None) != (hazard.longitude is None):
            raise ValueError(
                f"Latitude and longitude must both be provided or absent "
                f"for tracker_id {hazard.tracker_id}."
            )

        if hazard.location_source == "unavailable":
            if hazard.latitude is not None:
                raise ValueError(
                    "Unavailable location source cannot contain coordinates."
                )
        elif hazard.latitude is None:
            raise ValueError(
                "A specified location source requires coordinates."
            )

    # Insert the batch and all its records in one transaction.
    with get_db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO ai_processing_batches (
                source_video,
                total_frames,
                total_detections,
                unique_hazards,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                payload.source_video,
                metadata.total_frames,
                metadata.total_detections,
                metadata.unique_hazards,
                datetime.now(timezone.utc).isoformat()
            )
        )

        batch_id = cursor.lastrowid

        for hazard in hazards:
            connection.execute(
                """
                INSERT INTO ai_hazard_records (
                    batch_id,
                    tracker_id,
                    hazard_type,
                    detection_confidence,
                    severity,
                    dominant_severity,
                    severity_observations,
                    first_detected_frame,
                    last_detected_frame,
                    latitude,
                    longitude,
                    location_source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    hazard.tracker_id,
                    hazard.hazard_type,
                    hazard.detection_confidence,
                    hazard.severity,
                    hazard.dominant_severity,
                    json.dumps(
                        hazard.severity_observations.model_dump()
                        if hasattr(hazard.severity_observations, "model_dump")
                        else hazard.severity_observations.dict()
                    ),
                    hazard.first_detected_frame,
                    hazard.last_detected_frame,
                    hazard.latitude,
                    hazard.longitude,
                    hazard.location_source
                )
            )

    return {
        "batch_id": batch_id,
        "source_video": payload.source_video,
        "total_frames": metadata.total_frames,
        "total_detections": metadata.total_detections,
        "unique_hazards": metadata.unique_hazards,
        "message": "AI hazard batch imported successfully."
    }


def get_ai_batch(batch_id):
    with get_db() as connection:
        batch = connection.execute(
            """
            SELECT * FROM ai_processing_batches
            WHERE id = ?
            """,
            (batch_id,)
        ).fetchone()

        if batch is None:
            return None

        rows = connection.execute(
            """
            SELECT * FROM ai_hazard_records
            WHERE batch_id = ?
            ORDER BY tracker_id
            """,
            (batch_id,)
        ).fetchall()

    hazards = []

    for row in rows:
        hazard = dict(row)
        hazard["severity_observations"] = json.loads(
            hazard["severity_observations"]
        )
        hazards.append(hazard)

    return {
        "batch": dict(batch),
        "count": len(hazards),
        "hazards": hazards
    }
