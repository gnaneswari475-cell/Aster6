from fastapi import APIRouter

from backend.database import get_db

router = APIRouter(tags=["Video Processing"])


@router.get("/processing-status")
def processing_status():
    with get_db() as connection:
        row = connection.execute(
            """
            SELECT * FROM processing_sessions
            ORDER BY id DESC LIMIT 1
            """
        ).fetchone()

    if row is None:
        return {
            "status": "IDLE",
            "message": "No video processing session has been created yet."
        }

    return dict(row)
