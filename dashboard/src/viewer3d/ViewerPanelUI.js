import { escapeHtml } from "../formatters.js";
import {
  CAMERA_PRESETS,
  COMPONENT_LIST,
  COMPONENT_METADATA,
  DESIGN_DISCLAIMERS,
  ENCLOSURE_ENVIRONMENTS,
  PRODUCT_BRANDING,
} from "./componentsMetadata.js";
import { ProductViewer3D } from "./ProductViewer3D.js";

/**
 * Memastikan stylesheet viewer3d.css dimuat satu kali pada dokumen.
 */
function ensureViewerStylesheet(cssHref) {
  if (document.querySelector('link[data-viewer3d-css="true"]')) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = cssHref;
  link.dataset.viewer3dCss = "true";
  document.head.appendChild(link);
}

/**
 * Merender antarmuka Prototype 3D interaktif lengkap ke dalam kontainer DOM target.
 * Dipakai bersama oleh:
 * - Alternatif A: rute /product-preview di dalam Dashboard CNMS
 * - Alternatif B: halaman mandiri /product-3d-viewer tanpa perlu login
 *
 * @param {HTMLElement} container
 * @param {Object} options
 * @param {boolean} [options.standalone]
 * @param {string} [options.cssHref]
 * @param {string} [options.modelUrl]
 * @param {() => void} [options.onBackToDashboard]
 * @returns {{ destroy: () => void, viewer: ProductViewer3D }}
 */
