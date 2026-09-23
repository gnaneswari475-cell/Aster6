from ultralytics import YOLO

# Load pretrained YOLO model
model = YOLO("yolo11n.pt")

# Detect objects in the image
results = model("data/images/road.jpg")

# Show the result
for result in results:
    result.show()