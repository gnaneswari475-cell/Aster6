import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.database import get_db


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["version"] == "2.0.0"


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["database"] == "connected"


def test_hazard_creation_and_retrieval(client):
    payload = {
        "hazard_type": "pytest_test_pothole",
        "detection_confidence": 0.94,
        "severity": "HIGH",
        "risk_score": 82,
        "risk_category": "HIGH",
        "latitude": 13.1986,
        "longitude": 77.7066,
        "location_source": "simulated",
        "explanation": ["Automated test record"]
    }

    hazard_id = None

    try:
        response = client.post("/hazards", json=payload)

        assert response.status_code == 201

        created = response.json()
        hazard_id = created["id"]

        assert created["hazard_type"] == "pytest_test_pothole"
        assert created["severity"] == "HIGH"

        retrieval = client.get("/hazards")

        assert retrieval.status_code == 200
        assert any(
            item["id"] == hazard_id
            for item in retrieval.json()["hazards"]
        )

        risk_response = client.get("/risk-map")

        assert risk_response.status_code == 200
        assert any(
            item["id"] == hazard_id
            for item in risk_response.json()["locations"]
        )

    finally:
        if hazard_id is not None:
            with get_db() as connection:
                connection.execute(
                    "DELETE FROM hazards WHERE id = ?",
                    (hazard_id,)
                )


def test_invalid_latitude_is_rejected(client):
    payload = {
        "hazard_type": "test",
        "detection_confidence": 0.90,
        "severity": "HIGH",
        "risk_score": 80,
        "risk_category": "HIGH",
        "latitude": 150,
        "longitude": 77.7,
        "location_source": "gps_track"
    }

    response = client.post("/hazards", json=payload)

    assert response.status_code == 422


def test_unavailable_location_cannot_have_coordinates(client):
    payload = {
        "hazard_type": "test",
        "detection_confidence": 0.90,
        "severity": "MEDIUM",
        "risk_score": 50,
        "risk_category": "MEDIUM",
        "latitude": 13.2,
        "longitude": 77.7,
        "location_source": "unavailable"
    }

    response = client.post("/hazards", json=payload)

    assert response.status_code == 422