export function mountProductViewerPanel(container, options = {}) {
  const standalone = Boolean(options.standalone);
  const cssHref = options.cssHref || "/src/viewer3d/viewer3d.css";
  const modelUrl = options.modelUrl || "/assets/models/cnms-device.glb";
  ensureViewerStylesheet(cssHref);

  const selectedInitial = COMPONENT_METADATA.inmp441_sensor;

  const backActionHtml = standalone
    ? `<a href="/" class="viewer3d-btn-ghost">← Masuk ke Dashboard CNMS</a>`
    : `<button type="button" id="v3d-back-dashboard" class="viewer3d-btn-ghost">← Kembali ke Overview</button>`;

  const openStandaloneHtml = standalone
    ? ""
    : `<a href="/product-3d-viewer/" target="_blank" rel="noopener noreferrer" class="viewer3d-btn-ghost">↗ Buka Viewer Mandiri</a>`;

  container.innerHTML = `
    <section class="viewer3d-shell" id="v3d-shell">
      <header class="viewer3d-hero">
        <div>
          <span class="viewer3d-hero-eyebrow">${escapeHtml(PRODUCT_BRANDING.stageBadge)}</span>
          ${standalone ? `<h1>${escapeHtml(PRODUCT_BRANDING.title)}</h1>` : `<h2>${escapeHtml(PRODUCT_BRANDING.title)}</h2>`}
          <p class="viewer3d-hero-sub">${escapeHtml(PRODUCT_BRANDING.subtitle)}</p>
        </div>
        <div class="viewer3d-hero-actions">
          <button type="button" id="v3d-fullscreen-btn" class="viewer3d-btn-ghost">⛶ Layar Penuh</button>
          ${openStandaloneHtml}
          ${backActionHtml}
        </div>
      </header>

      <div class="viewer3d-notice" role="note">
        <strong>Catatan Konsep Desain:</strong> Prototype visual 3D ini menampilkan perangkat node pemantau <strong>estimasi</strong> tingkat kebisingan (<em>bukan desain manufaktur final</em>). Komponen terpilih proyek (<strong>ESP32-DevKitC V4</strong> &amp; <strong>INMP441</strong>) dibedakan jelas dari bagian <strong>Usulan / Placeholder</strong>.
      </div>

      <div class="viewer3d-grid">
        <div class="viewer3d-stage-card">
          <div class="viewer3d-toolbar">
            <div class="viewer3d-segmented" role="group" aria-label="Mode rakitan 3D">
              <button type="button" class="viewer3d-seg-btn active" data-mode="assembled">Assembled</button>
              <button type="button" class="viewer3d-seg-btn" data-mode="exploded">Exploded View</button>
              <button type="button" class="viewer3d-seg-btn" data-mode="section">Potongan Internal</button>
            </div>

            <label class="viewer3d-slider-wrap">
              <span>Bongkar: <strong id="v3d-explode-pct">0%</strong></span>
              <input id="v3d-explode-slider" type="range" min="0" max="100" value="0" aria-label="Tingkat pemisahan komponen" />
            </label>

            <div class="viewer3d-tool-actions">
              <button type="button" id="v3d-labels-toggle" class="viewer3d-chip-btn active">Label: Aktif</button>
              <button type="button" id="v3d-autorotate-toggle" class="viewer3d-chip-btn">Putar Otomatis</button>
              <button type="button" id="v3d-reset-cam" class="viewer3d-chip-btn">Reset Kamera</button>
            </div>
          </div>

          <div class="viewer3d-presets-bar">
            <span class="viewer3d-presets-label">Sudut Kamera:</span>
            ${CAMERA_PRESETS.map(
              (p) =>
                `<button type="button" class="viewer3d-chip-btn v3d-preset-btn" data-preset="${escapeHtml(
                  p.id
                )}">${escapeHtml(p.label)}</button>`
            ).join("")}
          </div>

          <div class="viewer3d-canvas-wrap">
            <div id="v3d-canvas-mount" class="viewer3d-canvas-mount"></div>
            <div id="v3d-status-overlay" class="viewer3d-status-overlay">Memuat model 3D perangkat...</div>
          </div>

          <div class="viewer3d-hint-bar">
            <span>🖱️ Seret untuk putar 360° · Scroll untuk zoom · Klik komponen atau label untuk highlight &amp; detail</span>
            <div class="viewer3d-legend">
              <span><i class="viewer3d-dot-confirmed"></i>Komponen Terpilih Proyek</span>
              <span><i class="viewer3d-dot-proposed"></i>Usulan / Placeholder</span>
            </div>
          </div>
        </div>

        <aside class="viewer3d-inspector" aria-label="Inspeksi Komponen dan Desain">
          <div class="viewer3d-tabs" role="tablist">
            <button type="button" class="viewer3d-tab-btn active" data-tab="components" role="tab">Komponen</button>
            <button type="button" class="viewer3d-tab-btn" data-tab="environments" role="tab">Indoor vs Outdoor</button>
            <button type="button" class="viewer3d-tab-btn" data-tab="notes" role="tab">Batasan &amp; Sistem</button>
          </div>

          <div class="viewer3d-tab-body" id="v3d-tab-components">
            <div class="viewer3d-comp-list" id="v3d-comp-list">
              ${COMPONENT_LIST.map(
                (c) => `
                  <button type="button" class="viewer3d-comp-pill ${
                    c.id === selectedInitial.id ? "active" : ""
                  }" data-comp-id="${escapeHtml(c.id)}">
                    <i class="${c.status === "confirmed" ? "viewer3d-dot-confirmed" : "viewer3d-dot-proposed"}"></i>
                    ${escapeHtml(c.shortLabel)}
                  </button>
                `
              ).join("")}
            </div>
            <div id="v3d-detail-card" class="viewer3d-detail-card"></div>
          </div>

          <div class="viewer3d-tab-body hidden" id="v3d-tab-environments">
            ${ENCLOSURE_ENVIRONMENTS.map(
              (env) => `
                <article class="viewer3d-env-card">
                  <span class="viewer3d-status-tag ${env.id === "indoor" ? "confirmed" : "proposed"}">${escapeHtml(
                    env.badge
                  )}</span>
                  <h4 style="margin-top:0.45rem;">${escapeHtml(env.title)}</h4>
                  <p class="viewer3d-meta-row" style="margin:0.2rem 0 0.45rem;"><strong>Target Area:</strong> ${escapeHtml(
                    env.locations
                  )}</p>
                  <p class="viewer3d-meta-row" style="margin:0 0 0.45rem;">${escapeHtml(env.summary)}</p>
                  <ul class="viewer3d-notes-list">
                    ${env.specs.map((s) => `<li>${escapeHtml(s)}</li>`).join("")}
                  </ul>
                </article>
              `
            ).join("")}
          </div>

          <div class="viewer3d-tab-body hidden" id="v3d-tab-notes">
            <article class="viewer3d-env-card">
              <h4>Batasan Visualisasi &amp; Klaim Teknis</h4>
              <ul class="viewer3d-notes-list">
                ${DESIGN_DISCLAIMERS.map((d) => `<li>${escapeHtml(d)}</li>`).join("")}
              </ul>
            </article>
            <article class="viewer3d-env-card">
              <h4>Kesesuaian dengan Arsitektur Berjalan</h4>
              <ul class="viewer3d-notes-list">
                <li><strong>Firmware:</strong> ESP32 + I2S 48 kHz A-weighting biquad + LittleFS ring buffer offline + MQTT JSON v1.</li>
                <li><strong>Backend:</strong> FastAPI + subscriber MQTT (<code>paho-mqtt</code>) + PostgreSQL + evaluasi alert zona.</li>
                <li><strong>Dashboard:</strong> Visualisasi data <em>estimasi</em> Leq/Lmax/Lmin (label <code>DATA DUMMY</code> untuk simulator).</li>
              </ul>
            </article>
          </div>
        </aside>
      </div>
    </section>
  `;

  const shellEl = container.querySelector("#v3d-shell");
  const mountEl = container.querySelector("#v3d-canvas-mount");
  const statusOverlay = container.querySelector("#v3d-status-overlay");
  const detailCard = container.querySelector("#v3d-detail-card");
  const explodeSlider = container.querySelector("#v3d-explode-slider");
  const explodePct = container.querySelector("#v3d-explode-pct");
  const labelsToggle = container.querySelector("#v3d-labels-toggle");
  const autoRotateToggle = container.querySelector("#v3d-autorotate-toggle");
  const modeBtns = container.querySelectorAll(".viewer3d-seg-btn");
  const compPills = container.querySelectorAll(".viewer3d-comp-pill");

  function renderComponentDetail(meta) {
    const target = meta || selectedInitial;
    compPills.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.compId === target.id);
    });
    detailCard.innerHTML = `
      <span class="viewer3d-status-tag ${target.status}">${escapeHtml(target.statusLabel)}</span>
      <h3>${escapeHtml(target.name)}</h3>
      <div class="viewer3d-meta-row"><strong>Kategori:</strong> ${escapeHtml(target.category)}</div>
      <div class="viewer3d-meta-row"><strong>Dimensi:</strong> ${escapeHtml(target.dimensions)}</div>
      <div class="viewer3d-meta-row"><strong>Fungsi:</strong> ${escapeHtml(target.functionSummary)}</div>
      <div class="viewer3d-meta-row"><strong>Posisi di Casing:</strong> ${escapeHtml(target.placementNote)}</div>
      <ul class="viewer3d-notes-list">
        ${target.technicalNotes.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}
      </ul>
    `;
  }

  renderComponentDetail(selectedInitial);

  const viewer = new ProductViewer3D(mountEl, {
    modelUrl,
    onSelectComponent: (meta) => {
      renderComponentDetail(meta || selectedInitial);
    },
    onStatusChange: (status) => {
      if (status.type === "ready") {
        statusOverlay.classList.add("hidden");
        viewer.selectComponent(selectedInitial.id);
      } else if (status.type === "error") {
        statusOverlay.classList.remove("hidden");
        statusOverlay.classList.add("is-error");
        statusOverlay.textContent = status.message || "Gagal memuat visualisasi 3D.";
      } else {
        statusOverlay.classList.remove("hidden", "is-error");
        statusOverlay.textContent = status.message || "Memuat...";
      }
    },
  });

  const ok = viewer.init();
  if (!ok) {
    statusOverlay.classList.remove("hidden");
    statusOverlay.classList.add("is-error");
  }

  // Event mode Assembled / Exploded / Section
  modeBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.mode;
      modeBtns.forEach((b) => b.classList.toggle("active", b === btn));
      const pct = mode === "exploded" ? 100 : mode === "section" ? 8 : 0;
      explodeSlider.value = String(pct);
      explodePct.textContent = `${pct}%`;
      viewer.setViewMode(mode);
    });
  });

  // Slider Explode kontinyu
  explodeSlider.addEventListener("input", () => {
    const val = Number(explodeSlider.value);
    explodePct.textContent = `${val}%`;
    viewer.setExplodeProgress(val / 100);
    modeBtns.forEach((b) => {
      const activeMode = val > 2 ? "exploded" : "assembled";
      b.classList.toggle("active", b.dataset.mode === activeMode);
    });
  });

  // Toggle Label
  labelsToggle.addEventListener("click", () => {
    const next = !viewer.labelsEnabled;
    viewer.setLabelsEnabled(next);
    labelsToggle.classList.toggle("active", next);
    labelsToggle.textContent = next ? "Label: Aktif" : "Label: Mati";
  });

  // Toggle Auto-Rotate
  autoRotateToggle.addEventListener("click", () => {
    const next = !viewer.autoRotate;
    viewer.setAutoRotate(next);
    autoRotateToggle.classList.toggle("active", next);
  });

  // Reset Kamera
  container.querySelector("#v3d-reset-cam")?.addEventListener("click", () => {
    viewer.resetCamera();
  });

  // Preset Kamera
  container.querySelectorAll(".v3d-preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = btn.dataset.preset;
      if (preset === "exploded") {
        modeBtns.forEach((b) => b.classList.toggle("active", b.dataset.mode === "exploded"));
        explodeSlider.value = "100";
        explodePct.textContent = "100%";
        viewer.setViewMode("exploded");
      } else if (preset === "internal") {
        modeBtns.forEach((b) => b.classList.toggle("active", b.dataset.mode === "section"));
        explodeSlider.value = "8";
        explodePct.textContent = "8%";
        viewer.setViewMode("section");
      } else {
        viewer.setCameraPreset(preset);
      }
    });
  });

  // Pilih komponen dari daftar pill
  compPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      viewer.selectComponent(pill.dataset.compId);
    });
  });

  // Tab panel kanan
  const tabBtns = container.querySelectorAll(".viewer3d-tab-btn");
  const tabBodies = {
    components: container.querySelector("#v3d-tab-components"),
    environments: container.querySelector("#v3d-tab-environments"),
    notes: container.querySelector("#v3d-tab-notes"),
  };
  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetTab = btn.dataset.tab;
      tabBtns.forEach((b) => b.classList.toggle("active", b === btn));
      Object.entries(tabBodies).forEach(([key, el]) => {
        el?.classList.toggle("hidden", key !== targetTab);
      });
    });
  });

  // Fullscreen
  container.querySelector("#v3d-fullscreen-btn")?.addEventListener("click", () => {
    if (!document.fullscreenElement) {
      shellEl.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  });

  // Kembali ke Overview dashboard (Alternatif A)
  container.querySelector("#v3d-back-dashboard")?.addEventListener("click", () => {
    options.onBackToDashboard?.();
  });

  return {
    viewer,
    destroy: () => {
      viewer.dispose();
    },
  };
}
