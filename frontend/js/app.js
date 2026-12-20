
(() => {
  const state = {
    hazards: [],
    severity: "ALL",
    source: "ALL",
    status: "ALL",
    search: "",
    maps: {},
    layers: {}
  };

  const $ = id => document.getElementById(id);

  const titles = {
    overview: "Road Intelligence Overview",
    video: "Video Monitoring",
    map: "Interactive Road Risk Map",
    history: "Detection History",
    analytics: "Traffic Analytics",
    authority: "Authority Dashboard"
  };

  function escapeHTML(value) {
    return String(value ?? "—").replace(/[&<>"']/g, char => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;"
    }[char]));
  }

  function toast(message) {
    const element = $("toast");
    element.textContent = message;
    element.classList.add("show");

    setTimeout(() => {
      element.classList.remove("show");
    }, 3000);
  }

  function isRealGPS(hazard) {
    return hazard.location_source === "real_gps" &&
      Number.isFinite(hazard.latitude) &&
      Number.isFinite(hazard.longitude);
  }

  function locationLabel(hazard) {
    if (isRealGPS(hazard)) return "Real GPS";

    if (hazard.location_source === "simulated") {
      return "Simulated GPS";
    }

    return "Unavailable";
  }

  function severityClass(severity) {
    return ["HIGH", "MEDIUM", "LOW"].includes(severity)
      ? severity.toLowerCase()
      : "unknown";
  }

  function switchTab(tab) {
    if (!titles[tab]) return;

    document.querySelectorAll(".nav-item").forEach(button => {
      button.classList.toggle(
        "active",
        button.dataset.tab === tab
      );
    });

    document.querySelectorAll(".tab-panel").forEach(panel => {
      panel.classList.toggle(
        "active",
        panel.id === `tab-${tab}`
      );
    });

    $("page-title").textContent = titles[tab];
    $("sidebar").classList.remove("open");

    const mapKey = tab === "map" ? "full" : "overview";

    if (state.maps[mapKey]) {
      setTimeout(() => {
        state.maps[mapKey].invalidateSize();
      }, 120);
    }
  }

  function filteredHazards() {
    const query = state.search.trim().toLowerCase();

    return state.hazards.filter(hazard => {
      const searchable = [
        hazard.hazard_id,
        hazard.tracker_id,
        hazard.hazard_type,
        hazard.road_segment
      ].join(" ").toLowerCase();

      return (
        (state.severity === "ALL" ||
          hazard.severity === state.severity) &&

        (state.source === "ALL" ||
          hazard.location_source === state.source) &&

        (state.status === "ALL" ||
          hazard.status === state.status) &&

        (!query || searchable.includes(query))
      );
    });
  }

  function renderKPIs(summary) {
    $("kpi-total-hazards").textContent =
      summary.total_hazards.toLocaleString();

    $("kpi-high-risk").textContent =
      summary.high_risk_segments.toLocaleString();

    $("kpi-medium-risk").textContent =
      summary.medium_risk_segments.toLocaleString();

    $("kpi-low-risk").textContent =
      summary.low_risk_segments.toLocaleString();

    [
      "kpi-vehicles",
      "kpi-pedestrians",
      "kpi-alerts",
      "kpi-density"
    ].forEach(id => {
      $(id).textContent = "Not collected";
    });
  }

  function renderSeverity(distribution) {
    const total =
      distribution.HIGH +
      distribution.MEDIUM +
      distribution.LOW +
      distribution.UNKNOWN;

    const rows = [
      ["HIGH", distribution.HIGH, "high"],
      ["MEDIUM", distribution.MEDIUM, "medium"],
      ["LOW", distribution.LOW, "low"],
      ["UNCLASSIFIED", distribution.UNKNOWN, "unknown"]
    ];

    $("severity-bars").innerHTML = rows.map(([name, value, cls]) => {
      const percentage = total
        ? Math.round(value / total * 100)
        : 0;

      return `
        <div>
          <div class="severity-row-top">
            <span>
              <i class="severity-dot ${cls}"></i>
              ${name}
            </span>
            <strong>${value} <small>${percentage}%</small></strong>
          </div>
          <div class="bar-track">
            <span class="bar-fill ${cls}"
              style="width:${percentage}%"></span>
          </div>
        </div>
      `;
    }).join("");
  }

  function coordinates(hazard) {
    if (!isRealGPS(hazard)) return "Unavailable";

    return `${hazard.latitude.toFixed(5)}, ${hazard.longitude.toFixed(5)}`;
  }

  function formatDate(value) {
    if (!value) return "Not provided";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
      ? escapeHTML(value)
      : date.toLocaleString();
  }

  function confidencePercentage(hazard) {
    const value = Number(hazard.detection_confidence || 0);

    return Math.max(
      0,
      Math.min(100, Math.round(value > 1 ? value : value * 100))
    );
  }

  function hazardRow(hazard, compact = false) {
    const confidence = confidencePercentage(hazard);
    const severity = severityClass(hazard.severity);
    const locationSource = locationLabel(hazard);

    return `
      <tr>
        <td><strong>HZ-${escapeHTML(hazard.hazard_id)}</strong></td>

        ${compact ? "" : `
          <td>${escapeHTML(hazard.tracker_id)}</td>
        `}

        <td>${escapeHTML(hazard.hazard_type)}</td>
        <td>${confidence}%</td>

        <td>
          <span class="badge ${severity}">
            ${escapeHTML(hazard.severity)}
          </span>
        </td>

        <td>
          ${compact
            ? escapeHTML(coordinates(hazard))
            : hazard.risk_score === null
              ? "N/A"
              : `${escapeHTML(hazard.risk_score)}/100`
          }
        </td>

        ${compact ? "" : `
          <td>${escapeHTML(coordinates(hazard))}</td>
          <td>${escapeHTML(locationSource)}</td>
          <td>${formatDate(hazard.timestamp)}</td>
          <td>${escapeHTML(hazard.status)}</td>
        `}
      </tr>
    `;
  }

  function renderTables() {
    const hazards = filteredHazards();

    $("overview-tbody").innerHTML = hazards.length
      ? hazards.slice(0, 6)
          .map(hazard => hazardRow(hazard, true))
          .join("")
      : `<tr><td colspan="6">No matching records.</td></tr>`;

    $("history-tbody").innerHTML = hazards.length
      ? hazards.map(hazard => hazardRow(hazard)).join("")
      : `<tr><td colspan="10">No matching records.</td></tr>`;

    $("history-count").textContent =
      `${hazards.length} of ${state.hazards.length} records`;
  }

  function renderAuthority() {
    const order = {
      HIGH: 0,
      MEDIUM: 1,
      LOW: 2
    };

    const hazards = [...filteredHazards()].sort((a, b) =>
      (order[a.severity] ?? 3) -
      (order[b.severity] ?? 3)
    );

    $("authority-list").innerHTML = hazards.length
      ? hazards.map(hazard => `
        <div class="authority-item">
          <span class="badge ${severityClass(hazard.severity)}">
            ${escapeHTML(hazard.severity)}
          </span>

          <div class="authority-main">
            <strong>
              HZ-${escapeHTML(hazard.hazard_id)}
              · ${escapeHTML(hazard.hazard_type)}
            </strong>

            <small>
              Tracker ${escapeHTML(hazard.tracker_id)}
              · ${escapeHTML(locationLabel(hazard))}
              · Confidence ${confidencePercentage(hazard)}%
            </small>
          </div>

          <span class="authority-status">
            ${escapeHTML(hazard.status)}
          </span>
        </div>
      `).join("")
      : "No matching hazards.";
  }

  function initMaps() {
    if (!window.L) {
      $("overview-map").textContent =
        "Map library unavailable. Check your internet connection.";

      $("full-map").textContent =
        "Map library unavailable. Check your internet connection.";

      return;
    }

    // General map viewing position only.
    // This is NOT a hazard location or GPS measurement.
    const generalMapView = [20.5937, 78.9629];

    [
      ["overview", "overview-map", 4],
      ["full", "full-map", 5]
    ].forEach(([key, elementId, zoom]) => {
      const map = L.map(elementId).setView(generalMapView, zoom);

      L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
          attribution: "&copy; OpenStreetMap"
        }
      ).addTo(map);

      state.maps[key] = map;
      state.layers[key] = L.layerGroup().addTo(map);
    });
  }

  function renderMaps() {
    // Only verified real GPS records are allowed on the hazard map.
    const realGPSHazards = state.hazards.filter(isRealGPS);

    ["overview", "full"].forEach(key => {
      const layer = state.layers[key];

      if (!layer) return;

      layer.clearLayers();

      realGPSHazards.forEach(hazard => {
        const colors = {
          HIGH: "#dc515c",
          MEDIUM: "#d99427",
          LOW: "#159b79"
        };

        L.circleMarker(
          [hazard.latitude, hazard.longitude],
          {
            radius: 8,
            color: "#fff",
            weight: 2,
            fillColor: colors[hazard.severity] || "#64748b",
            fillOpacity: 0.9
          }
        ).bindPopup(`
          <strong>HZ-${escapeHTML(hazard.hazard_id)}</strong><br>
          ${escapeHTML(hazard.hazard_type)}<br>
          Severity: ${escapeHTML(hazard.severity)}<br>
          Location: Real GPS
        `).addTo(layer);
      });
    });

    const message = realGPSHazards.length
      ? `${realGPSHazards.length} hazards have verified real GPS coordinates.`
      : "No verified real GPS coordinates are available. No hazard markers have been plotted.";

    $("overview-map-note").textContent = message;
    $("full-map-note").textContent = message;

    $("map-location-count").textContent =
      `${realGPSHazards.length} verified mapped hazards`;
  }

  function renderAll() {
    renderTables();
    renderAuthority();
    renderMaps();
  }

  function exportCSV() {
    const hazards = filteredHazards();

    const columns = [
      "hazard_id",
      "tracker_id",
      "hazard_type",
      "detection_confidence",
      "severity",
      "dominant_severity",
      "risk_score",
      "latitude",
      "longitude",
      "location_source",
      "location_timestamp",
      "gps_match_status",
      "timestamp",
      "status"
    ];

    const quote = value =>
      `"${String(value ?? "").replace(/"/g, '""')}"`;

    const csv = [
      columns.join(","),
      ...hazards.map(hazard =>
        columns.map(key => quote(hazard[key])).join(",")
      )
    ].join("\r\n");

    const url = URL.createObjectURL(
      new Blob([csv], { type: "text/csv;charset=utf-8" })
    );

    const link = document.createElement("a");
    link.href = url;
    link.download =
      `aster6-batch-${window.ASTER6_CONFIG.BATCH_ID}.csv`;

    link.click();
    URL.revokeObjectURL(url);

    toast("CSV exported successfully.");
  }

  // Video upload and AI processing
  async function setupUpload() {
    const input = $("video-file-input");

    input.addEventListener("change", () => {
      $("selected-video-name").textContent =
        input.files[0]?.name || "No video selected";
    });

    $("start-upload-btn").addEventListener("click", async () => {
      const file = input.files[0];

      if (!file) {
        toast("Select a video first.");
        return;
      }

      const extension = file.name
        .slice(file.name.lastIndexOf("."))
        .toLowerCase();

      if (![".mp4", ".mov", ".avi", ".mkv"].includes(extension)) {
        toast("Unsupported video format.");
        return;
      }

      if (file.size > 200 * 1024 * 1024) {
        toast("Video exceeds 200 MB.");
        return;
      }

      const button = $("start-upload-btn");
      button.disabled = true;
      button.textContent = "Processing…";

      $("upload-status").textContent =
        "Uploading video and running AI inference. Please wait…";

      try {
        const result = await window.Aster6API.uploadVideo(file);

        $("processing-session").textContent =
          `Session #${result.session_id} · ${result.status}`;

        if (result.batch_id === undefined || result.batch_id === null) {
          throw new Error(
            "The server did not return a batch ID. Check the backend response."
          );
        }

        $("upload-status").innerHTML = `
          <strong>AI processing completed.</strong><br>
          Session ID: ${escapeHTML(result.session_id)}<br>
          Status: ${escapeHTML(result.status)}<br>
          Batch ID: ${escapeHTML(result.batch_id)}
        `;

        // Load the newly created batch.
        window.ASTER6_CONFIG.BATCH_ID = result.batch_id;

        const data = await window.Aster6API.fetchDashboardData();

        state.hazards = data.hazards;

        renderKPIs(data.summary);
        renderSeverity(data.severity_distribution);

        const batch = data.batch_info;

        $("batch-info").textContent = [
          `Batch #${batch.id}`,
          `Source: ${batch.source_video}`,
          `${batch.total_frames ?? "N/A"} frames`,
          `${batch.total_detections ?? "N/A"} detection instances`,
          `${batch.unique_hazards} unique hazards`
        ].join(" · ");

        $("page-subtitle").textContent =
          `Batch #${batch.id} · ${batch.source_video} · GPS integration pending`;

        renderAll();

        toast("AI processing completed. Dashboard updated.");

        input.value = "";
        $("selected-video-name").textContent = "No video selected";

      } catch (error) {
        $("upload-status").textContent =
          `Processing failed: ${error.message}`;

        toast(`Processing failed: ${error.message}`);

      } finally {
        button.disabled = false;
        button.textContent = "Upload Video";
      }
    });
  }

  function setupControls() {
    document.querySelectorAll(".nav-item").forEach(button => {
      button.addEventListener("click", () => {
        switchTab(button.dataset.tab);
      });
    });

    document.querySelectorAll("[data-jump-tab]").forEach(button => {
      button.addEventListener("click", () => {
        switchTab(button.dataset.jumpTab);
      });
    });

    $("menu-toggle").addEventListener("click", () => {
      $("sidebar").classList.toggle("open");
    });

    $("global-search").addEventListener("input", event => {
      state.search = event.target.value;
      renderAll();
    });

    $("severity-filter").addEventListener("change", event => {
      state.severity = event.target.value;
      renderAll();
    });

    $("source-filter").addEventListener("change", event => {
      state.source = event.target.value;
      renderAll();
    });

    $("status-filter").addEventListener("change", event => {
      state.status = event.target.value;
      renderAll();
    });

    $("export-csv-btn").addEventListener("click", exportCSV);
  }

  async function init() {
    setupControls();
    await setupUpload();
    initMaps();

    try {
      const [health, data] = await Promise.all([
        window.Aster6API.health(),
        window.Aster6API.fetchDashboardData()
      ]);

      if (health.status !== "healthy") {
        throw new Error("Backend database is unhealthy.");
      }

      state.hazards = data.hazards;

      $("api-status-badge").textContent = "● API Connected";

      renderKPIs(data.summary);
      renderSeverity(data.severity_distribution);

      const batch = data.batch_info;

      $("batch-info").textContent = [
        `Batch #${batch.id}`,
        `Source: ${batch.source_video}`,
        `${batch.total_frames ?? "N/A"} frames`,
        `${batch.total_detections ?? "N/A"} detection instances`,
        `${batch.unique_hazards} unique hazards`
      ].join(" · ");

      $("page-subtitle").textContent =
        `Batch #${batch.id} · ${batch.source_video} · GPS integration pending`;

      renderAll();

    } catch (error) {
      $("api-status-badge").textContent = "● API Offline";

      $("batch-info").textContent =
        `Unable to load backend data: ${error.message}`;

      $("overview-tbody").innerHTML =
        `<tr><td colspan="6">Backend unavailable. Check FastAPI.</td></tr>`;

      $("history-tbody").innerHTML =
        `<tr><td colspan="10">Backend unavailable.</td></tr>`;

      $("authority-list").textContent = "Backend unavailable.";

      toast("Could not connect to the backend.");
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
