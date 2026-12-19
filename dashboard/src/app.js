/**
 * Controller utama SPA Dashboard MVP CNMS (7 halaman MVP).
 */

import { createApiClient, getStoredToken, setStoredToken } from "./api.js";
import { renderLeqSvgChart } from "./charts.js";
import { getInitialApiBase, resolveApiBase } from "./config.js";
import {
  classifyDeviceAcousticState,
  escapeHtml,
  formatDbEstimate,
  formatTimestampLocal,
  getSimulatedBadgeText,
  summarizeByLocation,
} from "./formatters.js";
import { mountProductViewerPanel } from "./viewer3d/ViewerPanelUI.js";

const ROUTE_TITLES = {
  overview: "Overview Kampus",
  live: "Live Monitoring (Estimasi)",
  devices: "Daftar & Detail Perangkat",
  historical: "Data Historis (Estimasi)",
  alerts: "Alert Center",
  zones: "Pengaturan Zona & Ambang Batas",
  "product-preview": "Prototype Produk 3D",
};

const VALID_ROUTES = new Set(Object.keys(ROUTE_TITLES));

function resolveInitialRoute() {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  if (path === "/product-preview") return "product-preview";
  const hashRoute = window.location.hash.replace(/^#\/?/, "");
  if (VALID_ROUTES.has(hashRoute)) return hashRoute;
  return "overview";
}

const state = {
  apiBase: getInitialApiBase(),
  user: null,
  route: resolveInitialRoute(),
  selectedDeviceId: null,
  liveTimer: null,
  livePaused: false,
  activeViewerHandle: null,
  historicalFilters: {
    location_id: "",
    device_id: "",
    agg: "raw",
    start: "",
    end: "",
  },
  alertFilters: {
    status: "",
    alert_type: "",
    device_id: "",
  },
};

const api = createApiClient({
  getApiBase: () => state.apiBase,
  onUnauthorized: () => {
    stopLivePolling();
    destroyActiveViewer();
    setStoredToken("");
    state.user = null;
    showLogin("Sesi berakhir atau tidak valid. Silakan login kembali.");
  },
});

const els = {
  loginView: document.getElementById("login-view"),
  mainLayout: document.getElementById("main-layout"),
  loginForm: document.getElementById("login-form"),
  loginUsername: document.getElementById("login-username"),
  loginPassword: document.getElementById("login-password"),
  loginError: document.getElementById("login-error"),
  loginApiInfo: document.getElementById("login-api-info"),
  sidebar: document.getElementById("sidebar"),
  menuToggle: document.getElementById("menu-toggle"),
  userPill: document.getElementById("user-pill"),
  logoutBtn: document.getElementById("logout-btn"),
  pageTitle: document.getElementById("page-title"),
  healthPill: document.getElementById("health-pill"),
  refreshBtn: document.getElementById("refresh-btn"),
  viewContainer: document.getElementById("view-container"),
};

function stopLivePolling() {
  if (state.liveTimer !== null) {
    clearInterval(state.liveTimer);
    state.liveTimer = null;
  }
}

function destroyActiveViewer() {
  if (state.activeViewerHandle) {
    state.activeViewerHandle.destroy();
    state.activeViewerHandle = null;
  }
}

function renderLoading(message = "Memuat data...") {
  els.viewContainer.innerHTML = `<div class="loading-state" role="status">${escapeHtml(message)}</div>`;
}

function renderError(message) {
  els.viewContainer.innerHTML = `
    <div class="error-banner" role="alert">
      <span>${escapeHtml(message)}</span>
      <button id="retry-view-btn" type="button" class="btn btn-secondary btn-sm">Coba Lagi</button>
    </div>
  `;
  document.getElementById("retry-view-btn")?.addEventListener("click", () => renderActiveRoute());
}

function badgeDummy(isSimulated) {
  const txt = getSimulatedBadgeText(isSimulated);
  return txt ? `<span class="badge badge-dummy">${txt}</span>` : "";
}

function showLogin(errorMsg = "") {
  els.mainLayout.classList.add("hidden");
  els.loginView.classList.remove("hidden");
  if (errorMsg) {
    els.loginError.textContent = errorMsg;
    els.loginError.classList.remove("hidden");
  } else {
    els.loginError.classList.add("hidden");
  }
}

function showMainLayout() {
  els.loginView.classList.add("hidden");
  els.mainLayout.classList.remove("hidden");
  els.userPill.innerHTML = `
    <strong>${escapeHtml(state.user.username)}</strong>
    <span>(${escapeHtml(state.user.role)})</span>
  `;
}

async function refreshHealthPill() {
  try {
    const health = await api.getHealth();
    const ok = health.status === "ok" && health.db === "connected";
    els.healthPill.className = `status-pill ${ok ? "ok" : "warning"}`;
    els.healthPill.textContent = `API: ${health.db} | MQTT: ${health.mqtt}`;
  } catch {
    els.healthPill.className = "status-pill danger";
    els.healthPill.textContent = "API tidak terjangkau";
  }
}

function latestMeasurementsMap(measurements) {
  const map = {};
  for (const m of measurements) {
    if (!map[m.device_id]) {
      map[m.device_id] = m;
    }
  }
  return map;
}

async function renderOverview() {
  renderLoading("Memuat ringkasan lokasi, perangkat, dan alert...");
  const [devices, zones, activeAlerts, recentMeasurements] = await Promise.all([
    api.getDevices(),
    api.getZones(),
    api.getAlerts({ status: "active", limit: 200 }),
    api.getMeasurements({ agg: "raw", limit: 300 }),
  ]);

  const latestByDevice = latestMeasurementsMap(recentMeasurements);
  const summaries = summarizeByLocation({
    zones,
    devices,
    alerts: activeAlerts,
    latestByDevice,
  });

  const totalOnline = devices.filter((d) => d.status === "online").length;
  const totalOffline = devices.filter((d) => d.status === "offline").length;
  const anySimulated = recentMeasurements.some((m) => m.is_simulated) || activeAlerts.some((a) => a.is_simulated);

  const summaryHtml = `
    <section class="grid-cards">
      <div class="card">
        <h3>Perangkat Online / Offline</h3>
        <div class="metric-value">${totalOnline} Online · ${totalOffline} Offline</div>
        <div class="metric-sub">Total terdaftar: ${devices.length} perangkat</div>
      </div>
      <div class="card">
        <h3>Alert Aktif</h3>
        <div class="metric-value">${activeAlerts.length}</div>
        <div class="metric-sub">Status aktif memerlukan perhatian ${badgeDummy(anySimulated)}</div>
      </div>
      <div class="card">
        <h3>Cakupan Lokasi</h3>
        <div class="metric-value">${summaries.length} Lokasi</div>
        <div class="metric-sub">${zones.length} zona terkonfigurasi</div>
      </div>
    </section>
  `;

  if (summaries.length === 0) {
    els.viewContainer.innerHTML = `${summaryHtml}
      <div class="empty-state">
        <strong>Belum ada lokasi atau perangkat.</strong>
        <span>Jalankan <code>python -m app.seed</code> atau kirim data via simulator.</span>
      </div>`;
    return;
  }

  const locationCards = summaries
    .map((loc) => {
      const hasOffline = loc.offline_count > 0;
      const statusBadge = hasOffline
        ? `<span class="status-pill danger">● ${loc.offline_count} Offline</span>`
        : loc.online_count > 0
        ? `<span class="status-pill ok">▲ ${loc.online_count} Online</span>`
        : `<span class="status-pill neutral">○ Belum ada data</span>`;

      return `
        <article class="card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;">
            <h3>${escapeHtml(loc.location_name)}</h3>
            ${badgeDummy(loc.has_simulated_data)}
          </div>
          <p>${statusBadge}</p>
          <div class="metric-value">${escapeHtml(
            formatDbEstimate(loc.latest_leq_dba_est, loc.latest_calibration_status)
          )}</div>
          <div class="metric-sub">
            Online: ${loc.online_count} | Offline: ${loc.offline_count} | Alert aktif: ${loc.active_alert_count}
          </div>
        </article>
      `;
    })
    .join("");

  els.viewContainer.innerHTML = `${summaryHtml}<section class="grid-cards">${locationCards}</section>`;
}

async function renderLiveMonitoring() {
  renderLoading("Memuat grafik live monitoring...");
  const [devices, zones] = await Promise.all([api.getDevices(), api.getZones()]);
  if (devices.length === 0) {
    els.viewContainer.innerHTML = `
      <div class="empty-state">
        <strong>Belum ada perangkat untuk dipantau secara live.</strong>
        <span>Jalankan simulator atau hubungkan node ESP32 terlebih dahulu.</span>
      </div>`;
    return;
  }

  if (!state.selectedDeviceId || !devices.some((d) => d.device_id === state.selectedDeviceId)) {
    state.selectedDeviceId = devices[0].device_id;
  }

  const selectedDevice = devices.find((d) => d.device_id === state.selectedDeviceId);
  const zone = zones.find((z) => z.id === selectedDevice?.zone_id) || null;
  const rows = await api.getMeasurements({
    device_id: state.selectedDeviceId,
    agg: "raw",
    limit: 30,
  });

  const latest = rows[0] || null;
  const acousticState = classifyDeviceAcousticState(selectedDevice, latest, zone);

  const optionsHtml = devices
    .map(
      (d) =>
        `<option value="${escapeHtml(d.device_id)}" ${
          d.device_id === state.selectedDeviceId ? "selected" : ""
        }>${escapeHtml(d.device_id)} (${escapeHtml(d.zone_name || "Tanpa Zona")})</option>`
    )
    .join("");

  els.viewContainer.innerHTML = `
    <section class="card">
      <div class="filter-bar">
        <label class="field" style="min-width:240px;">
          <span>Pilih Perangkat</span>
          <select id="live-device-select">${optionsHtml}</select>
        </label>
        <button id="live-toggle-btn" type="button" class="btn btn-secondary">
          ${state.livePaused ? "▶ Lanjutkan Polling (5 dtk)" : "⏸ Jeda Polling"}
        </button>
        ${latest ? badgeDummy(latest.is_simulated) : ""}
      </div>
    </section>

    <section class="grid-cards">
      <div class="card">
        <h3>Status Perangkat &amp; Suara</h3>
        <p><span class="status-pill ${acousticState.tone}">${acousticState.icon} ${escapeHtml(acousticState.label)}</span></p>
        <div class="metric-sub">Terakhir terlihat: ${escapeHtml(formatTimestampLocal(selectedDevice.last_seen_at))}</div>
      </div>
      <div class="card">
        <h3>Leq Terbaru</h3>
        <div class="metric-value">${escapeHtml(
          formatDbEstimate(latest?.leq_dba_est, latest?.calibration_status || selectedDevice.calibration_status)
        )}</div>
        <div class="metric-sub">
          Lmin: ${latest ? `${Number(latest.lmin_dba_est).toFixed(1)} dBA (estimasi)` : "—"} ·
          Lmax: ${latest ? `${Number(latest.lmax_dba_est).toFixed(1)} dBA (estimasi)` : "—"}
        </div>
      </div>
    </section>

    <section class="card">
      <h3>Grafik Leq Estimasi Real-Time (${escapeHtml(state.selectedDeviceId)})</h3>
      <p class="muted-text">Kalibrasi perangkat: <strong>${escapeHtml(selectedDevice.calibration_status)}</strong> (offset: ${Number(selectedDevice.calibration_offset_db).toFixed(1)} dB).</p>
      ${renderLeqSvgChart(rows, { thresholdDb: zone?.noise_threshold_dba_est })}
    </section>
  `;

  document.getElementById("live-device-select")?.addEventListener("change", (ev) => {
    state.selectedDeviceId = ev.target.value;
    renderLiveMonitoring().catch((err) => renderError(err.message));
  });

  document.getElementById("live-toggle-btn")?.addEventListener("click", () => {
    state.livePaused = !state.livePaused;
    if (state.livePaused) {
      stopLivePolling();
    } else {
      startLivePolling();
    }
    renderLiveMonitoring().catch((err) => renderError(err.message));
  });
}

function startLivePolling() {
  stopLivePolling();
  if (state.livePaused) return;
  state.liveTimer = setInterval(() => {
    if (state.route === "live" && state.user) {
      renderLiveMonitoring().catch((err) => renderError(err.message));
    }
  }, 5000);
}

async function renderDevices() {
  renderLoading("Memuat daftar perangkat...");
  const [devices, zones, recentMeasurements] = await Promise.all([
    api.getDevices(),
    api.getZones(),
    api.getMeasurements({ agg: "raw", limit: 300 }),
  ]);

  if (devices.length === 0) {
    els.viewContainer.innerHTML = `
      <div class="empty-state">
        <strong>Belum ada perangkat terdaftar.</strong>
        <span>Perangkat akan terdaftar otomatis saat mengirim pesan MQTT pertama kali.</span>
      </div>`;
    return;
  }

  const latestByDevice = latestMeasurementsMap(recentMeasurements);
  const zoneMap = new Map(zones.map((z) => [z.id, z]));

  const rowsHtml = devices
    .map((d) => {
      const latest = latestByDevice[d.device_id] || null;
      const zone = zoneMap.get(d.zone_id) || null;
      const st = classifyDeviceAcousticState(d, latest, zone);
      return `
        <tr>
          <td>
            <strong>${escapeHtml(d.device_id)}</strong>
            ${latest ? badgeDummy(latest.is_simulated) : ""}
            <div class="muted-text">${escapeHtml(d.zone_name || "Tanpa Zona")} · ${escapeHtml(d.location_name || "—")}</div>
          </td>
          <td><span class="status-pill ${st.tone}">${st.icon} ${escapeHtml(st.label)}</span></td>
          <td>${escapeHtml(formatTimestampLocal(d.last_seen_at))}</td>
          <td>${latest ? `${latest.rssi} dBm` : "—"}</td>
          <td>
            <strong>${escapeHtml(d.calibration_status)}</strong>
            <div class="muted-text">Offset: ${Number(d.calibration_offset_db).toFixed(1)} dB</div>
          </td>
          <td>${escapeHtml(formatDbEstimate(latest?.leq_dba_est, d.calibration_status))}</td>
          <td>
            <button class="btn btn-secondary btn-sm view-device-btn" data-device-id="${escapeHtml(d.device_id)}" type="button">Detail</button>
          </td>
        </tr>
      `;
    })
    .join("");

  let detailHtml = "";
  if (state.selectedDeviceId && devices.some((d) => d.device_id === state.selectedDeviceId)) {
    const dev = await api.getDevice(state.selectedDeviceId);
    const history = await api.getMeasurements({ device_id: dev.device_id, agg: "raw", limit: 10 });
    const latestDev = history[0] || null;
    const isAdmin = state.user?.role === "admin";

    const calFormHtml = isAdmin
      ? `
        <form id="cal-form" class="filter-bar" style="margin-top:0.85rem;">
          <label class="field">
            <span>calibration_offset_db</span>
            <input id="cal-offset" type="number" step="0.1" min="-50" max="50" value="${Number(dev.calibration_offset_db).toFixed(1)}" required />
          </label>
          <label class="field">
            <span>Status Kalibrasi</span>
            <select id="cal-status">
              <option value="uncalibrated" ${dev.calibration_status === "uncalibrated" ? "selected" : ""}>uncalibrated</option>
              <option value="single_point" ${dev.calibration_status === "single_point" ? "selected" : ""}>single_point</option>
              <option value="validated" ${dev.calibration_status === "validated" ? "selected" : ""}>validated</option>
            </select>
          </label>
          <label class="field" style="flex:1;min-width:180px;">
            <span>Catatan Kalibrasi</span>
            <input id="cal-notes" type="text" placeholder="Contoh: uji banding SLM ruang baca" />
          </label>
          <button type="submit" class="btn btn-primary">Simpan Kalibrasi</button>
        </form>
        <div id="cal-feedback" style="margin-top:0.6rem;"></div>
      `
      : `<p class="muted-text"><em>Login sebagai admin untuk mengubah parameter kalibrasi perangkat.</em></p>`;

    detailHtml = `
      <section class="card" id="device-detail-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
          <h3>Detail Perangkat: ${escapeHtml(dev.device_id)} ${latestDev ? badgeDummy(latestDev.is_simulated) : ""}</h3>
          <span class="muted-text">Firmware: ${escapeHtml(dev.firmware_version || "—")} | Model: ${escapeHtml(dev.hardware_model)}</span>
        </div>
        <p class="muted-text">
          Nilai terbaru: <strong>${escapeHtml(formatDbEstimate(latestDev?.leq_dba_est, dev.calibration_status))}</strong>
          · Terakhir aktif: ${escapeHtml(formatTimestampLocal(dev.last_seen_at))}
        </p>
        ${calFormHtml}
      </section>
    `;
  }

  els.viewContainer.innerHTML = `
    <section class="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>Perangkat &amp; Lokasi</th>
            <th>Status</th>
            <th>Last Seen</th>
            <th>RSSI</th>
            <th>Kalibrasi</th>
            <th>Leq Terakhir</th>
            <th>Aksi</th>
          </tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </section>
    ${detailHtml}
  `;

  document.querySelectorAll(".view-device-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedDeviceId = btn.dataset.deviceId;
      renderDevices().catch((err) => renderError(err.message));
    });
  });

  document.getElementById("cal-form")?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const feedback = document.getElementById("cal-feedback");
    try {
      await api.updateDeviceCalibration(state.selectedDeviceId, {
        calibration_offset_db: Number(document.getElementById("cal-offset").value),
        calibration_status: document.getElementById("cal-status").value,
        notes: document.getElementById("cal-notes").value || null,
      });
      if (feedback) {
        feedback.innerHTML = `<div class="success-banner">Parameter kalibrasi diperbarui dan dicatat di log perawatan.</div>`;
      }
      setTimeout(() => renderDevices().catch((err) => renderError(err.message)), 500);
    } catch (err) {
      if (feedback) {
        feedback.innerHTML = `<div class="error-banner">${escapeHtml(err.message)}</div>`;
      }
    }
  });
}

