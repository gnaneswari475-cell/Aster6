let state = {
  data: null,
  hazards: [],
  severity: "ALL",
  source: "ALL",
  status: "ALL",
  search: "",
  gpsMode: "simulated",
  overviewMap: null,
  overviewLayer: null,
  fullMap: null,
  fullLayer: null,
  chartsBuilt: false
};

const TAB_TITLES = {
  overview: "Road Intelligence Overview",
  video: "Video Monitoring & AI Upload",
  map: "Interactive Road Risk Map",
  history: "Detection History",
  analytics: "Traffic Analytics",
  authority: "Authority Maintenance Dashboard"
};

function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => t.classList.add("hidden"), 2800);
}

function switchTab(tabId) {
  document.querySelectorAll(".nav-item").forEach(a => a.classList.toggle("active", a.dataset.tab === tabId));
  document.querySelectorAll(".tab-panel").forEach(p => p.classList.toggle("active", p.id === `tab-${tabId}`));
  document.getElementById("page-title").textContent = TAB_TITLES[tabId] || "Aster6 2.0";
  document.getElementById("sidebar").classList.remove("open");

  if (tabId === "map" && state.fullMap) setTimeout(() => state.fullMap.invalidateSize(), 100);
  if (tabId === "overview" && state.overviewMap) setTimeout(() => state.overviewMap.invalidateSize(), 100);
  if (tabId === "analytics" && !state.chartsBuilt && state.data?.analytics) {
    renderAnalyticsCharts(state.data.analytics);
    state.chartsBuilt = true;
  }
}

function getFilteredHazards() {
  return state.hazards.filter(h => {
    const matchSev = state.severity === "ALL" || h.severity === state.severity;
    const matchSrc = state.source === "ALL" || h.location_source === state.source;
    const matchStatus = state.status === "ALL" || h.status === state.status;
    const q = state.search.toLowerCase();
    const matchSearch =
      !q ||
      String(h.hazard_id).includes(q) ||
      String(h.tracker_id).toLowerCase().includes(q) ||
      h.hazard_type.toLowerCase().includes(q) ||
      (h.road_segment || "").toLowerCase().includes(q);
    return matchSev && matchSrc && matchStatus && matchSearch;
  });
}

function renderKPIs(s) {
  document.getElementById("kpi-total-hazards").textContent = s.total_hazards.toLocaleString();
  document.getElementById("subtitle-count").textContent = s.total_hazards.toLocaleString();
  document.getElementById("kpi-high-risk").textContent = s.high_risk_segments;
  document.getElementById("kpi-medium-risk").textContent = s.medium_risk_segments;
  document.getElementById("kpi-low-risk").textContent = s.low_risk_segments;
  document.getElementById("kpi-vehicles").textContent = s.total_vehicles.toLocaleString();
  document.getElementById("vehicle-total-pill").textContent = `${s.total_vehicles.toLocaleString()} vehicles`;
  document.getElementById("kpi-pedestrians").textContent = s.pedestrians_detected.toLocaleString();
  document.getElementById("kpi-alerts").textContent = s.pedestrian_alerts;
  document.getElementById("kpi-density").textContent = s.traffic_density;
}

function renderVehicleBars(categories) {
  const container = document.getElementById("vehicle-bars");
  const entries = Object.entries(categories || {});
  if (!entries.length) {
    container.innerHTML = `<p class="card-sub">No vehicle category breakdown in this batch.</p>`;
    return;
  }
  const maxVal = Math.max(...entries.map(([, v]) => v), 1);
  container.innerHTML = entries.map(([k, v]) => `
    <div class="bar-row">
      <span class="bar-label">${k}</span>
      <div class="bar-track"><div class="bar-fill" style="width:${(v / maxVal) * 100}%"></div></div>
      <span class="bar-count">${v.toLocaleString()}</span>
    </div>
  `).join("");
}

function renderSeverityDonut(dist) {
  const total = dist.HIGH + dist.MEDIUM + dist.LOW || 1;
  new Chart(document.getElementById("severityDonutChart"), {
    type: "doughnut",
    data: {
      labels: ["High", "Medium", "Low"],
      datasets: [{ data: [dist.HIGH, dist.MEDIUM, dist.LOW], backgroundColor: ["#ef4444", "#f59e0b", "#10b981"], borderWidth: 0 }]
    },
    options: { cutout: "68%", plugins: { legend: { display: false } } }
  });
  document.getElementById("severity-breakdown").innerHTML = `
    <div class="sev-line"><span><i class="legend-dot high"></i> High</span><strong>${dist.HIGH} (${Math.round(dist.HIGH / total * 100)}%)</strong></div>
    <div class="sev-line"><span><i class="legend-dot medium"></i> Medium</span><strong>${dist.MEDIUM} (${Math.round(dist.MEDIUM / total * 100)}%)</strong></div>
    <div class="sev-line"><span><i class="legend-dot low"></i> Low</span><strong>${dist.LOW} (${Math.round(dist.LOW / total * 100)}%)</strong></div>
  `;
}

