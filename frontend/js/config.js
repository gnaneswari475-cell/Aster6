// Central API Configuration for Aster6 2.0
window.ASTER6_CONFIG = {
  API_BASE_URL: "http://127.0.0.1:8000",
  BATCH_ID: 3,
  USE_MOCK_DATA: false,
  MOCK_DATA_URL: "data/sample-data.json",
  ENDPOINTS: {
    HEALTH: "/health",
    BATCH_BY_ID: "/hazards/batches/3",
    HAZARDS: "/hazards",
    POTHOLES: "/potholes",
    SUMMARY: "/analytics/summary",
    UPLOAD_VIDEO: "/upload-video"
  }
};
