from fastapi import FastAPI, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import sqlite3
import os
import cv2
from ultralytics import YOLO
from datetime import datetime
import threading
import re
from collections import Counter

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploaded_videos")
MODEL_PATH = os.path.join(BASE_DIR, "runs", "detect", "train", "weights", "best.pt")
VEHICLE_MODEL_PATH = os.path.join(BASE_DIR, "yolo11n.pt")
PLATE_MODEL_PATHS = [
    os.path.join(BASE_DIR, "license_plate.pt"),
    os.path.join(BASE_DIR, "Lavanya_NamePlateModel.pt")
]
DB_PATH = os.path.join(BASE_DIR, "potholes.db")

os.makedirs(UPLOAD_DIR, exist_ok=True)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS potholes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        confidence REAL,
        latitude REAL,
        longitude REAL,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS vehicle_plates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plate_text TEXT,
        confidence REAL,
        vehicle_type TEXT,
        latitude REAL,
        longitude REAL,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()
    conn.close()

init_db()

model = YOLO(MODEL_PATH)
vehicle_model = YOLO(VEHICLE_MODEL_PATH)

plate_model = None
plate_model_path = ""

for candidate in PLATE_MODEL_PATHS:
    if os.path.exists(candidate):
        try:
            plate_model = YOLO(candidate)
            plate_model_path = candidate
            print("License plate model loaded:", candidate)
            break
        except Exception as e:
            print("License plate model load error:", e)

processing_lock = threading.Lock()

processing_status = {
    "running": False,
    "status": "idle",
    "filename": "",
    "total_frames": 0,
    "processed_frames": 0,
    "detections": 0,
    "progress": 0,
    "vehicles": 0,
    "cars": 0,
    "motorcycles": 0,
    "buses": 0,
    "trucks": 0,
    "pedestrians": 0,
    "pedestrian_alerts": 0,
    "license_plates": 0,
    "traffic_density": "LOW",
    "message": "Ready",
    "plate_model_available": bool(plate_model)
}

@app.get("/")
def home():
    return {
        "message": "SIH Road Monitoring Backend is running",
        "plate_model_available": bool(plate_model)
    }

def clear_detections():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM potholes")
    cursor.execute("DELETE FROM vehicle_plates")
    conn.commit()
    conn.close()

def reset_vehicle_stats():
    processing_status["vehicles"] = 0
    processing_status["cars"] = 0
    processing_status["motorcycles"] = 0
    processing_status["buses"] = 0
    processing_status["trucks"] = 0
    processing_status["pedestrians"] = 0
    processing_status["pedestrian_alerts"] = 0
    processing_status["license_plates"] = 0
    processing_status["traffic_density"] = "LOW"

def get_density(count):
    if count >= 15:
        return "HIGH"
    if count >= 7:
        return "MEDIUM"
    return "LOW"

def clean_plate_text(text):
    return re.sub(r"[^A-Z0-9]", "", str(text).upper())

def valid_indian_plate(text):
    text = clean_plate_text(text)
    return bool(re.fullmatch(r"[A-Z]{2}\d{1,2}[A-Z]{1,3}\d{4}", text))

def read_plate_text(reader, plate_crop):
    if plate_crop is None or plate_crop.size == 0:
        return "", 0.0

    try:
        results = reader.readtext(
            plate_crop,
            detail=1,
            paragraph=False,
            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        )
    except Exception:
        return "", 0.0

    best_text = ""
    best_confidence = 0.0

    for result in results:
        if len(result) < 2:
            continue

        text = clean_plate_text(result[1])
        confidence = float(result[2]) if len(result) > 2 else 0.0
        confidence = max(0.0, min(1.0, confidence))

        if valid_indian_plate(text) and confidence > best_confidence:
            best_text = text
            best_confidence = confidence

    return best_text, best_confidence

