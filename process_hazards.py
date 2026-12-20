
import json
import os

from ultralytics import YOLO

from ai.detector import track_video
from ai.hazard_tracker import HazardTracker


MODEL_PATH = "best.pt"
VIDEO_PATH = "pothole.mp4"
OUTPUT_PATH = "runs/detect/pothole_hazard_records.json"


def main():
    print("Loading custom pothole model...")
    model = YOLO(MODEL_PATH)

    tracker = HazardTracker()

    frames_processed = 0
    total_detections = 0

    print("Starting pothole detection and hazard aggregation...")

    for item in track_video(
        model,
        VIDEO_PATH,
        confidence=0.25,
    ):
        frame_index = item["frame_index"]
        detections = item["detections"]

        tracker.update(frame_index, detections)

        frames_processed += 1
        total_detections += len(detections)

        if frames_processed % 100 == 0:
            print(f"Processed {frames_processed} frames...")

    hazards = tracker.get_hazards()

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:
        json.dump(hazards, file, indent=4)

    print("\n========== HAZARD SUMMARY ==========")
    print("Frames processed:", frames_processed)
    print("Detection instances:", total_detections)
    print("Unique tracked hazards:", len(hazards))
    print("JSON output:", OUTPUT_PATH)
    print("====================================")


if __name__ == "__main__":
    main()
