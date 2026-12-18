from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile

from backend.config import (
    UPLOAD_DIR,
    MAX_UPLOAD_BYTES,
    ALLOWED_VIDEO_EXTENSIONS
)
from backend.database import get_db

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
    saved_successfully = False

    try:
        header = await file.read(16)

        if len(header) < 12 or not is_valid_video_signature(extension, header):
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
                VALUES (?, ?, 0, 0, ?)
                """,
                (unique_name, "QUEUED", created_at)
            )

            session_id = cursor.lastrowid

        return {
            "message": "Video uploaded successfully.",
            "session_id": session_id,
            "filename": unique_name,
            "original_filename": Path(original_name).name,
            "file_size_bytes": total_bytes,
            "status": "QUEUED",
            "processing_started": False,
            "note": "Upload is stored. AI processing will be connected in a later integration milestone."
        }

    except HTTPException:
        raise

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to store the uploaded video."
        )

    finally:
        await file.close()

        if temporary_path.exists():
            temporary_path.unlink(missing_ok=True)

        if saved_successfully:
            # If session creation failed, remove the orphaned video.
            if "session_id" not in locals():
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
