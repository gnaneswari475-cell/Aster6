
from ai.batch_export import export_batch


INPUT_PATH = "runs/detect/pothole_hazard_records.json"
OUTPUT_PATH = "runs/detect/aster6_batch_payload.json"

payload = export_batch(
    input_path=INPUT_PATH,
    output_path=OUTPUT_PATH,
    source_video="pothole.mp4",
    total_frames=692,
    total_detections=1859,
)

print("========== BATCH EXPORT SUMMARY ==========")
print("Source video:", payload["source_video"])
print("Total frames:", payload["processing_metadata"]["total_frames"])
print("Total detections:", payload["processing_metadata"]["total_detections"])
print("Unique hazards:", payload["processing_metadata"]["unique_hazards"])
print("Output:", OUTPUT_PATH)
print("==========================================")
