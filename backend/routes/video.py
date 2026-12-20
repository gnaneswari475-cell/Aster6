
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.config import (
    UPLOAD_DIR,
    MAX_UPLOAD_BYTES,
    ALLOWED_VIDEO_EXTENSIONS
)
from backend.database import get_db
from backend.schemas import (
    AIBatchCreate,
    AIProcessingMetadata,
    AIHazardRecord
)
from backend.services.hazard_service import create_ai_batch
from video_processor import process_video

router = APIRouter(tags=["Video Processing"])

CHUNK_SIZE = 1024 * 1024


def is_valid_video_signature(extension: str, header: bytes) -> bool:
    if extension in (".mp4", ".mov"):
        return len(header) >= 8 and header[4:8] == b"ftyp"

    if extension == ".avi":
        return (
            len(header) >= 12
            and header[:4] == b"RIFF"
            and header[8:12] == b"AVI "
        )

    if extension == ".mkv":
        return header.startswith(bytes.fromhex("1A45DFA3"))

    return False


def update_session(
    session_id: int,
    status: str,
    frames_processed: int = 0,
    detection_count: int = 0,
    error_message: str | None = None
):
    completed_at = (
        datetime.now(timezone.utc).isoformat()
        if status in ("COMPLETED", "FAILED")
        else None
    )

    with get_db() as connection:
        connection.execute(
            """
            UPDATE processing_sessions
            SET status = ?,
                frames_processed = ?,
                detection_count = ?,
                error_message = ?,
                completed_at = ?
            WHERE id = ?
            """,
            (
                status,
                frames_processed,
                detection_count,
                error_message,
                completed_at,
                session_id
            )
        )


def get_session(session_id: int):
    with get_db() as connection:
        row = connection.execute(
            """
            SELECT id, filename, status, frames_processed,
                   detection_count, error_message,
                   created_at, completed_at
            FROM processing_sessions
            WHERE id = ?
            """,
            (session_id,)
        ).fetchone()

    return dict(row) if row else None


@router.post("/upload-video", status_code=201)
async def upload_video(file: UploadFile = File(...)):
    original_name = file.filename or ""
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_VIDEO_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Unsupported video extension. Use MP4, MOV, AVI or MKV."
        )

    unique_name = f"{uuid4().hex}{extension}"
    final_path = UPLOAD_DIR / unique_name
    temporary_path = UPLOAD_DIR / f".{uuid4().hex}.part"

    total_bytes = 0
    session_id = None
    saved_successfully = False

    try:
        header = await file.read(16)

        if len(header) < 12 or not is_valid_video_signature(
            extension, header
        ):
            raise HTTPException(
                status_code=415,
                detail="The uploaded file does not have a valid video signature."
            )

        total_bytes = len(header)

        if total_bytes > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="Video exceeds the 200 MB upload limit."
            )

        with temporary_path.open("wb") as output:
            output.write(header)

            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Video exceeds the 200 MB upload limit."
                    )

                output.write(chunk)

        temporary_path.replace(final_path)
        saved_successfully = True

        created_at = datetime.now(timezone.utc).isoformat()

        with get_db() as connection:
            cursor = connection.execute(
                """
                INSERT INTO processing_sessions (
                    filename,
                    status,
                    frames_processed,
                    detection_count,
                    created_at
                )
                VALUES (?, 'PROCESSING', 0, 0, ?)
                """,
                (unique_name, created_at)
            )
            session_id = cursor.lastrowid

        # Run CPU-heavy inference outside the async event loop.
        result = await run_in_threadpool(
            process_video,
            str(final_path)
        )

        batch_result = None

        if result["hazards"]:
            batch_payload = AIBatchCreate(
                source_video=Path(original_name).name,
                processing_metadata=AIProcessingMetadata(
                    total_frames=result["total_frames"],
                    total_detections=result["total_detections"],
                    unique_hazards=result["unique_hazards"]
                ),
                hazards=[
                    AIHazardRecord(**hazard)
                    for hazard in result["hazards"]
                ]
            )

            batch_result = create_ai_batch(batch_payload)

        update_session(
            session_id=session_id,
            status="COMPLETED",
            frames_processed=result["total_frames"],
            detection_count=result["total_detections"]
        )

        return {
            "message": "Video processing completed.",
            "session_id": session_id,
            "filename": unique_name,
            "original_filename": Path(original_name).name,
            "file_size_bytes": total_bytes,
            "status": "COMPLETED",
            "processing_started": True,
            "processing": result,
            "batch": batch_result,
            "note": (
                "GPS is unavailable. Hazard severity is unclassified "
                "until a validated severity method is integrated."
            )
        }

    except HTTPException:
        raise

    except Exception as error:
        if session_id is not None:
            update_session(
                session_id=session_id,
                status="FAILED",
                error_message=str(error)[:1000]
            )

        raise HTTPException(
            status_code=500,
            detail=f"Video processing failed: {str(error)}"
        )

    finally:
        await file.close()

        if temporary_path.exists():
            temporary_path.unlink(missing_ok=True)

        if saved_successfully and session_id is None:
            final_path.unlink(missing_ok=True)


@router.get("/processing-status")
def processing_status():
    with get_db() as connection:
        row = connection.execute(
            """
            SELECT id, filename, status, frames_processed,
                   detection_count, error_message,
                   created_at, completed_at
            FROM processing_sessions
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()

    if row is None:
        return {
            "status": "IDLE",
            "message": "No video processing session has been created yet."
        }

    return dict(row)


@router.get("/processing-status/{session_id}")
def processing_status_by_id(session_id: int):
    session = get_session(session_id)

    if session is None:
        raise HTTPException(
            status_code=404,
            detail="Processing session not found."
        )

    return session
