let allHazards = [];
let mapInstance = null;
let markersLayer = null;
let currentSeverityFilter = "ALL";
let currentSearch = "";


async function loadDashboardData() {
  try {
    const data = await window.Aster6API.fetchDashboardData();

    document.getElementById("data-mode-badge").style.display = "none";
    document.getElementById("api-status-badge").innerHTML =
      '<span class="dot"></span> API Connected';

    return data;
  } catch (err) {
    console.error("Failed to load dashboard data:", err);

    document.getElementById("api-status-badge").innerHTML =
      '<span class="dot" style="background:#ef4444"></span> API Offline';

    return null;
  }
}


function renderKPIs(s) {
  const formatValue = (value) =>
    value === null || value === undefined
      ? "N/A"
      : Number(value).toLocaleString();

  document.getElementById("kpi-total-hazards").textContent =
    formatValue(s.total_hazards);

  document.getElementById("subtitle-count").textContent =
    formatValue(s.total_hazards);

  document.getElementById("kpi-high-risk").textContent =
    formatValue(s.high_risk_segments);

  document.getElementById("kpi-medium-risk").textContent =
    formatValue(s.medium_risk_segments);

  document.getElementById("kpi-low-risk").textContent =
    formatValue(s.low_risk_segments);

  document.getElementById("kpi-vehicles").textContent =
    formatValue(s.total_vehicles);

  document.getElementById("vehicle-total-pill").textContent =
    `${formatValue(s.total_vehicles)} vehicles`;

  document.getElementById("kpi-pedestrians").textContent =
    formatValue(s.pedestrians_detected);

  document.getElementById("kpi-alerts").textContent =
    formatValue(s.pedestrian_alerts);

  document.getElementById("kpi-density").textContent =
    s.traffic_density ?? "N/A";
}


function renderVehicleBars(categories = {}) {
  const container = document.getElementById("vehicle-bars");
  const entries = Object.entries(categories || {});

  if (!entries.length) {
    container.innerHTML =
      '<p class="card-sub">Vehicle detection data is not available in this batch.</p>';
    return;
  }

  const maxVal = Math.max(...entries.map(([, value]) => Number(value) || 0), 1);

  container.innerHTML = entries.map(([name, count]) => {
    const value = Number(count) || 0;

    return `
      <div class="bar-row">
        <span class="bar-label">${name}</span>
        <div class="bar-track">
          <div class="bar-fill" style="width:${(value / maxVal) * 100}%"></div>
        </div>
        <span class="bar-count">${value.toLocaleString()}</span>
      </div>
    `;
  }).join("");
}