function renderAnalyticsCharts(a) {
  new Chart(document.getElementById("riskTrendChart"), {
    type: "line",
    data: {
      labels: a.weeks,
      datasets: Object.entries(a.risk_trends).map(([label, data], idx) => ({
        label, data, tension: 0.35,
        borderColor: ["#ef4444", "#f59e0b", "#06b6d4"][idx],
        backgroundColor: "transparent"
      }))
    },
    options: { maintainAspectRatio: false }
  });

  new Chart(document.getElementById("trafficHourChart"), {
    type: "bar",
    data: {
      labels: a.hours,
      datasets: [{
        label: "Vehicles / hr", data: a.traffic_by_hour,
        backgroundColor: a.traffic_by_hour.map(v => v >= 1000 ? "#ef4444" : v >= 600 ? "#f59e0b" : "#10b981")
      }]
    },
    options: { maintainAspectRatio: false, plugins: { legend: { display: false } } }
  });

  new Chart(document.getElementById("hazardTypeChart"), {
    type: "bar",
    data: {
      labels: a.hazard_types,
      datasets: [
        { label: "High", data: a.hazard_type_counts.HIGH, backgroundColor: "#ef4444" },
        { label: "Medium", data: a.hazard_type_counts.MEDIUM, backgroundColor: "#f59e0b" },
        { label: "Low", data: a.hazard_type_counts.LOW, backgroundColor: "#10b981" }
      ]
    },
    options: { maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true } } }
  });

  new Chart(document.getElementById("pedSafetyChart"), {
    type: "bar",
    data: {
      labels: a.weeks,
      datasets: [
        { label: "Proximity", data: a.pedestrian_events.proximity, backgroundColor: "#06b6d4" },
        { label: "Near-miss", data: a.pedestrian_events.near_miss, backgroundColor: "#f59e0b" },
        { label: "Critical", data: a.pedestrian_events.critical, backgroundColor: "#ef4444" }
      ]
    },
    options: { maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true } } }
  });
}

function initMaps() {
  state.overviewMap = L.map("overview-map").setView([13.1986, 77.7066], 13);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap" }).addTo(state.overviewMap);
  state.overviewLayer = L.layerGroup().addTo(state.overviewMap);

  state.fullMap = L.map("full-map").setView([13.1986, 77.7066], 13);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: "&copy; OpenStreetMap" }).addTo(state.fullMap);
  state.fullLayer = L.layerGroup().addTo(state.fullMap);
}

function populateMapLayer(map, layer, hazards) {
  layer.clearLayers();
  const colors = { HIGH: "#ef4444", MEDIUM: "#f59e0b", LOW: "#10b981" };
  const bounds = [];
  const located = hazards.filter(h => h.latitude !== null && h.longitude !== null);

  located.forEach(h => {
    L.circleMarker([h.latitude, h.longitude], {
      radius: 9, fillColor: colors[h.severity] || "#2563eb", color: "#fff", weight: 2, fillOpacity: 0.9
    }).bindPopup(`
      <strong>HZ-${h.hazard_id} · ${h.hazard_type}</strong><br/>
      Tracker ID: ${h.tracker_id}<br/>
      Physical Severity: <b>${h.severity}</b><br/>
      AI Confidence: ${Math.round(h.detection_confidence * 100)}%<br/>
      Source: ${h.location_source === "gps" ? "Real GPS" : h.location_source}
    `).addTo(layer);
    bounds.push([h.latitude, h.longitude]);
  });

  if (bounds.length) map.fitBounds(bounds, { padding: [28, 28] });
}

