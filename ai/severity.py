
from typing import Optional


def estimate_severity(
    relative_area: Optional[float],
    aspect_ratio: Optional[float] = None
) -> dict:
    """
    Estimate pothole severity from visual measurements.

    relative_area: pothole bounding-box area / frame area.
    aspect_ratio: bounding-box width / height.

    This is a provisional visual estimate, not a
    physically measured pothole depth or validated severity.
    """

    if relative_area is None:
        return {
            "severity": "UNKNOWN",
            "severity_score": None,
            "reason": "Pothole area measurement is unavailable."
        }

    if not isinstance(relative_area, (int, float)):
        raise TypeError("relative_area must be a number or None.")

    if not 0 <= relative_area <= 1:
        raise ValueError("relative_area must be between 0 and 1.")

    if aspect_ratio is not None:
        if not isinstance(aspect_ratio, (int, float)):
            raise TypeError("aspect_ratio must be a number or None.")
        if aspect_ratio <= 0:
            raise ValueError("aspect_ratio must be greater than 0.")

    # Provisional thresholds; calibrate using labelled pothole data.
    if relative_area < 0.01:
        severity = "LOW"
        score = 20
    elif relative_area < 0.05:
        severity = "MEDIUM"
        score = 55
    else:
        severity = "HIGH"
        score = 85

    return {
        "severity": severity,
        "severity_score": score,
        "reason": (
            f"Estimated from pothole bounding-box area "
            f"({relative_area:.4f} of frame)."
        )
    }
