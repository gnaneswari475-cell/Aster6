
from collections import defaultdict


class HazardTracker:
    """
    Groups frame-level pothole detections into
    unique tracked hazard records.
    """

    def __init__(self):
        self.hazards = defaultdict(lambda: {
            "track_id": None,
            "class_name": "pothole",
            "detection_count": 0,
            "confidence_sum": 0.0,
            "average_confidence": 0.0,
            "severity_counts": {
                "LOW": 0,
                "MEDIUM": 0,
                "HIGH": 0,
                "UNKNOWN": 0,
            },
            "first_seen_frame": None,
            "last_seen_frame": None,
            "latitude": None,
            "longitude": None,
            "location_source": "unavailable",
        })

    def update(self, frame_index, detections):
        for detection in detections:

            track_id = detection.get("track_id")

            # Cannot reliably group detections without a track ID.
            if track_id is None:
                continue

            if detection.get("class_name") != "pothole":
                continue

            hazard = self.hazards[track_id]

            hazard["track_id"] = track_id
            hazard["detection_count"] += 1

            confidence = float(detection.get("confidence", 0.0))
            hazard["confidence_sum"] += confidence

            hazard["average_confidence"] = round(
                hazard["confidence_sum"]
                / hazard["detection_count"],
                4,
            )

            severity_data = detection.get("severity") or {}
            severity = severity_data.get("severity", "UNKNOWN")

            if severity not in hazard["severity_counts"]:
                severity = "UNKNOWN"

            hazard["severity_counts"][severity] += 1

            if hazard["first_seen_frame"] is None:
                hazard["first_seen_frame"] = frame_index

            hazard["last_seen_frame"] = frame_index

    def get_hazards(self):
        return [
            {
                key: value
                for key, value in hazard.items()
                if key != "confidence_sum"
            }
            for hazard in self.hazards.values()
        ]
