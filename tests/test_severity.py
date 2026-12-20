
from ai.severity import estimate_severity


def test_low_severity():
    result = estimate_severity(0.005)
    assert result["severity"] == "LOW"


def test_medium_severity():
    result = estimate_severity(0.03)
    assert result["severity"] == "MEDIUM"


def test_high_severity():
    result = estimate_severity(0.08)
    assert result["severity"] == "HIGH"


def test_missing_area():
    result = estimate_severity(None)
    assert result["severity"] == "UNKNOWN"
    assert result["severity_score"] is None


def test_invalid_area():
    try:
        estimate_severity(1.5)
    except ValueError:
        return
    assert False, "Expected ValueError"


def test_invalid_aspect_ratio():
    try:
        estimate_severity(0.03, 0)
    except ValueError:
        return
    assert False, "Expected ValueError"
