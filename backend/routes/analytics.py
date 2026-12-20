from fastapi import APIRouter

from backend.database import get_db

router = APIRouter(tags=["Analytics"])


@router.get("/analytics/summary")
def analytics_summary():
    with get_db() as connection:
        total = connection.execute(
            "SELECT COUNT(*) FROM hazards"
        ).fetchone()[0]

        severity_rows = connection.execute(
            """
            SELECT severity, COUNT(*) AS total
            FROM hazards
            GROUP BY severity
            """
        ).fetchall()

        vehicle_count = connection.execute(
            "SELECT COUNT(*) FROM traffic_events"
        ).fetchone()[0]

        pedestrian_count = connection.execute(
            "SELECT COUNT(*) FROM pedestrian_events"
        ).fetchone()[0]

        high_risk_segments = connection.execute(
            """
            SELECT COUNT(*) FROM road_segments
            WHERE risk_category = 'HIGH'
            """
        ).fetchone()[0]

    severity_counts = {
        "LOW": 0,
        "MEDIUM": 0,
        "HIGH": 0
    }

    for row in severity_rows:
        severity_counts[row["severity"]] = row["total"]

    return {
        "data_available": total > 0,
        "total_hazards": total,
        "low_severity": severity_counts["LOW"],
        "medium_severity": severity_counts["MEDIUM"],
        "high_severity": severity_counts["HIGH"],
        "high_risk_road_segments": high_risk_segments,
        "vehicles_detected": vehicle_count,
        "pedestrians_detected": pedestrian_count
    }


@router.get("/traffic-status")
def traffic_status():
    with get_db() as connection:
        total = connection.execute(
            "SELECT COUNT(*) FROM traffic_events"
        ).fetchone()[0]

    if total >= 15:
        density = "HIGH"
    elif total >= 7:
        density = "MEDIUM"
    else:
        density = "LOW"

    return {
        "data_available": total > 0,
        "vehicles_detected": total,
        "traffic_density": density,
        "note": "Density is based on stored event count, not a live traffic measurement."
    }