def detect_plate_in_vehicle(reader, vehicle_crop):
    if plate_model is None or vehicle_crop is None or vehicle_crop.size == 0:
        return "", 0.0

    try:
        results = plate_model.predict(
            vehicle_crop,
            conf=0.50,
            verbose=False
        )
    except Exception:
        return "", 0.0

    best_crop = None
    best_detection_confidence = 0.0

    for result in results:
        if result.boxes is None:
            continue

        for box in result.boxes:
            confidence = float(box.conf[0])

            if confidence <= best_detection_confidence:
                continue

            x1, y1, x2, y2 = box.xyxy[0].tolist()
            x1 = max(0, int(x1))
            y1 = max(0, int(y1))
            x2 = min(vehicle_crop.shape[1], int(x2))
            y2 = min(vehicle_crop.shape[0], int(y2))

            if x2 <= x1 or y2 <= y1:
                continue

            crop = vehicle_crop[y1:y2, x1:x2]

            if crop.size == 0:
                continue

            best_crop = crop
            best_detection_confidence = confidence

    if best_crop is None:
        return "", 0.0

    text, ocr_confidence = read_plate_text(reader, best_crop)

    if not text:
        return "", 0.0

    final_confidence = min(
        best_detection_confidence,
        ocr_confidence
    )

    if final_confidence < 0.50:
        return "", 0.0

    return text, final_confidence

def save_plate(plate_text, confidence, vehicle_type, latitude, longitude):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO vehicle_plates
        (plate_text, confidence, vehicle_type, latitude, longitude, timestamp)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            plate_text,
            max(0.0, min(1.0, confidence)),
            vehicle_type,
            latitude,
            longitude,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    )

    conn.commit()
    conn.close()

