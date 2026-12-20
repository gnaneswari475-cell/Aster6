
from ultralytics import YOLO
import cv2

from ai.detector import track_video


MODEL_PATH = "best.pt"
VIDEO_PATH = "pothole.mp4"
OUTPUT_PATH = "runs/detect/pothole_tracking_output.mp4"

CONFIDENCE = 0.25


def main():
    print("Loading custom pothole model...")
    model = YOLO(MODEL_PATH)

    cap = cv2.VideoCapture(VIDEO_PATH)

    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {VIDEO_PATH}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    cap.release()

    if fps <= 0 or width <= 0 or height <= 0:
        raise RuntimeError("Could not read valid video properties.")

    import os
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)

    writer = cv2.VideoWriter(
        OUTPUT_PATH,
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height),
    )

    if not writer.isOpened():
        raise RuntimeError("Could not create output video.")

    print("Starting YOLO + ByteTrack...")
    print(f"Input: {VIDEO_PATH}")
    print(f"Output: {OUTPUT_PATH}")

    frames_processed = 0
    detections_count = 0
    track_ids = set()

    try:
        for item in track_video(
            model,
            VIDEO_PATH,
            confidence=CONFIDENCE,
        ):
            frame_index = item["frame_index"]

            # Read the corresponding original frame.
            cap = cv2.VideoCapture(VIDEO_PATH)
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            success, frame = cap.read()
            cap.release()

            if not success:
                raise RuntimeError(
                    f"Could not read frame {frame_index}."
                )

            
            for detection in item["detections"]:
                bbox = detection["bbox"]

                x1 = int(bbox["x1"])
                y1 = int(bbox["y1"])
                x2 = int(bbox["x2"])
                y2 = int(bbox["y2"])

                track_id = detection["track_id"]
                confidence = detection["confidence"]

                detections_count += 1

                if track_id is not None:
                    track_ids.add(track_id)

                label = f"Pothole ID:{track_id} {confidence:.2f}"

                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    (0, 255, 0),
                    2,
                )

                cv2.putText(
                    frame,
                    label,
                    (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 255, 0),
                    2,
                )


                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    (0, 255, 0),
                    2,
                )

                cv2.putText(
                    frame,
                    label,
                    (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 255, 0),
                    2,
                )

            writer.write(frame)
            frames_processed += 1

            if frames_processed % 100 == 0:
                print(
                    f"Processed {frames_processed} frames..."
                )

    finally:
        writer.release()

    print("\n========== TRACKING VIDEO SUMMARY ==========")
    print("Frames processed:", frames_processed)
    print("Detection instances:", detections_count)
    print("Unique track IDs:", len(track_ids))
    print("Output video:", OUTPUT_PATH)
    print("============================================")


if __name__ == "__main__":
    main()