function renderSeverityChart(dist = {}) {
  const high = Number(dist.HIGH) || 0;
  const medium = Number(dist.MEDIUM) || 0;
  const low = Number(dist.LOW) || 0;

  const total = high + medium + low;

  const canvas = document.getElementById("severityChart");

  if (!canvas) return;

  new Chart(canvas, {
    type: "doughnut",
    data: {
      labels: ["High", "Medium", "Low"],
      datasets: [{
        data: [high, medium, low],
        backgroundColor: ["#ef4444", "#f59e0b", "#10b981"],
        borderWidth: 0
      }]
    },
    options: {
      cutout: "68%",
      plugins: {
        legend: { display: false }
      }
    }
  });

  document.getElementById("severity-breakdown").innerHTML = `
    <div class="sev-line">
      <span><i class="legend-dot high"></i> High</span>
      <strong>${high} (${total ? Math.round(high / total * 100) : 0}%)</strong>
    </div>
    <div class="sev-line">
      <span><i class="legend-dot medium"></i> Medium</span>
      <strong>${medium} (${total ? Math.round(medium / total * 100) : 0}%)</strong>
    </div>
    <div class="sev-line">
      <span><i class="legend-dot low"></i> Low</span>
      <strong>${low} (${total ? Math.round(low / total * 100) : 0}%)</strong>
    </div>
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
    const matchSev =
      currentSeverityFilter === "ALL" ||
      h.severity === currentSeverityFilter;

    const q = currentSearch.toLowerCase();

    const hazardId = String(h.hazard_id);
    const displayId = hazardId.startsWith("HZ-")
      ? hazardId
      : `HZ-${hazardId}`;

    const matchSearch =
      !q ||
      displayId.toLowerCase().includes(q) ||
      hazardId.toLowerCase().includes(q) ||
      h.hazard_type.toLowerCase().includes(q) ||
      h.status.toLowerCase().includes(q);

    return matchSev && matchSearch;
  });
}

function renderMapAndTable() {
  const filtered = getFilteredHazards();
  document.getElementById("table-count").textContent = filtered.length;

  markersLayer.clearLayers();

  const colors = {
    HIGH: "#ef4444",
    MEDIUM: "#f59e0b",
    LOW: "#10b981"
  };

  const bounds = [];

  filtered.forEach((h) => {
    const hasCoordinates =
      Number.isFinite(Number(h.latitude)) &&
      Number.isFinite(Number(h.longitude)) &&
      h.latitude !== null &&
      h.longitude !== null;

    if (hasCoordinates) {
      const marker = L.circleMarker(
        [Number(h.latitude), Number(h.longitude)],
        {
          radius: 9,
          fillColor: colors[h.severity] || "#2563eb",
          color: "#fff",
          weight: 2,
          fillOpacity: 0.9
        }
      ).bindPopup(`
        <strong>HZ-${h.hazard_id} · ${h.hazard_type}</strong><br/>
        Severity: <b>${h.severity}</b><br/>
        Confidence: ${Math.round(h.detection_confidence * 100)}%<br/>
        Risk Score: <b>${h.risk_score ?? "N/A"}</b><br/>
        Location source: ${h.location_source}
      `);

      marker.addTo(markersLayer);
      bounds.push([Number(h.latitude), Number(h.longitude)]);
    }
  });

  if (bounds.length) {
    mapInstance.fitBounds(bounds, { padding: [30, 30] });
  }

  const tbody = document.getElementById("hazards-tbody");

  tbody.innerHTML = filtered.map((h) => {
    const confidence = Math.round(
      (Number(h.detection_confidence) || 0) * 100
    );

    const coordinates =
      h.latitude !== null &&
      h.longitude !== null &&
      Number.isFinite(Number(h.latitude)) &&
      Number.isFinite(Number(h.longitude))
        ? `${Number(h.latitude).toFixed(4)}, ${Number(h.longitude).toFixed(4)}`
        : "Unavailable";

    const riskScore = h.risk_score ?? "N/A";
    const source = h.location_source || "unavailable";
    const timestamp = h.timestamp
      ? new Date(h.timestamp).toLocaleString()
      : "Unavailable";

    return `
      <tr>
        <td><strong>HZ-${h.hazard_id}</strong></td>
        <td>${h.hazard_type}</td>
        <td>
          <div class="conf-wrap">
            <span>${confidence}%</span>
            <div class="conf-bar">
              <span style="width:${confidence}%"></span>
            </div>
          </div>
        </td>
        <td>
          <span class="badge badge-${String(h.severity).toLowerCase()}">
            ${h.severity}
          </span>
        </td>
        <td><strong>${riskScore}</strong></td>
        <td>${coordinates}</td>
        <td>${source}</td>
        <td>${timestamp}</td>
        <td>
          <span class="status-chip ${h.status}">
            ${String(h.status).replace("_", " ")}
          </span>
        </td>
      </tr>
    `;
  }).join("");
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

  if (data) {
    allHazards = data.hazards || [];
    renderKPIs(data.summary);
    renderVehicleBars(data.vehicle_categories);
    renderSeverityChart(data.severity_distribution);
    renderMapAndTable();
  } else {
    document.getElementById("vehicle-bars").innerHTML =
      '<p class="card-sub">Waiting for backend connection.</p>';

    document.getElementById("hazards-tbody").innerHTML =
      '<tr><td colspan="9">Backend unavailable. Hazard records could not be loaded.</td></tr>';
  }
  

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
  modal.addEventListener("click", (event) => {
  if (event.target === modal) {
    modal.classList.add("hidden");
  }
});
  document.getElementById("start-upload-btn").addEventListener("click", () => {
    const file = document.getElementById("video-file-input").files[0];
    document.getElementById("upload-status").textContent = file
      ? `Selected "${file.name}". Ready to POST to ${window.ASTER6_CONFIG.API_BASE_URL}/upload-video when backend is live.`
      : "Please select a video file first.";
  });
});
