import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import get_db
from backend.config import UPLOAD_DIR


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_valid_video_upload(client):
    # Minimal MP4-style file signature for upload validation testing.
    fake_video = (
        b"\x00\x00\x00\x18"
        b"ftyp"
        b"isom"
        b"\x00\x00\x02\x00"
        b"isom"
    )

    session_id = None
    stored_filename = None

    try:
        response = client.post(
            "/upload-video",
            files={
                "file": (
                    "test-road.mp4",
                    fake_video,
                    "video/mp4"
                )
            }
        )

        assert response.status_code == 201

        result = response.json()
        session_id = result["session_id"]
        stored_filename = result["filename"]

        assert result["status"] == "QUEUED"
        assert result["processing_started"] is False
        assert (UPLOAD_DIR / stored_filename).exists()

        status_response = client.get(
            f"/processing-status/{session_id}"
        )

        assert status_response.status_code == 200
        assert status_response.json()["status"] == "QUEUED"

    finally:
        if session_id is not None:
            with get_db() as connection:
                connection.execute(
                    "DELETE FROM processing_sessions WHERE id = ?",
                    (session_id,)
                )

        if stored_filename:
            (UPLOAD_DIR / stored_filename).unlink(missing_ok=True)


def test_unsupported_video_extension(client):
    response = client.post(
        "/upload-video",
        files={
            "file": (
                "document.txt",
                b"not a video",
                "text/plain"
            )
        }
    )

    assert response.status_code == 415


def test_invalid_video_signature(client):
    response = client.post(
        "/upload-video",
        files={
            "file": (
                "fake.mp4",
                b"this is not a video file",
                "video/mp4"
            )
        }
    )

    assert response.status_code == 415


def test_missing_processing_session(client):
    response = client.get("/processing-status/999999999")

    assert response.status_code == 404


def test_latest_processing_status(client):
    response = client.get("/processing-status")

    assert response.status_code == 200
    assert "status" in response.json()
