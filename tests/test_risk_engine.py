import pytest

from ai.risk_engine import calculate_risk


def test_all_zero_inputs():
    result = calculate_risk(0, 0, 0, 0, 0)
    assert result["risk_score"] == 0
    assert result["risk_category"] == "LOW"
    assert result["data_completeness"] == 100


def test_all_high_inputs():
    result = calculate_risk(100, 100, 100, 100, 100)
    assert result["risk_score"] == 100
    assert result["risk_category"] == "HIGH"


def test_medium_risk():
    result = calculate_risk(50, 50, 50, 50, 50)
    assert result["risk_score"] == 50
    assert result["risk_category"] == "MEDIUM"


def test_missing_inputs_are_excluded():
    result = calculate_risk(
        severity_score=80,
        hazard_frequency=None,
        traffic_density=60,
        pedestrian_activity=None,
        poor_visibility=None,
    )
    assert result["risk_score"] == 73
    assert result["data_completeness"] == 55


def test_no_available_data():
    result = calculate_risk()
    assert result["risk_score"] is None
    assert result["risk_category"] == "UNKNOWN"
    assert result["data_completeness"] == 0


def test_invalid_value():
    with pytest.raises(ValueError):
        calculate_risk(severity_score=120)


def test_invalid_type():
    with pytest.raises(TypeError):
        calculate_risk(severity_score="HIGH")


def test_explanation_and_action():
    result = calculate_risk(90, 80, 70, 60, 50)
    assert "severity" in result["explanation"]
    assert result["recommended_action"] != ""