function buildRowHTML(h, compact = false) {
  const confPct = Math.round(h.detection_confidence * 100);
  const coordsText = (h.latitude !== null && h.longitude !== null)
    ? `${h.latitude.toFixed(4)}, ${h.longitude.toFixed(4)}`
    : "Unavailable";
  const sourceBadge = h.location_source === "gps"
    ? '<span class="badge badge-gps">Real GPS</span>'
    : `<span class="badge badge-sim">${h.location_source === "unavailable" ? "GPS Unavailable" : "Simulated"}</span>`;
  const riskText = h.risk_score !== null ? `<strong>${h.risk_score}</strong>/100` : "N/A";

  return `<tr>
    <td><strong>HZ-${h.hazard_id}</strong><br/><small style="color:#64748b">Track #${h.tracker_id}</small></td>
    <td>${h.hazard_type}</td>
    <td><div class="conf-wrap"><span>${confPct}%</span><div class="conf-bar"><span style="width:${confPct}%"></span></div></div></td>
    <td><span class="badge badge-${h.severity.toLowerCase()}">${h.severity}</span></td>
    <td>${riskText}</td>
    <td>${coordsText}</td>
    <td>${sourceBadge}</td>
    ${compact ? "" : `<td>${new Date(h.timestamp).toLocaleString()}</td>`}
    <td><span class="status-chip ${h.status}">${h.status.replace("_", " ")}</span></td>
  </tr>`;
}

function renderAllViews() {
  const filtered = getFilteredHazards();
  populateMapLayer(state.overviewMap, state.overviewLayer, filtered);
  populateMapLayer(state.fullMap, state.fullLayer, filtered);

  document.getElementById("overview-table-count").textContent = Math.min(filtered.length, 6);
  document.getElementById("overview-hazards-tbody").innerHTML = filtered.slice(0, 6).map(h => buildRowHTML(h, true)).join("");

  document.getElementById("history-count").textContent = filtered.length;
  document.getElementById("history-hazards-tbody").innerHTML = filtered.map(h => buildRowHTML(h, false)).join("");

  const sorted = [...filtered].sort((a, b) => (b.risk_score ?? -1) - (a.risk_score ?? -1));
  document.getElementById("authority-queue").innerHTML = sorted.map(h => {
    const scoreDisplay = h.risk_score !== null ? h.risk_score : "—";
    const coordsText = (h.latitude !== null && h.longitude !== null)
      ? `${h.latitude.toFixed(4)}, ${h.longitude.toFixed(4)}`
      : "GPS Unavailable";
    return `
    <div class="queue-item">
      <div class="risk-circle ${h.severity.toLowerCase()}">${scoreDisplay}</div>
      <div class="queue-info">
        <div class="queue-title">${h.road_segment || h.hazard_type} <span class="badge badge-${h.severity.toLowerCase()}">${h.severity}</span></div>
        <div class="queue-meta">HZ-${h.hazard_id} · Track #${h.tracker_id} · ${h.hazard_type} · ${coordsText}</div>
      </div>
      <span class="advisory-pill">${h.speed_advisory || "Drive cautiously"}</span>
      <div class="queue-actions">
        <select class="select-input status-select" data-id="${h.hazard_id}">
          <option value="reported" ${h.status === "reported" ? "selected" : ""}>Reported</option>
          <option value="pending" ${h.status === "pending" ? "selected" : ""}>Pending</option>
          <option value="under_review" ${h.status === "under_review" ? "selected" : ""}>Under Review</option>
          <option value="repair_scheduled" ${h.status === "repair_scheduled" ? "selected" : ""}>Repair Scheduled</option>
          <option value="resolved" ${h.status === "resolved" ? "selected" : ""}>Resolved</option>
        </select>
        <button class="btn-primary update-status-btn" data-id="${h.hazard_id}">Update</button>
      </div>
    </div>`;
  }).join("");

  document.querySelectorAll(".update-status-btn").forEach(btn => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const select = document.querySelector(`.status-select[data-id="${id}"]`);
      const newStatus = select.value;
      try {
        await window.Aster6API.updateHazardStatus(id, newStatus);
        const item = state.hazards.find(x => x.hazard_id === id);
        if (item) item.status = newStatus;
        renderAllViews();
        showToast(`HZ-${id} updated to "${newStatus.replace("_", " ")}"`);
      } catch (e) {
        showToast("Failed to update status: " + e.message);
      }
    });
  });
}

