/**
 * Komponen grafik SVG responsif tanpa dependensi CDN eksternal untuk deret waktu Leq (estimasi).
 */

import { escapeHtml } from "./formatters.js";

/**
 * Menghasilkan markup SVG untuk deret waktu pengukuran atau kondisi kosong.
 * @param {Array<Object>} points - Array item terurut kronologis atau acak.
 * @param {Object} options - { thresholdDb, title }
 */
export function renderLeqSvgChart(points = [], options = {}) {
  const width = 760;
  const height = 270;
  const pad = { top: 24, right: 24, bottom: 38, left: 52 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  if (!Array.isArray(points) || points.length === 0) {
    return `
      <div class="empty-state" role="status">
        <strong>Belum ada data untuk grafik ini.</strong>
        <span>Jalankan simulator atau tunggu perangkat mengirim data pengukuran.</span>
      </div>
    `;
  }

  const sorted = [...points].sort((a, b) => {
    const ta = new Date(a.ts_utc || a.bucket_start_utc).getTime();
    const tb = new Date(b.ts_utc || b.bucket_start_utc).getTime();
    return ta - tb;
  });

  const values = sorted.map((p) => Number(p.leq_dba_est));
  const threshold = options.thresholdDb !== null && options.thresholdDb !== undefined
    ? Number(options.thresholdDb)
    : null;

  let minY = Math.min(...values, threshold ?? Infinity) - 5;
  let maxY = Math.max(...values, threshold ?? -Infinity) + 5;
  minY = Math.max(20, Math.floor(minY / 5) * 5);
  maxY = Math.min(120, Math.ceil(maxY / 5) * 5);
  if (maxY - minY < 10) {
    maxY = minY + 10;
  }

  const xForIndex = (i) => {
    if (sorted.length === 1) return pad.left + plotW / 2;
    return pad.left + (i / (sorted.length - 1)) * plotW;
  };
  const yForVal = (v) => pad.top + ((maxY - v) / (maxY - minY)) * plotH;

  // Garis grid horizontal
  const gridSteps = 4;
  let gridSvg = "";
  for (let s = 0; s <= gridSteps; s++) {
    const v = minY + ((maxY - minY) * s) / gridSteps;
    const y = yForVal(v).toFixed(1);
    gridSvg += `
      <line x1="${pad.left}" y1="${y}" x2="${width - pad.right}" y2="${y}" class="chart-grid" />
      <text x="${pad.left - 8}" y="${Number(y) + 4}" text-anchor="end" class="chart-axis-text">${v.toFixed(0)}</text>
    `;
  }

  // Garis ambang zona opsional
  let thresholdSvg = "";
  if (threshold !== null && threshold >= minY && threshold <= maxY) {
    const ty = yForVal(threshold).toFixed(1);
    thresholdSvg = `
      <line x1="${pad.left}" y1="${ty}" x2="${width - pad.right}" y2="${ty}" class="chart-threshold" />
      <text x="${width - pad.right}" y="${Number(ty) - 5}" text-anchor="end" class="chart-threshold-label">
        Ambang zona (TODO-VERIFY): ${threshold.toFixed(1)} dBA est.
      </text>
    `;
  }

  const coords = sorted.map((p, i) => ({
    x: xForIndex(i),
    y: yForVal(Number(p.leq_dba_est)),
    raw: p,
  }));

  const polylinePoints = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
  const dotsSvg = coords
    .map((c) => {
      const tsStr = c.raw.ts_utc || c.raw.bucket_start_utc || "";
      const simTag = c.raw.is_simulated ? " [DATA DUMMY]" : "";
      const titleText = `${Number(c.raw.leq_dba_est).toFixed(1)} dBA (estimasi, ${c.raw.calibration_status})${simTag} @ ${tsStr}`;
      return `<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="4" class="chart-dot"><title>${escapeHtml(titleText)}</title></circle>`;
    })
    .join("");

  const firstTs = sorted[0].ts_utc || sorted[0].bucket_start_utc;
  const lastTs = sorted[sorted.length - 1].ts_utc || sorted[sorted.length - 1].bucket_start_utc;
  const fmtTime = (iso) => {
    const d = new Date(iso);
    return Number.isNaN(d.getTime())
      ? ""
      : d.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
  };

  return `
    <svg viewBox="0 0 ${width} ${height}" class="leq-svg" role="img" aria-label="Grafik estimasi Leq dBA">
      ${gridSvg}
      ${thresholdSvg}
      <polyline fill="none" points="${polylinePoints}" class="chart-line" />
      ${dotsSvg}
      <text x="${pad.left}" y="${height - 10}" text-anchor="start" class="chart-axis-text">${escapeHtml(fmtTime(firstTs))}</text>
      <text x="${width - pad.right}" y="${height - 10}" text-anchor="end" class="chart-axis-text">${escapeHtml(fmtTime(lastTs))}</text>
      <text x="14" y="${pad.top + plotH / 2}" text-anchor="middle" transform="rotate(-90 14 ${pad.top + plotH / 2})" class="chart-axis-text">dBA (estimasi)</text>
    </svg>
  `;
}
