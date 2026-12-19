import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  classifyDeviceAcousticState,
  formatDbEstimate,
  getSimulatedBadgeText,
  summarizeByLocation,
} from "../src/formatters.js";
import { renderLeqSvgChart } from "../src/charts.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DASHBOARD_DIR = path.resolve(__dirname, "..");

test("formatDbEstimate selalu menyertakan label estimasi dan status kalibrasi", () => {
  const txt = formatDbEstimate(52.34, "uncalibrated");
  assert.equal(txt, "52.3 dBA (estimasi, kalibrasi: uncalibrated)");

  const emptyTxt = formatDbEstimate(null, "single_point");
  assert.match(emptyTxt, /estimasi/);
  assert.match(emptyTxt, /single_point/);
});

test("getSimulatedBadgeText menampilkan DATA DUMMY saat is_simulated true", () => {
  assert.equal(getSimulatedBadgeText(true), "DATA DUMMY");
  assert.equal(getSimulatedBadgeText(false), "");
});

test("classifyDeviceAcousticState membedakan tegas Offline vs Online Sunyi", () => {
  const offline = classifyDeviceAcousticState(
    { status: "offline" },
    { leq_dba_est: 40.0 },
    { noise_threshold_dba_est: 55.0 }
  );
  assert.equal(offline.code, "offline");
  assert.match(offline.label, /Offline/i);

  const quiet = classifyDeviceAcousticState(
    { status: "online" },
    { leq_dba_est: 41.2 },
    { noise_threshold_dba_est: 55.0 }
  );
  assert.equal(quiet.code, "quiet");
  assert.match(quiet.label, /Sunyi/i);

  const noisy = classifyDeviceAcousticState(
    { status: "online" },
    { leq_dba_est: 65.0 },
    { noise_threshold_dba_est: 55.0 }
  );
  assert.equal(noisy.code, "noisy");
  assert.match(noisy.label, /Melebihi Ambang/i);
});

test("summarizeByLocation menghitung online, offline, alert aktif, dan flag DATA DUMMY", () => {
  const summary = summarizeByLocation({
    zones: [{ id: 1, location_id: 10, location_name: "Perpustakaan", name: "Ruang Baca" }],
    devices: [
      {
        device_id: "cnms-sim-lib-01",
        location_id: 10,
        location_name: "Perpustakaan",
        status: "online",
        calibration_status: "uncalibrated",
      },
      {
        device_id: "cnms-sim-lib-02",
        location_id: 10,
        location_name: "Perpustakaan",
        status: "offline",
        calibration_status: "uncalibrated",
      },
    ],
    alerts: [{ device_id: "cnms-sim-lib-02", status: "active", is_simulated: true }],
    latestByDevice: {
      "cnms-sim-lib-01": {
        leq_dba_est: 43.5,
        calibration_status: "uncalibrated",
        is_simulated: true,
      },
    },
  });

  assert.equal(summary.length, 1);
  assert.equal(summary[0].online_count, 1);
  assert.equal(summary[0].offline_count, 1);
  assert.equal(summary[0].active_alert_count, 1);
  assert.equal(summary[0].has_simulated_data, true);
  assert.equal(summary[0].latest_leq_dba_est, 43.5);
});

test("renderLeqSvgChart menangani data kosong maupun deret waktu SVG", () => {
  const emptyHtml = renderLeqSvgChart([]);
  assert.match(emptyHtml, /empty-state/);

  const svgHtml = renderLeqSvgChart(
    [
      {
        ts_utc: "2026-01-01T03:00:00Z",
        leq_dba_est: 46.2,
        calibration_status: "uncalibrated",
        is_simulated: true,
      },
      {
        ts_utc: "2026-01-01T03:01:00Z",
        leq_dba_est: 62.5,
        calibration_status: "uncalibrated",
        is_simulated: true,
      },
    ],
    { thresholdDb: 55.0 }
  );
  assert.match(svgHtml, /<svg/);
  assert.match(svgHtml, /polyline/);
  assert.match(svgHtml, /DATA DUMMY/);
  assert.match(svgHtml, /TODO-VERIFY/);
});

test("guardrail UI: tidak mengandung kata terlarang 'akurat' atau 'sesuai standar'", () => {
  const filesToCheck = [
    path.join(DASHBOARD_DIR, "index.html"),
    path.join(DASHBOARD_DIR, "src", "app.js"),
    path.join(DASHBOARD_DIR, "src", "formatters.js"),
    path.join(DASHBOARD_DIR, "src", "charts.js"),
  ];
  for (const filePath of filesToCheck) {
    const content = fs.readFileSync(filePath, "utf-8").toLowerCase();
    assert.equal(
      content.includes("akurat"),
      false,
      `Kata terlarang 'akurat' ditemukan di ${filePath}`
    );
    assert.equal(
      content.includes("sesuai standar"),
      false,
      `Frasa terlarang 'sesuai standar' ditemukan di ${filePath}`
    );
  }
});
