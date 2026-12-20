
from ai.severity import estimate_severity


def parse_yolo_result(result):
    """
    Convert an Ultralytics YOLO result into structured detections.
    Supports detection and tracking results.
    """

    if result.orig_shape is None:
        raise ValueError("Original frame dimensions are unavailable.")

    frame_height, frame_width = result.orig_shape

    if frame_height <= 0 or frame_width <= 0:
        raise ValueError("Invalid frame dimensions.")

    detections = []
    boxes = result.boxes

    if boxes is None or len(boxes) == 0:
        return detections

    names = result.names

    coordinates = boxes.xyxy.cpu().tolist()
    confidences = boxes.conf.cpu().tolist()
    class_ids = boxes.cls.cpu().tolist()

    track_ids = None
    if boxes.id is not None:
        track_ids = boxes.id.cpu().tolist()

    frame_area = frame_width * frame_height

    for index, box in enumerate(coordinates):
        x1, y1, x2, y2 = box

        box_width = max(0, x2 - x1)
        box_height = max(0, y2 - y1)

        relative_area = (box_width * box_height) / frame_area

        class_id = int(class_ids[index])

        if isinstance(names, dict):
            class_name = names.get(class_id, str(class_id))
        else:
            class_name = names[class_id]

        confidence = float(confidences[index])

        track_id = None
        if track_ids is not None:
            track_id = int(track_ids[index])

        detection = {
            "class_id": class_id,
            "class_name": class_name,
            "confidence": round(confidence, 4),
            "bbox": {
                "x1": round(float(x1), 2),
                "y1": round(float(y1), 2),
                "x2": round(float(x2), 2),
                "y2": round(float(y2), 2),
            },
            "relative_area": round(relative_area, 6),
            "track_id": track_id,
        }

        if class_name.lower() == "pothole":
            detection["severity"] = estimate_severity(relative_area)

        detections.append(detection)

    return detections


def run_detection(model, source, confidence=0.25, classes=None):
    """
    Run YOLO prediction and return structured detections.
    """

    if not 0 < confidence <= 1:
        raise ValueError("Confidence must be greater than 0 and at most 1.")

    results = model.predict(
        source=source,
        conf=confidence,
        classes=classes,
        verbose=False,
    )

    all_detections = []

    for result in results:
        all_detections.extend(parse_yolo_result(result))

    return all_detections

def track_video(model, source, confidence=0.25, classes=None):
    """
    Track objects across video frames using YOLO and ByteTrack.

    Yields one dictionary per processed frame.
    Each detection may contain a tracking ID.
    """

    if not 0 < confidence <= 1:
        raise ValueError("Confidence must be greater than 0 and at most 1.")

    results = model.track(
        source=source,
        conf=confidence,
        classes=classes,
        tracker="bytetrack.yaml",
        persist=True,
        stream=True,
        verbose=False,
    )

    for frame_index, result in enumerate(results):
        yield {
            "frame_index": frame_index,
            "detections": parse_yolo_result(result),
        }