async function renderHistorical() {
  renderLoading("Memuat data historis...");
  const [devices, zones] = await Promise.all([api.getDevices(), api.getZones()]);

  const locationsMap = new Map();
  for (const z of zones) {
    if (!locationsMap.has(z.location_id)) {
      locationsMap.set(z.location_id, z.location_name || `Lokasi #${z.location_id}`);
    }
  }

  const f = state.historicalFilters;
  const queryParams = {
    location_id: f.location_id || undefined,
    device_id: f.device_id || undefined,
    agg: f.agg || "raw",
    start: f.start ? new Date(f.start).toISOString() : undefined,
    end: f.end ? new Date(f.end).toISOString() : undefined,
    limit: 300,
  };
  const rows = await api.getMeasurements(queryParams);

  const locOptions = Array.from(locationsMap.entries())
    .map(([id, name]) => `<option value="${id}" ${String(id) === String(f.location_id) ? "selected" : ""}>${escapeHtml(name)}</option>`)
    .join("");
  const devOptions = devices
    .map((d) => `<option value="${escapeHtml(d.device_id)}" ${d.device_id === f.device_id ? "selected" : ""}>${escapeHtml(d.device_id)}</option>`)
    .join("");

  const rowsTable =
    rows.length === 0
      ? `<div class="empty-state"><strong>Tidak ada data historis pada filter ini.</strong><span>Coba ubah rentang waktu atau pilih perangkat lain.</span></div>`
      : `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Waktu (Lokal)</th>
                <th>Perangkat</th>
                <th>Leq (Estimasi)</th>
                <th>Lmin – Lmax (Estimasi)</th>
                <th>Penanda</th>
              </tr>
            </thead>
            <tbody>
              ${rows
                .slice(0, 100)
                .map((r) => {
                  const ts = r.ts_utc || r.bucket_start_utc;
                  return `
                    <tr>
                      <td>${escapeHtml(formatTimestampLocal(ts))}</td>
                      <td>${escapeHtml(r.device_id)}</td>
                      <td>${escapeHtml(formatDbEstimate(r.leq_dba_est, r.calibration_status))}</td>
                      <td>${Number(r.lmin_dba_est).toFixed(1)} – ${Number(r.lmax_dba_est).toFixed(1)} dBA (estimasi)</td>
                      <td>${badgeDummy(r.is_simulated)}</td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `;

  els.viewContainer.innerHTML = `
    <section class="card">
      <form id="hist-filter-form" class="filter-bar">
        <label class="field">
          <span>Lokasi</span>
          <select id="hist-location">
            <option value="">Semua Lokasi</option>
            ${locOptions}
          </select>
        </label>
        <label class="field">
          <span>Perangkat</span>
          <select id="hist-device">
            <option value="">Semua Perangkat</option>
            ${devOptions}
          </select>
        </label>
        <label class="field">
          <span>Agregasi</span>
          <select id="hist-agg">
            <option value="raw" ${f.agg === "raw" ? "selected" : ""}>Mentah (Interval)</option>
            <option value="minute" ${f.agg === "minute" ? "selected" : ""}>Per Menit (Leq Energi)</option>
            <option value="hour" ${f.agg === "hour" ? "selected" : ""}>Per Jam (Leq Energi)</option>
          </select>
        </label>
        <label class="field">
          <span>Mulai</span>
          <input id="hist-start" type="datetime-local" value="${escapeHtml(f.start)}" />
        </label>
        <label class="field">
          <span>Selesai</span>
          <input id="hist-end" type="datetime-local" value="${escapeHtml(f.end)}" />
        </label>
        <button type="submit" class="btn btn-primary">Terapkan Filter</button>
      </form>
    </section>

    <section class="card">
      <h3>Grafik Historis Estimasi Leq</h3>
      ${renderLeqSvgChart(rows)}
    </section>

    <section class="card">
      <h3>Tabel Data (${rows.length} baris ditampilkan maks. 100)</h3>
      ${rowsTable}
    </section>
  `;

  document.getElementById("hist-filter-form")?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    state.historicalFilters = {
      location_id: document.getElementById("hist-location").value,
      device_id: document.getElementById("hist-device").value,
      agg: document.getElementById("hist-agg").value,
      start: document.getElementById("hist-start").value,
      end: document.getElementById("hist-end").value,
    };
    renderHistorical().catch((err) => renderError(err.message));
  });
}

async function renderAlerts() {
  renderLoading("Memuat daftar peringatan (Alert Center)...");
  const af = state.alertFilters;
  const alerts = await api.getAlerts({
    status: af.status || undefined,
    alert_type: af.alert_type || undefined,
    device_id: af.device_id || undefined,
    limit: 200,
  });

  const bodyHtml =
    alerts.length === 0
      ? `<div class="empty-state"><strong>Tidak ada alert yang cocok dengan filter.</strong><span>Kondisi terpantau aman atau belum ada kejadian tercatat.</span></div>`
      : `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Waktu Picu</th>
                <th>Perangkat</th>
                <th>Tipe</th>
                <th>Status</th>
                <th>Pesan</th>
                <th>Penanda</th>
              </tr>
            </thead>
            <tbody>
              ${alerts
                .map((a) => {
                  const statusTone = a.status === "active" ? "danger" : "ok";
                  const statusIcon = a.status === "active" ? "▲" : "✓";
                  return `
                    <tr>
                      <td>${escapeHtml(formatTimestampLocal(a.triggered_at))}</td>
                      <td><strong>${escapeHtml(a.device_id)}</strong></td>
                      <td><code>${escapeHtml(a.alert_type)}</code></td>
                      <td><span class="status-pill ${statusTone}">${statusIcon} ${escapeHtml(a.status)}</span></td>
                      <td>${escapeHtml(a.message)}</td>
                      <td>${badgeDummy(a.is_simulated)}</td>
                    </tr>
                  `;
                })
                .join("")}
            </tbody>
          </table>
        </div>
      `;

  els.viewContainer.innerHTML = `
    <section class="card">
      <form id="alert-filter-form" class="filter-bar">
        <label class="field">
          <span>Status</span>
          <select id="alert-status">
            <option value="">Semua</option>
            <option value="active" ${af.status === "active" ? "selected" : ""}>active</option>
            <option value="resolved" ${af.status === "resolved" ? "selected" : ""}>resolved</option>
          </select>
        </label>
        <label class="field">
          <span>Tipe Alert</span>
          <select id="alert-type">
            <option value="">Semua Tipe</option>
            <option value="threshold_exceeded" ${af.alert_type === "threshold_exceeded" ? "selected" : ""}>threshold_exceeded</option>
            <option value="device_offline" ${af.alert_type === "device_offline" ? "selected" : ""}>device_offline</option>
            <option value="sensor_frozen" ${af.alert_type === "sensor_frozen" ? "selected" : ""}>sensor_frozen</option>
          </select>
        </label>
        <button type="submit" class="btn btn-primary">Filter Alert</button>
      </form>
    </section>
    <section class="card">${bodyHtml}</section>
  `;

  document.getElementById("alert-filter-form")?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    state.alertFilters.status = document.getElementById("alert-status").value;
    state.alertFilters.alert_type = document.getElementById("alert-type").value;
    renderAlerts().catch((err) => renderError(err.message));
  });
}

async function renderZones() {
  renderLoading("Memuat pengaturan zona dan ambang batas...");
  const zones = await api.getZones();
  const isAdmin = state.user?.role === "admin";

  if (zones.length === 0) {
    els.viewContainer.innerHTML = `
      <div class="empty-state">
        <strong>Belum ada zona terkonfigurasi.</strong>
        <span>Jalankan <code>python -m app.seed</code> untuk membuat zona awal placeholder.</span>
      </div>`;
    return;
  }

  const cardsHtml = zones
    .map((z) => {
      const formControls = isAdmin
        ? `
          <form class="zone-threshold-form stack-form" data-zone-id="${z.id}" style="margin-top:0.75rem;">
            <div class="filter-bar">
              <label class="field">
                <span>Ambang Estimasi (dBA)</span>
                <input name="noise_threshold_dba_est" type="number" step="0.5" min="20" max="120" value="${z.noise_threshold_dba_est ?? 55}" required />
              </label>
              <label class="field">
                <span>Durasi N Menit</span>
                <input name="consecutive_minutes_n" type="number" min="1" max="60" value="${z.consecutive_minutes_n}" required />
              </label>
              <label class="field">
                <span>Cooldown (Menit)</span>
                <input name="cooldown_minutes" type="number" min="0" max="1440" value="${z.cooldown_minutes}" required />
              </label>
            </div>
            <label class="field">
              <span>Catatan Acuan Zona</span>
              <input name="threshold_note" type="text" value="${escapeHtml(z.threshold_note)}" required />
            </label>
            <div>
              <button type="submit" class="btn btn-primary btn-sm">Simpan Ambang Zona</button>
            </div>
            <div class="zone-feedback"></div>
          </form>
        `
        : `<p class="muted-text"><em>Mode baca-saja (peran viewer). Hubungi admin untuk mengubah ambang batas zona.</em></p>`;

      return `
        <article class="card">
          <h3>${escapeHtml(z.location_name || "Lokasi")} — ${escapeHtml(z.name)}</h3>
          <div class="metric-value">
            ${z.noise_threshold_dba_est !== null ? `${Number(z.noise_threshold_dba_est).toFixed(1)} dBA (estimasi)` : "Belum disetel"}
          </div>
          <div class="metric-sub">
            Durasi pemicu: ${z.consecutive_minutes_n} menit berturut-turut · Cooldown: ${z.cooldown_minutes} menit
          </div>
          <p class="muted-text" style="margin-top:0.4rem;">Catatan: <strong>${escapeHtml(z.threshold_note)}</strong></p>
          ${formControls}
        </article>
      `;
    })
    .join("");

  els.viewContainer.innerHTML = `
    <div class="card">
      <p class="muted-text" style="margin:0;">
        Ambang batas bersifat <strong>per zona</strong> (bukan satu angka global). Nilai awal berstatus placeholder <code>TODO-VERIFY</code> dan bukan klaim kepatuhan regulasi lingkungan (seperti KepMenLH 48/1996).
      </p>
    </div>
    <section class="grid-cards">${cardsHtml}</section>
  `;

  document.querySelectorAll(".zone-threshold-form").forEach((form) => {
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const zoneId = form.dataset.zoneId;
      const feedback = form.querySelector(".zone-feedback");
      try {
        await api.updateZoneThreshold(zoneId, {
          noise_threshold_dba_est: Number(form.elements.noise_threshold_dba_est.value),
          consecutive_minutes_n: Number(form.elements.consecutive_minutes_n.value),
          cooldown_minutes: Number(form.elements.cooldown_minutes.value),
          threshold_note: form.elements.threshold_note.value,
        });
        if (feedback) {
          feedback.innerHTML = `<div class="success-banner">Ambang zona berhasil disimpan.</div>`;
        }
      } catch (err) {
        if (feedback) {
          feedback.innerHTML = `<div class="error-banner">${escapeHtml(err.message)}</div>`;
        }
      }
    });
  });
}

function renderProductPreview() {
  destroyActiveViewer();
  state.activeViewerHandle = mountProductViewerPanel(els.viewContainer, {
    standalone: false,
    onBackToDashboard: () => {
      state.route = "overview";
      if (window.location.pathname === "/product-preview") {
        window.history.pushState({}, "", "/");
      }
      renderActiveRoute();
    },
  });
}

async function renderActiveRoute() {
  stopLivePolling();
  destroyActiveViewer();
  els.pageTitle.textContent = ROUTE_TITLES[state.route] || "CNMS Dashboard";
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.route === state.route);
  });

  try {
    if (state.route === "overview") await renderOverview();
    else if (state.route === "live") {
      await renderLiveMonitoring();
      startLivePolling();
    } else if (state.route === "devices") await renderDevices();
    else if (state.route === "historical") await renderHistorical();
    else if (state.route === "alerts") await renderAlerts();
    else if (state.route === "zones") await renderZones();
    else if (state.route === "product-preview") renderProductPreview();
  } catch (err) {
    renderError(err?.message || "Terjadi kesalahan saat memuat halaman.");
  }
}

function bindEvents() {
  els.menuToggle.addEventListener("click", () => {
    els.sidebar.classList.toggle("open");
  });

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.route = btn.dataset.route;
      els.sidebar.classList.remove("open");
      const targetPath = state.route === "product-preview" ? "/product-preview" : "/";
      if (window.location.pathname !== targetPath) {
        window.history.pushState({}, "", targetPath);
      }
      renderActiveRoute();
    });
  });

  window.addEventListener("popstate", () => {
    state.route = resolveInitialRoute();
    if (state.user) {
      renderActiveRoute();
    }
  });

  els.refreshBtn.addEventListener("click", () => {
    refreshHealthPill();
    renderActiveRoute();
  });

  els.logoutBtn.addEventListener("click", () => {
    stopLivePolling();
    destroyActiveViewer();
    setStoredToken("");
    state.user = null;
    showLogin();
  });

  els.loginForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    els.loginError.classList.add("hidden");
    try {
      const res = await api.login(
        els.loginUsername.value.trim(),
        els.loginPassword.value
      );
      setStoredToken(res.access_token);
      state.user = res.user;
      els.loginPassword.value = "";
      showMainLayout();
      await refreshHealthPill();
      await renderActiveRoute();
    } catch (err) {
      showLogin(err?.message || "Login gagal.");
    }
  });
}

async function bootstrap() {
  bindEvents();
  state.apiBase = await resolveApiBase();
  els.loginApiInfo.textContent = `Endpoint API aktif: ${state.apiBase}`;

  const token = getStoredToken();
  if (!token) {
    showLogin();
    return;
  }

  try {
    state.user = await api.getMe();
    showMainLayout();
    await refreshHealthPill();
    await renderActiveRoute();
  } catch {
    setStoredToken("");
    showLogin();
  }
}

bootstrap();
