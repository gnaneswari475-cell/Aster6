
from pathlib import Path

import cv2
from ultralytics import YOLO

PROJECT_ROOT = Path(__file__).resolve().parent

POTHOLE_MODEL_PATH = (
    PROJECT_ROOT / "runs" / "detect" / "train" / "weights" / "best.pt"
)

CONFIDENCE_THRESHOLD = 0.5
FRAME_SAMPLE_INTERVAL = 1


def process_video(video_path: str) -> dict:
    """
    Run pothole detection and tracking on an uploaded video.

    GPS remains unavailable until the separate GPS integration milestone.
    Severity remains UNKNOWN until a validated severity model/rule is added.
    """

    video_path = Path(video_path)

    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    if not POTHOLE_MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Pothole model not found: {POTHOLE_MODEL_PATH}"
        )

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise ValueError("OpenCV could not open the uploaded video.")

    reported_frame_count = int(
        capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    )
    capture.release()

    model = YOLO(str(POTHOLE_MODEL_PATH))

    tracked_hazards = {}
    total_detections = 0
    processed_frames = 0

    results = model.track(
        source=str(video_path),
        tracker="bytetrack.yaml",
        persist=True,
        conf=CONFIDENCE_THRESHOLD,
        stream=True,
        verbose=False
    )

    for frame_index, result in enumerate(results):
        if frame_index % FRAME_SAMPLE_INTERVAL != 0:
            continue

        processed_frames += 1
        boxes = result.boxes

        if boxes is None or boxes.id is None:
            continue

        for box in boxes:
            confidence = float(box.conf[0].item())
            tracker_id = int(box.id[0].item())

            if confidence < CONFIDENCE_THRESHOLD:
                continue

            total_detections += 1

            if tracker_id not in tracked_hazards:
                tracked_hazards[tracker_id] = {
                    "tracker_id": tracker_id,
                    "hazard_type": "pothole",
                    "detection_confidence": confidence,
                    "severity": "UNKNOWN",
                    "dominant_severity": "UNKNOWN",
                    "severity_observations": {
                        "LOW": 0,
                        "MEDIUM": 0,
                        "HIGH": 0,
                        "UNKNOWN": 1
                    },
                    "first_detected_frame": frame_index,
                    "last_detected_frame": frame_index,
                    "latitude": None,
                    "longitude": None,
                    "location_source": "unavailable"
                }
            else:
                hazard = tracked_hazards[tracker_id]
                hazard["last_detected_frame"] = frame_index
                hazard["detection_confidence"] = max(
                    hazard["detection_confidence"],
                    confidence
                )
                hazard["severity_observations"]["UNKNOWN"] += 1

    hazards = list(tracked_hazards.values())

    # Use the actual decoded frame count where available.
    total_frames = max(processed_frames, reported_frame_count)

    return {
        "total_frames": total_frames,
        "total_detections": total_detections,
        "unique_hazards": len(hazards),
        "hazards": hazards
    }