function exportCSV() {
  const rows = getFilteredHazards();
  const header = "hazard_id,tracker_id,hazard_type,detection_confidence,severity,risk_score,latitude,longitude,location_source,timestamp,status";
  const body = rows.map(h => `${h.hazard_id},${h.tracker_id},"${h.hazard_type}",${h.detection_confidence},${h.severity},${h.risk_score ?? ""},${h.latitude ?? ""},${h.longitude ?? ""},${h.location_source},${h.timestamp},${h.status}`);
  const blob = new Blob([[header, ...body].join("\n")], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "aster6-incident-report.csv";
  a.click();
  showToast("Incident report exported (CSV)");
}

function setupVideoUpload() {
  const fileInput = document.getElementById("video-file-input");
  fileInput.addEventListener("change", () => {
    document.getElementById("selected-video-name").textContent = fileInput.files[0]?.name || "No video selected yet";
  });

  document.querySelectorAll("[data-gps-mode]").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-gps-mode]").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      state.gpsMode = btn.dataset.gpsMode;
      const pill = document.getElementById("gps-mode-pill");
      pill.textContent = state.gpsMode === "gps" ? "Real GPS" : "Simulated";
      pill.className = `badge ${state.gpsMode === "gps" ? "badge-gps" : "badge-sim"}`;
    });
  });

  document.getElementById("start-upload-btn").addEventListener("click", async () => {
    const file = fileInput.files[0];
    const gpsFile = document.getElementById("gps-file-input").files[0];
    const msg = document.getElementById("upload-status-msg");
    if (!file) { msg.textContent = "Please select a video file first."; return; }

    document.getElementById("stage-validating").classList.add("active");
    document.getElementById("processing-bar").style.width = "35%";
    document.getElementById("processing-subtitle").textContent = "Status: Validating & uploading...";
    try {
      await window.Aster6API.uploadVideo(file, gpsFile, state.gpsMode);
      document.getElementById("stage-validating").classList.add("done");
      document.getElementById("stage-processing").classList.add("active");
      document.getElementById("processing-bar").style.width = "75%";
      setTimeout(() => {
        document.getElementById("stage-processing").classList.add("done");
        document.getElementById("stage-completed").classList.add("done");
        document.getElementById("processing-bar").style.width = "100%";
        document.getElementById("processing-subtitle").textContent = "Status: Completed";
        msg.textContent = `Uploaded "${file.name}" with source="${state.gpsMode}".`;
        showToast("Video upload complete");
      }, 900);
    } catch (e) {
      msg.textContent = "Upload error: " + e.message;
    }
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  initMaps();
  setupVideoUpload();

  document.querySelectorAll(".nav-item").forEach(a => {
    a.addEventListener("click", e => { e.preventDefault(); switchTab(a.dataset.tab); });
  });
  document.querySelectorAll("[data-jump-tab]").forEach(btn => {
    btn.addEventListener("click", () => switchTab(btn.dataset.jumpTab));
  });
  document.getElementById("header-upload-btn").addEventListener("click", () => switchTab("video"));
  document.getElementById("menu-toggle").addEventListener("click", () => document.getElementById("sidebar").classList.toggle("open"));

  try {
    state.data = await window.Aster6API.fetchDashboardData();
    state.hazards = state.data.hazards || [];

    if (!window.ASTER6_CONFIG.USE_MOCK_DATA) {
      document.getElementById("data-mode-badge").style.display = "none";
      document.getElementById("api-status-badge").innerHTML = '<span class="dot"></span> API Connected';
      document.getElementById("api-base-display").textContent = window.ASTER6_CONFIG.API_BASE_URL;
    }

    if (state.data.batch_info) {
      const b = state.data.batch_info;
      document.getElementById("page-subtitle").textContent =
        `Source: ${b.source_video} · ${b.total_frames} frames · ${b.total_detections.toLocaleString()} detections · ${b.unique_hazards} unique hazards · GPS unavailable`;
    }

    renderKPIs(state.data.summary);
    renderVehicleBars(state.data.vehicle_categories);
    renderSeverityDonut(state.data.severity_distribution);
    renderAllViews();
  } catch (err) {
    document.getElementById("api-status-badge").innerHTML = '<span class="dot" style="background:#ef4444"></span> API Offline';
    showToast("Failed to load dashboard data");
  }

  document.getElementById("global-search").addEventListener("input", e => { state.search = e.target.value; renderAllViews(); });
  document.getElementById("severity-filter").addEventListener("change", e => { state.severity = e.target.value; renderAllViews(); });
  document.getElementById("source-filter").addEventListener("change", e => { state.source = e.target.value; renderAllViews(); });
  document.getElementById("status-filter").addEventListener("change", e => { state.status = e.target.value; renderAllViews(); });
  document.querySelectorAll("[data-map-sev]").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-map-sev]").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      state.severity = btn.dataset.mapSev;
      renderAllViews();
    });
  });
  document.getElementById("export-csv-btn").addEventListener("click", exportCSV);
  document.getElementById("export-report-btn").addEventListener("click", exportCSV);
});
