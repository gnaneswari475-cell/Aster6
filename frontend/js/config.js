window.ASTER6_CONFIG = {
  API_BASE_URL: "http://127.0.0.1:8000",
  BATCH_ID: 3,
  ENDPOINTS: {
    HEALTH: "/health",
    BATCH_BY_ID: "/hazards/batches/{batchId}",
    UPLOAD_VIDEO: "/upload-video",
    PROCESSING_STATUS: "/processing-status"
  }
};