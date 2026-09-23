from ultralytics import YOLO
import requests
import math

# --------------------------------------------------
# LOAD MODEL
# --------------------------------------------------

model = YOLO("runs/detect/train/weights/best.pt")

video_path = "data/videos/pothole.mp4"

API_URL = "http://127.0.0.1:8000/pothole"


# --------------------------------------------------
# SETTINGS
# --------------------------------------------------

CONFIDENCE_THRESHOLD = 0.5

# A detection must remain visible for
# several frames before we consider it real
MIN_CONFIRMATION_FRAMES = 5

# GPS distance for duplicate checking
DUPLICATE_DISTANCE_METERS = 15


# --------------------------------------------------
# TRACKING DATA
# --------------------------------------------------

track_frames = {}

confirmed_tracks = set()

sent_locations = []


# --------------------------------------------------
# SIMULATED GPS
# --------------------------------------------------

base_latitude = 13.1986
base_longitude = 77.7066


# --------------------------------------------------
# DISTANCE FUNCTION
# --------------------------------------------------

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


# --------------------------------------------------
# YOLO TRACKING
# --------------------------------------------------

results = model.track(
    source=video_path,
    tracker="bytetrack.yaml",
    persist=True,
    conf=CONFIDENCE_THRESHOLD,
    stream=True
)


frame_number = 0


# --------------------------------------------------
# PROCESS VIDEO
# --------------------------------------------------

for result in results:

    frame_number += 1

    if result.boxes is None:
        continue

    for box in result.boxes:

        if box.id is None:
            continue

        track_id = int(box.id[0])

        confidence = float(box.conf[0])


        # --------------------------------------------------
        # COUNT HOW MANY FRAMES THIS TRACK APPEARS
        # --------------------------------------------------

        if track_id not in track_frames:
            track_frames[track_id] = 0

        track_frames[track_id] += 1


        # Wait until detection is stable
        if track_frames[track_id] < MIN_CONFIRMATION_FRAMES:
            continue


        # Already processed this track
        if track_id in confirmed_tracks:
            continue


        # --------------------------------------------------
        # SIMULATED GPS
        # --------------------------------------------------

        latitude = (
            base_latitude +
            frame_number * 0.00001
        )

        longitude = (
            base_longitude +
            frame_number * 0.00001
        )


        # --------------------------------------------------
        # CHECK GPS DUPLICATE
        # --------------------------------------------------

        duplicate = False

        for old_latitude, old_longitude in sent_locations:

            distance = distance_meters(
                latitude,
                longitude,
                old_latitude,
                old_longitude
            )

            if distance < DUPLICATE_DISTANCE_METERS:

                duplicate = True
                break


        # --------------------------------------------------
        # DUPLICATE
        # --------------------------------------------------

        if duplicate:

            print(
                f"Duplicate ignored | "
                f"Track ID: {track_id} | "
                f"Confidence: {confidence:.2f}"
            )

            confirmed_tracks.add(track_id)

            continue


        # --------------------------------------------------
        # NEW POTHOLE
        # --------------------------------------------------

        confirmed_tracks.add(track_id)

        sent_locations.append(
            (latitude, longitude)
        )


        data = {
            "confidence": confidence,
            "latitude": latitude,
            "longitude": longitude
        }


        # --------------------------------------------------
        # SEND TO BACKEND
        # --------------------------------------------------

        try:

            response = requests.post(
                API_URL,
                json=data
            )

            if response.status_code == 200:

                print(
                    f"NEW POTHOLE | "
                    f"Track ID: {track_id} | "
                    f"Confidence: {confidence:.2f} | "
                    f"Location: "
                    f"{latitude:.6f}, "
                    f"{longitude:.6f}"
                )

            else:

                print(
                    "Backend error:",
                    response.status_code
                )

        except Exception as e:

            print(
                "Error sending pothole:",
                e
            )


# --------------------------------------------------
# FINISHED
# --------------------------------------------------

print("\n==============================")
print("Video processing complete!")
print(
    "Unique potholes detected:",
    len(sent_locations)
)
print("==============================")