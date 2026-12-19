let allHazards = [];
let mapInstance = null;
let markersLayer = null;
let currentSeverityFilter = "ALL";
let currentSearch = "";

async function loadDashboardData() {
  const cfg = window.ASTER6_CONFIG;
  try {
    if (cfg.USE_MOCK_DATA) {
      const res = await fetch(cfg.MOCK_DATA_URL);
      return await res.json();
    }
    const [summaryRes, hazardsRes] = await Promise.all([
      fetch(`${cfg.API_BASE_URL}/analytics/summary`),
      fetch(`${cfg.API_BASE_URL}/hazards`)
    ]);
    const summary = await summaryRes.json();
    const hazards = await hazardsRes.json();
    document.getElementById("data-mode-badge").style.display = "none";
    document.getElementById("api-status-badge").innerHTML = '<span class="dot"></span> API Connected';
    return {
      summary,
      vehicle_categories: summary.vehicle_categories || {},
      severity_distribution: summary.severity_distribution || { HIGH: 0, MEDIUM: 0, LOW: 0 },
      hazards
    };
  } catch (err) {
    console.error("Failed to load data:", err);
    document.getElementById("api-status-badge").innerHTML = '<span class="dot" style="background:#ef4444"></span> API Offline';
    return null;
  }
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
  const maxVal = Math.max(...Object.values(categories), 1);
  container.innerHTML = Object.entries(categories)
    .map(([name, count]) => `
      <div class="bar-row">
        <span class="bar-label">${name}</span>
        <div class="bar-track">
          <div class="bar-fill" style="width:${(count / maxVal) * 100}%"></div>
        </div>
        <span class="bar-count">${count.toLocaleString()}</span>
      </div>
    `).join("");
}

function renderSeverityChart(dist) {
  const total = dist.HIGH + dist.MEDIUM + dist.LOW || 1;
  new Chart(document.getElementById("severityChart"), {
    type: "doughnut",
    data: {
      labels: ["High", "Medium", "Low"],
      datasets: [{
        data: [dist.HIGH, dist.MEDIUM, dist.LOW],
        backgroundColor: ["#ef4444", "#f59e0b", "#10b981"],
        borderWidth: 0
      }]
    },
    options: { cutout: "68%", plugins: { legend: { display: false } } }
  });

  document.getElementById("severity-breakdown").innerHTML = `
    <div class="sev-line"><span><i class="legend-dot high"></i> High</span><strong>${dist.HIGH} (${Math.round((dist.HIGH / total) * 100)}%)</strong></div>
    <div class="sev-line"><span><i class="legend-dot medium"></i> Medium</span><strong>${dist.MEDIUM} (${Math.round((dist.MEDIUM / total) * 100)}%)</strong></div>
    <div class="sev-line"><span><i class="legend-dot low"></i> Low</span><strong>${dist.LOW} (${Math.round((dist.LOW / total) * 100)}%)</strong></div>
  `;
}

function initMap() {
  mapInstance = L.map("risk-map").setView([13.1986, 77.7066], 13);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(mapInstance);
  markersLayer = L.layerGroup().addTo(mapInstance);
}

function getFilteredHazards() {
  return allHazards.filter((h) => {
    const matchSev = currentSeverityFilter === "ALL" || h.severity === currentSeverityFilter;
    const q = currentSearch.toLowerCase();
    const matchSearch =
      !q ||
      String(h.hazard_id).includes(q) ||
      h.hazard_type.toLowerCase().includes(q) ||
      h.status.toLowerCase().includes(q);
    return matchSev && matchSearch;
  });
}

