
(() => {
  const cfg = window.ASTER6_CONFIG;

  function nullableCoordinate(value) {
    if (value === null || value === undefined || value === "") {
      return null;
    }

    const number = Number(value);
    return Number.isFinite(number) ? number : null;
  }

  function normalizeLocationSource(value) {
    const source = String(value || "unavailable").toLowerCase().trim();

    if (["gps", "gps_track", "real_gps", "gps_logger"].includes(source)) {
      return "real_gps";
    }

    if (["simulated", "simulation", "mock", "simulated_gps"].includes(source)) {
      return "simulated";
    }

    return "unavailable";
  }

  async function request(path, options = {}) {
    const response = await fetch(`${cfg.API_BASE_URL}${path}`, options);

    let data = {};

    try {
      data = await response.json();
    } catch (_) {
      // Keep an empty response if the endpoint returns no JSON.
    }

    if (!response.ok) {
      const detail = data.detail || `Request failed (${response.status})`;
      throw new Error(
        typeof detail === "string" ? detail : JSON.stringify(detail)
      );
    }

    return data;
  }

  function mapHazard(h, index, batch) {
    const latitude = nullableCoordinate(h.latitude);
    const longitude = nullableCoordinate(h.longitude);

    const hasCoordinates =
      latitude !== null && longitude !== null;

    return {
      hazard_id: h.hazard_id ?? h.id ?? index + 1,
      tracker_id: h.tracker_id ?? "—",
      hazard_type: h.hazard_type || "Unknown",

      detection_confidence: Number(
        h.detection_confidence ?? h.confidence ?? 0
      ),

      severity: String(
        h.severity || h.dominant_severity || "UNKNOWN"
      ).toUpperCase(),

      dominant_severity: String(
        h.dominant_severity || h.severity || "UNKNOWN"
      ).toUpperCase(),

      severity_observations: h.severity_observations ?? null,

      first_frame: h.first_detected_frame ?? h.first_frame ?? null,
      last_frame: h.last_detected_frame ?? h.last_frame ?? null,

      risk_score:
        typeof h.risk_score === "number" ? h.risk_score : null,

      latitude: hasCoordinates ? latitude : null,
      longitude: hasCoordinates ? longitude : null,

      location_source: normalizeLocationSource(h.location_source),

      location_timestamp: h.location_timestamp ?? null,
      gps_match_status: h.gps_match_status ?? null,

      timestamp: h.timestamp || batch.created_at || null,
      status: h.status || "reported",

      road_segment: h.road_segment ||
        (batch.source_video
          ? `Video: ${batch.source_video}`
          : "Not specified")
    };
  }

  window.Aster6API = {
    health() {
      return request(cfg.ENDPOINTS.HEALTH);
    },

    async fetchDashboardData() {
      const path = cfg.ENDPOINTS.BATCH_BY_ID.replace(
        "{batchId}",
        encodeURIComponent(cfg.BATCH_ID)
      );

      const payload = await request(path);
      const batch = payload.batch || payload;

      const rawHazards =
        payload.hazards ||
        payload.records ||
        payload.items ||
        [];

      const hazards = rawHazards.map((h, index) =>
        mapHazard(h, index, batch)
      );

      const severity_distribution = {
        HIGH: 0,
        MEDIUM: 0,
        LOW: 0,
        UNKNOWN: 0
      };

      hazards.forEach(hazard => {
        if (severity_distribution[hazard.severity] !== undefined) {
          severity_distribution[hazard.severity]++;
        } else {
          severity_distribution.UNKNOWN++;
        }
      });

      return {
        batch_info: {
          id: batch.id ?? batch.batch_id ?? cfg.BATCH_ID,
          source_video: batch.source_video || "Not specified",
          total_frames: batch.total_frames ?? null,
          total_detections: batch.total_detections ?? null,
          unique_hazards: hazards.length
        },

        summary: {
          total_hazards: hazards.length,
          high_risk_segments: severity_distribution.HIGH,
          medium_risk_segments: severity_distribution.MEDIUM,
          low_risk_segments: severity_distribution.LOW
        },

        severity_distribution,
        hazards
      };
    },

    async uploadVideo(videoFile) {
      const formData = new FormData();
      formData.append("file", videoFile);

      const result = await request(cfg.ENDPOINTS.UPLOAD_VIDEO, {
        method: "POST",
        body: formData
      });

      // Backend nests the batch information inside result.batch.
      return {
        ...result,
        batch_id:
          result.batch?.batch_id ??
          result.batch?.id ??
          result.batch_id ??
          null
      };
    },

    async processingStatus(sessionId) {
      const path = sessionId
        ? `${cfg.ENDPOINTS.PROCESSING_STATUS}/${encodeURIComponent(sessionId)}`
        : cfg.ENDPOINTS.PROCESSING_STATUS;

      return request(path);
    }
  };
})();
