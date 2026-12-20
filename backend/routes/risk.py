from fastapi import APIRouter

from backend.database import get_db

router = APIRouter(tags=["Road Risk"])


@router.get("/risk-map")
def risk_map():
    with get_db() as connection:
        rows = connection.execute(
            """
            SELECT id, hazard_type, severity, risk_score,
                   risk_category, latitude, longitude,
                   location_source, gps_accuracy_m, detected_at
            FROM hazards
            WHERE latitude IS NOT NULL
              AND longitude IS NOT NULL
            ORDER BY risk_score DESC
            """
        ).fetchall()

    return {
        "count": len(rows),
        "locations": [dict(row) for row in rows]
    }
