from ultralytics import YOLO
import sqlite3
import math
from datetime import datetime
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

POTHOLE_MODEL_PATH = os.path.join(
    BASE_DIR,
    "runs",
    "detect",
    "train",
    "weights",
    "best.pt"
)

VEHICLE_MODEL_PATH = os.path.join(
    BASE_DIR,
    "yolo11n.pt"
)

DB_PATH = os.path.join(
    BASE_DIR,
    "potholes.db"
)

CONFIDENCE_THRESHOLD = 0.5
DUPLICATE_DISTANCE_METERS = 15

BASE_LATITUDE = 13.1986
BASE_LONGITUDE = 77.7066

VEHICLE_CLASSES = {
    2: "Car",
    3: "Motorcycle",
    5: "Bus",
    7: "Truck"
}

def distance_meters(lat1, lon1, lat2, lon2):
    R = 6371000

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return R * c

def get_traffic_level(vehicle_count):
    if vehicle_count >= 12:
        return "HIGH"
    elif vehicle_count >= 6:
        return "MEDIUM"
    else:
        return "LOW"

def process_video(video_path):
    print("AI PROCESSING STARTED")
    print("Video:", video_path)

    pothole_model = YOLO(POTHOLE_MODEL_PATH)
    vehicle_model = YOLO(VEHICLE_MODEL_PATH)

    pothole_results = pothole_model.track(
        source=video_path,
        tracker="bytetrack.yaml",
        persist=True,
        conf=CONFIDENCE_THRESHOLD,
        stream=True,
        verbose=False
    )

    vehicle_results = vehicle_model.track(
        source=video_path,
        tracker="bytetrack.yaml",
        persist=True,
        conf=0.4,
        stream=True,
        verbose=False,
        classes=list(VEHICLE_CLASSES.keys())
    )

    detected_potholes = []
    track_locations = {}

    unique_vehicle_ids = set()
    max_vehicles_in_frame = 0
    vehicle_counts = {
        "Car": 0,
        "Motorcycle": 0,
        "Bus": 0,
        "Truck": 0
    }

    frame_number = 0

    for pothole_result, vehicle_result in zip(
        pothole_results,
        vehicle_results
    ):
        frame_number += 1

        if frame_number % 5 != 0:
            continue

        if (
            pothole_result.boxes is not None
            and pothole_result.boxes.id is not None
        ):

            for box in pothole_result.boxes:
                track_id = int(box.id[0])
                confidence = float(box.conf[0])

                if confidence < CONFIDENCE_THRESHOLD:
                    continue

                x1, y1, x2, y2 = box.xyxy[0].tolist()

                center_x = (x1 + x2) / 2
                center_y = (y1 + y2) / 2

                latitude = (
                    BASE_LATITUDE
                    + (frame_number * 0.000001)
                    + (center_y / pothole_result.orig_shape[0]) * 0.0001
                )

                longitude = (
                    BASE_LONGITUDE
                    + (center_x / pothole_result.orig_shape[1]) * 0.0001
                )

                if track_id in track_locations:
                    old_latitude, old_longitude = track_locations[track_id]

                    distance = distance_meters(
                        latitude,
                        longitude,
                        old_latitude,
                        old_longitude
                    )

                    if distance < DUPLICATE_DISTANCE_METERS:
                        continue

                duplicate = False

                for pothole in detected_potholes:
                    distance = distance_meters(
                        latitude,
                        longitude,
                        pothole["latitude"],
                        pothole["longitude"]
                    )

                    if distance < DUPLICATE_DISTANCE_METERS:
                        duplicate = True

                        if confidence > pothole["confidence"]:
                            pothole["confidence"] = confidence
                            pothole["latitude"] = latitude
                            pothole["longitude"] = longitude

                        break

                track_locations[track_id] = (
                    latitude,
                    longitude
                )

                if duplicate:
                    continue

                detected_potholes.append({
                    "confidence": confidence,
                    "latitude": latitude,
                    "longitude": longitude
                })

        current_vehicle_ids = set()

        if (
            vehicle_result.boxes is not None
            and vehicle_result.boxes.id is not None
        ):

            for box in vehicle_result.boxes:

                track_id = int(box.id[0])

                class_id = int(box.cls[0])

                vehicle_name = VEHICLE_CLASSES.get(
                    class_id
                )

                if vehicle_name is None:
                    continue

                current_vehicle_ids.add(track_id)

                unique_vehicle_ids.add(track_id)

                vehicle_counts[vehicle_name] += 1

        max_vehicles_in_frame = max(
            max_vehicles_in_frame,
            len(current_vehicle_ids)
        )

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    for pothole in detected_potholes:
        cursor.execute(
            """
            INSERT INTO potholes
            (confidence, latitude, longitude, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            (
                pothole["confidence"],
                pothole["latitude"],
                pothole["longitude"],
                datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
            )
        )

    total_vehicles = len(unique_vehicle_ids)

    traffic_level = get_traffic_level(
        max_vehicles_in_frame
    )

    cursor.execute(
        """
        INSERT INTO traffic_stats
        (
            total_vehicles,
            peak_vehicles,
            cars,
            motorcycles,
            buses,
            trucks,
            traffic_level,
            frames_processed,
            timestamp
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            total_vehicles,
            max_vehicles_in_frame,
            vehicle_counts["Car"],
            vehicle_counts["Motorcycle"],
            vehicle_counts["Bus"],
            vehicle_counts["Truck"],
            traffic_level,
            frame_number,
            datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        )
    )

    conn.commit()
    conn.close()

    print("AI PROCESSING COMPLETED")
    print("Frames processed:", frame_number)
    print(
        "Unique potholes detected:",
        len(detected_potholes)
    )
    print(
        "Unique vehicles detected:",
        total_vehicles
    )
    print(
        "Peak vehicles in frame:",
        max_vehicles_in_frame
    )
    print(
        "Traffic level:",
        traffic_level
    )

    return {
        "total_detections": len(detected_potholes),
        "total_vehicles": total_vehicles,
        "peak_vehicles": max_vehicles_in_frame,
        "traffic_level": traffic_level
    }