def process_video(video_path, filename):
    try:
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            processing_status["running"] = False
            processing_status["status"] = "error"
            processing_status["message"] = "Could not open video"
            return

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        processing_status["total_frames"] = total_frames
        processing_status["processed_frames"] = 0
        processing_status["detections"] = 0
        processing_status["progress"] = 0
        processing_status["status"] = "processing"
        processing_status["message"] = "AI is analyzing potholes and traffic"

        reset_vehicle_stats()

        plate_reader = None

        if plate_model is not None:
            try:
                import easyocr
                plate_reader = easyocr.Reader(
                    ["en"],
                    gpu=False,
                    verbose=False
                )
            except Exception:
                plate_reader = None

        frame_count = 0
        unique_potholes = 0
        seen_pothole_ids = set()
        seen_vehicle_ids = set()
        vehicle_classes = {}
        person_ids = set()
        pedestrian_alert_ids = set()
        plate_by_vehicle = {}
        plate_attempts = {}
        plate_votes = {}
        max_current_vehicles = 0

        base_lat = 13.198610
        base_lon = 77.706610

        while True:
            ret, frame = cap.read()

            if not ret:
                break

            frame_count += 1
            processing_status["processed_frames"] = frame_count

            if total_frames > 0:
                processing_status["progress"] = int(
                    frame_count / total_frames * 100
                )

            if frame_count % 5 != 0:
                continue

            pothole_results = model.track(
                frame,
                persist=True,
                tracker="bytetrack.yaml",
                verbose=False
            )

            for result in pothole_results:
                if result.boxes is None or result.boxes.id is None:
                    continue

                track_ids = result.boxes.id.int().cpu().tolist()

                for index, box in enumerate(result.boxes):
                    track_id = track_ids[index]
                    confidence = float(box.conf[0])

                    if confidence < 0.30 or track_id in seen_pothole_ids:
                        continue

                    seen_pothole_ids.add(track_id)

                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    center_x = (x1 + x2) / 2
                    center_y = (y1 + y2) / 2

                    latitude = base_lat + (
                        center_y / frame.shape[0]
                    ) * 0.0005

                    longitude = base_lon + (
                        center_x / frame.shape[1]
                    ) * 0.0005

                    conn = sqlite3.connect(DB_PATH)
                    cursor = conn.cursor()

                    cursor.execute(
                        """
                        INSERT INTO potholes
                        (confidence, latitude, longitude, timestamp)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            confidence,
                            latitude,
                            longitude,
                            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        )
                    )

                    conn.commit()
                    conn.close()

                    unique_potholes += 1
                    processing_status["detections"] = unique_potholes

            vehicle_results = vehicle_model.track(
                frame,
                persist=True,
                tracker="bytetrack.yaml",
                conf=0.45,
                verbose=False
            )

            current_vehicle_ids = set()
            current_persons = []
            vehicle_centers = []

            for result in vehicle_results:
                if result.boxes is None or result.boxes.id is None:
                    continue

                track_ids = result.boxes.id.int().cpu().tolist()
                class_ids = result.boxes.cls.int().cpu().tolist()

                for index, class_id in enumerate(class_ids):
                    track_id = track_ids[index]
                    box = result.boxes[index]
                    x1, y1, x2, y2 = box.xyxy[0].tolist()

                    center_x = (x1 + x2) / 2
                    center_y = (y1 + y2) / 2

                    if class_id == 0:
                        person_ids.add(track_id)
                        current_persons.append(
                            (track_id, center_x, center_y)
                        )
                        continue

                    if class_id not in [2, 3, 5, 7]:
                        continue

                    current_vehicle_ids.add(track_id)
                    vehicle_centers.append((center_x, center_y))

                    if track_id not in seen_vehicle_ids:
                        seen_vehicle_ids.add(track_id)
                        vehicle_classes[track_id] = class_id

                    if (
                        plate_model is not None
                        and plate_reader is not None
                        and track_id not in plate_by_vehicle
                    ):
                        plate_attempts[track_id] = plate_attempts.get(track_id, 0)

                        if plate_attempts[track_id] < 5:
                            x1i = max(0, int(x1))
                            y1i = max(0, int(y1))
                            x2i = min(frame.shape[1], int(x2))
                            y2i = min(frame.shape[0], int(y2))

                            vehicle_crop = frame[y1i:y2i, x1i:x2i]

                            if vehicle_crop.size > 0:
                                plate_text, plate_confidence = detect_plate_in_vehicle(
                                    plate_reader,
                                    vehicle_crop
                                )

                                plate_attempts[track_id] += 1

                                if plate_text:
                                    plate_votes.setdefault(track_id, []).append(
                                        (plate_text, plate_confidence)
                                    )

                                    best_text = Counter(
                                        text
                                        for text, _ in plate_votes[track_id]
                                    ).most_common(1)[0][0]

                                    matching = [
                                        confidence
                                        for text, confidence in plate_votes[track_id]
                                        if text == best_text
                                    ]

                                    if len(matching) >= 2:
                                        vehicle_type_map = {
                                            2: "Car",
                                            3: "Motorcycle",
                                            5: "Bus",
                                            7: "Truck"
                                        }

                                        vehicle_type = vehicle_type_map.get(
                                            class_id,
                                            "Vehicle"
                                        )

                                        latitude = base_lat + (
                                            center_y / frame.shape[0]
                                        ) * 0.0005

                                        longitude = base_lon + (
                                            center_x / frame.shape[1]
                                        ) * 0.0005

                                        save_plate(
                                            best_text,
                                            max(matching),
                                            vehicle_type,
                                            latitude,
                                            longitude
                                        )

                                        plate_by_vehicle[track_id] = best_text
                                        processing_status["license_plates"] += 1

            frame_alerted_persons = set()

            distance_limit = min(
                frame.shape[1],
                frame.shape[0]
            ) * 0.18

            for person_id, person_x, person_y in current_persons:
                for vehicle_x, vehicle_y in vehicle_centers:
                    distance = (
                        (person_x - vehicle_x) ** 2 +
                        (person_y - vehicle_y) ** 2
                    ) ** 0.5

                    if distance <= distance_limit:
                        frame_alerted_persons.add(person_id)
                        break

            pedestrian_alert_ids.update(frame_alerted_persons)

            max_current_vehicles = max(
                max_current_vehicles,
                len(current_vehicle_ids)
            )

            processing_status["vehicles"] = len(seen_vehicle_ids)
            processing_status["pedestrians"] = len(person_ids)
            processing_status["pedestrian_alerts"] = len(pedestrian_alert_ids)
            processing_status["cars"] = sum(
                1 for class_id in vehicle_classes.values()
                if class_id == 2
            )
            processing_status["motorcycles"] = sum(
                1 for class_id in vehicle_classes.values()
                if class_id == 3
            )
            processing_status["buses"] = sum(
                1 for class_id in vehicle_classes.values()
                if class_id == 5
            )
            processing_status["trucks"] = sum(
                1 for class_id in vehicle_classes.values()
                if class_id == 7
            )
            processing_status["traffic_density"] = get_density(
                max_current_vehicles
            )

        cap.release()

        processing_status["running"] = False
        processing_status["status"] = "completed"
        processing_status["processed_frames"] = total_frames
        processing_status["progress"] = 100
        processing_status["detections"] = unique_potholes
        processing_status["traffic_density"] = get_density(
            max_current_vehicles
        )
        processing_status["message"] = "Pothole and traffic analysis completed successfully"

    except Exception as e:
        processing_status["running"] = False
        processing_status["status"] = "error"
        processing_status["message"] = str(e)

@app.get("/processing-status")
def get_processing_status():
    return processing_status

@app.get("/traffic-status")
def get_traffic_status():
    return {
        "vehicles": processing_status["vehicles"],
        "cars": processing_status["cars"],
        "motorcycles": processing_status["motorcycles"],
        "buses": processing_status["buses"],
        "trucks": processing_status["trucks"],
        "pedestrians": processing_status["pedestrians"],
        "pedestrian_alerts": processing_status["pedestrian_alerts"],
        "license_plates": processing_status["license_plates"],
        "traffic_density": processing_status["traffic_density"]
    }

@app.get("/plates")
def get_plates():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, plate_text, confidence, vehicle_type, latitude, longitude, timestamp
        FROM vehicle_plates
        ORDER BY id DESC
    """)

    rows = cursor.fetchall()
    conn.close()

    return [
        {
            "id": row[0],
            "plate_text": row[1],
            "confidence": row[2],
            "vehicle_type": row[3],
            "latitude": row[4],
            "longitude": row[5],
            "timestamp": row[6]
        }
        for row in rows
    ]

