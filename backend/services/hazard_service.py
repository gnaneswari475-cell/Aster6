import json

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