function renderMapAndTable() {
  const filtered = getFilteredHazards();
  document.getElementById("table-count").textContent = filtered.length;

  markersLayer.clearLayers();
  const colors = { HIGH: "#ef4444", MEDIUM: "#f59e0b", LOW: "#10b981" };
  const bounds = [];

  filtered.forEach((h) => {
    const marker = L.circleMarker([h.latitude, h.longitude], {
      radius: 9,
      fillColor: colors[h.severity] || "#2563eb",
      color: "#fff",
      weight: 2,
      fillOpacity: 0.9
    }).bindPopup(`
      <strong>HZ-${h.hazard_id} · ${h.hazard_type}</strong><br/>
      Severity: <b>${h.severity}</b><br/>
      Confidence: ${Math.round(h.detection_confidence * 100)}%<br/>
      Risk Score: <b>${h.risk_score}/100</b><br/>
      Source: ${h.location_source === "gps" ? "Real GPS" : "Simulated"}
    `);
    marker.addTo(markersLayer);
    bounds.push([h.latitude, h.longitude]);
  });

  if (bounds.length) mapInstance.fitBounds(bounds, { padding: [30, 30] });

  const tbody = document.getElementById("hazards-tbody");
  tbody.innerHTML = filtered.map((h) => `
    <tr>
      <td><strong>HZ-${h.hazard_id}</strong></td>
      <td>${h.hazard_type}</td>
      <td>
        <div class="conf-wrap">
          <span>${Math.round(h.detection_confidence * 100)}%</span>
          <div class="conf-bar"><span style="width:${Math.round(h.detection_confidence * 100)}%"></span></div>
        </div>
      </td>
      <td><span class="badge badge-${h.severity.toLowerCase()}">${h.severity}</span></td>
      <td><strong>${h.risk_score}</strong>/100</td>
      <td>${h.latitude.toFixed(4)}, ${h.longitude.toFixed(4)}</td>
      <td><span class="badge ${h.location_source === "gps" ? "badge-gps" : "badge-sim"}">${h.location_source === "gps" ? "GPS" : "Simulated"}</span></td>
      <td>${new Date(h.timestamp).toLocaleString()}</td>
      <td><span class="status-chip ${h.status}">${h.status.replace("_", " ")}</span></td>
    </tr>
  `).join("");
}

function exportCSV() {
  const rows = getFilteredHazards();
  const header = "hazard_id,hazard_type,detection_confidence,severity,risk_score,latitude,longitude,location_source,timestamp,status";
  const body = rows.map(h => `${h.hazard_id},"${h.hazard_type}",${h.detection_confidence},${h.severity},${h.risk_score},${h.latitude},${h.longitude},${h.location_source},${h.timestamp},${h.status}`);
  const blob = new Blob([[header, ...body].join("\n")], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "aster6-hazards.csv";
  a.click();
}

document.addEventListener("DOMContentLoaded", async () => {
  initMap();
  const data = await loadDashboardData();
  if (!data) return;

  allHazards = data.hazards;
  renderKPIs(data.summary);
  renderVehicleBars(data.vehicle_categories);
  renderSeverityChart(data.severity_distribution);
  renderMapAndTable();

  document.getElementById("global-search").addEventListener("input", (e) => {
    currentSearch = e.target.value;
    renderMapAndTable();
  });
  document.getElementById("table-search").addEventListener("input", (e) => {
    currentSearch = e.target.value;
    renderMapAndTable();
  });
  document.getElementById("severity-filter").addEventListener("change", (e) => {
    currentSeverityFilter = e.target.value;
    renderMapAndTable();
  });
  document.querySelectorAll("[data-map-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("[data-map-filter]").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      currentSeverityFilter = btn.dataset.mapFilter;
      renderMapAndTable();
    });
  });
  document.getElementById("export-btn").addEventListener("click", exportCSV);

  const modal = document.getElementById("upload-modal");
  document.getElementById("upload-btn").addEventListener("click", () => modal.classList.remove("hidden"));
  document.getElementById("close-modal").addEventListener("click", () => modal.classList.add("hidden"));
  document.getElementById("cancel-upload").addEventListener("click", () => modal.classList.add("hidden"));
  document.getElementById("start-upload-btn").addEventListener("click", () => {
    const file = document.getElementById("video-file-input").files[0];
    document.getElementById("upload-status").textContent = file
      ? `Selected "${file.name}". Ready to POST to ${window.ASTER6_CONFIG.API_BASE_URL}/upload-video when backend is live.`
      : "Please select a video file first.";
  });
});
