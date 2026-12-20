
WEIGHTS = {
    "severity": 0.35,
    "hazard_frequency": 0.20,
    "traffic_density": 0.20,
    "pedestrian_activity": 0.15,
    "poor_visibility": 0.10,
}


def calculate_risk(
    severity_score=None,
    hazard_frequency=None,
    traffic_density=None,
    pedestrian_activity=None,
    poor_visibility=None,
):
    """
    Calculate an explainable provisional road-risk score.

    Inputs must be between 0 and 100.
    None represents unavailable information.
    """

    values = {
        "severity": severity_score,
        "hazard_frequency": hazard_frequency,
        "traffic_density": traffic_density,
        "pedestrian_activity": pedestrian_activity,
        "poor_visibility": poor_visibility,
    }

    available = {}

    for name, value in values.items():
        if value is None:
            continue

        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must be a number or None.")

        if not 0 <= value <= 100:
            raise ValueError(f"{name} must be between 0 and 100.")

        available[name] = value

    if not available:
        return {
            "risk_score": None,
            "risk_category": "UNKNOWN",
            "data_completeness": 0,
            "explanation": "Insufficient data to calculate road risk.",
            "recommended_action": "Collect road and traffic information."
        }

    available_weight = sum(WEIGHTS[name] for name in available)

    weighted_score = sum(
        available[name] * WEIGHTS[name]
        for name in available
    )

    risk_score = round(weighted_score / available_weight)
    data_completeness = round(available_weight * 100)

    if risk_score < 30:
        category = "LOW"
        action = "Continue routine road monitoring."
    elif risk_score < 60:
        category = "MEDIUM"
        action = "Schedule inspection and consider preventive measures."
    else:
        category = "HIGH"
        action = "Prioritize inspection and appropriate safety measures."

    explanations = [
        f"{name.replace('_', ' ')}: {value}/100"
        for name, value in available.items()
    ]

    return {
        "risk_score": risk_score,
        "risk_category": category,
        "data_completeness": data_completeness,
        "explanation": "; ".join(explanations),
        "recommended_action": action,
    }
