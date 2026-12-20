// API Service Layer – live FastAPI batch endpoint (GET /hazards/batches/3)
window.Aster6API = {
  
async fetchDashboardData() {
  const cfg = window.ASTER6_CONFIG;
  let payload;

  if (cfg.USE_MOCK_DATA) {
    const res = await fetch(cfg.MOCK_DATA_URL);
    if (!res.ok) throw new Error("Failed to load sample-data.json");
    payload = await res.json();
  } else {
    const res = await fetch(
      `${cfg.API_BASE_URL}${cfg.ENDPOINTS.BATCH_BY_ID}`
    );
    if (!res.ok) throw new Error(`Backend error (${res.status})`);
    payload = await res.json();
  }

  const rawHazards = payload.hazards || payload.records || payload.items || [];
  const batch = payload.batch || payload;
  const metadata = batch.processing_metadata || {};

  const hazards = rawHazards.map((h, idx) => ({
    hazard_id: h.hazard_id ?? h.id ?? idx + 1,
    tracker_id: h.tracker_id ?? "—",
    hazard_type: h.hazard_type || "pothole",
    detection_confidence: Number(h.detection_confidence ?? h.confidence ?? 0),
    severity: String(h.dominant_severity || h.severity || "LOW").toUpperCase(),
    severity_observations: h.severity_observations ?? null,
    first_frame: h.first_detected_frame ?? h.first_frame ?? null,
    last_frame: h.last_detected_frame ?? h.last_frame ?? null,
    risk_score: typeof h.risk_score === "number" ? h.risk_score : null,
    latitude: h.latitude ?? null,
    longitude: h.longitude ?? null,
    location_source: h.location_source || "unavailable",
    timestamp: h.timestamp || batch.created_at || new Date().toISOString(),
    status: h.status || "reported",
    road_segment: h.road_segment || `Video: ${batch.source_video || "pothole.mp4"}`
  }));

  const severity_distribution = { HIGH: 0, MEDIUM: 0, LOW: 0 };

  hazards.forEach(h => {
    if (severity_distribution[h.severity] !== undefined) {
      severity_distribution[h.severity]++;
    }
  });

  return {
    batch_info: {
      source_video: batch.source_video || "pothole.mp4",
      total_frames: batch.total_frames ?? metadata.total_frames ?? 0,
      total_detections: batch.total_detections ?? metadata.total_detections ?? 0,
      unique_hazards: hazards.length
    },
    summary: {
      total_hazards: hazards.length,
      high_risk_segments: severity_distribution.HIGH,
      medium_risk_segments: severity_distribution.MEDIUM,
      low_risk_segments: severity_distribution.LOW,
      total_vehicles: batch.total_vehicles ?? null,
      pedestrians_detected: batch.pedestrians_detected ?? null,
      pedestrian_alerts: batch.pedestrian_alerts ?? null,
      traffic_density: "N/A"
    },
    vehicle_categories: {},
    severity_distribution,
    analytics: null,
    hazards
  };
},


  async uploadVideo(videoFile, gpsFile, locationSource) {
    const cfg = window.ASTER6_CONFIG;
    if (cfg.USE_MOCK_DATA) {
      return { ok: true, mock: true, message: "Mock upload complete" };
    }
    const formData = new FormData();
    formData.append("file", videoFile);
    formData.append("location_source", locationSource);
    if (gpsFile) formData.append("gps_file", gpsFile);
    const res = await fetch(`${cfg.API_BASE_URL}${cfg.ENDPOINTS.UPLOAD_VIDEO}`, {
      method: "POST",
      body: formData
    });
    if (!res.ok) throw new Error(`Upload failed (${res.status})`);
    return await res.json();
  },

  async updateHazardStatus(hazardId, newStatus) {
    const cfg = window.ASTER6_CONFIG;
    if (cfg.USE_MOCK_DATA) {
      return { ok: true, mock: true, hazard_id: hazardId, status: newStatus };
    }
    const res = await fetch(`${cfg.API_BASE_URL}${cfg.ENDPOINTS.HAZARDS}/${hazardId}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: newStatus })
    });
    if (!res.ok) throw new Error(`Failed to update hazard ${hazardId}`);
    return await res.json();
  }
};