@app.post("/upload-video")
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    if processing_status["running"]:
        return JSONResponse(
            status_code=409,
            content={"message": "AI is already processing a video. Please wait."}
        )

    with processing_lock:
        if processing_status["running"]:
            return JSONResponse(
                status_code=409,
                content={"message": "AI is already processing a video. Please wait."}
            )

        clear_detections()
        reset_vehicle_stats()

        video_path = os.path.join(UPLOAD_DIR, file.filename)

        with open(video_path, "wb") as buffer:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                buffer.write(chunk)

        processing_status["running"] = True
        processing_status["status"] = "uploading"
        processing_status["filename"] = file.filename
        processing_status["total_frames"] = 0
        processing_status["processed_frames"] = 0
        processing_status["detections"] = 0
        processing_status["progress"] = 0
        processing_status["message"] = "Video uploaded. Starting AI analysis..."

        background_tasks.add_task(
            process_video,
            video_path,
            file.filename
        )

        return {
            "message": "Video uploaded successfully. AI processing started.",
            "filename": file.filename
        }

@app.get("/potholes")
def get_potholes():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, confidence, latitude, longitude, timestamp
        FROM potholes
        ORDER BY id DESC
    """)

    rows = cursor.fetchall()
    conn.close()

    return [
        {
            "id": row[0],
            "confidence": row[1],
            "latitude": row[2],
            "longitude": row[3],
            "timestamp": row[4]
        }
        for row in rows
    ]
