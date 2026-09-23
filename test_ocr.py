import os
import cv2
from inference_sdk import InferenceHTTPClient

VIDEO_PATH = "uploaded_videos/15053543_3840_2160_30fps.mp4"
MODEL_ID = "indian-license-plate-knte7-h1rum/1"

api_key = os.getenv("ROBOFLOW_API_KEY")

if not api_key:
    print("ROBOFLOW_API_KEY not found")
    raise SystemExit

cap = cv2.VideoCapture(VIDEO_PATH)
cap.set(cv2.CAP_PROP_POS_FRAMES, 185)

ret, frame = cap.read()
cap.release()

if not ret:
    print("Could not read video frame")
    raise SystemExit

plate_region = frame[1450:1700, 2950:3300]

plate_region = cv2.resize(
    plate_region,
    None,
    fx=4,
    fy=4,
    interpolation=cv2.INTER_CUBIC
)

cv2.imwrite("real_plate_region.jpg", plate_region)

client = InferenceHTTPClient(
    api_url="https://serverless.roboflow.com",
    api_key=api_key
)

result = client.infer(
    "real_plate_region.jpg",
    model_id=MODEL_ID
)

predictions = result.get("predictions", [])

print("Predictions:", len(predictions))

for i, p in enumerate(predictions, 1):
    print(f"Plate {i}")
    print(f"Confidence: {p.get('confidence', 0):.2f}")
    print(f"X: {p.get('x')}")
    print(f"Y: {p.get('y')}")
    print(f"Width: {p.get('width')}")
    print(f"Height: {p.get('height')}")