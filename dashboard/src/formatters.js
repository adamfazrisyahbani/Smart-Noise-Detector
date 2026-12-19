/**
 * Fungsi pemformatan dan aturan tampilan sesuai cnms-guardrails & dashboard-ui-standards.
 * Seluruh fungsi di file ini murni (tanpa ketergantungan DOM) agar mudah diuji unit.
 */

export const CALIBRATION_LABELS = {
  uncalibrated: "uncalibrated (belum dikalibrasi)",
  single_point: "single_point (kalibrasi 1 titik)",
  validated: "validated (tervalidasi uji)",
};

/**
 * Memformat angka dB wajib disertai label "estimasi" dan status kalibrasi perangkat.
 */
export function formatDbEstimate(value, calibrationStatus = "uncalibrated") {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return `— dBA (estimasi, kalibrasi: ${calibrationStatus || "uncalibrated"})`;
  }
  const num = Number(value).toFixed(1);
  const statusText = calibrationStatus || "uncalibrated";
  return `${num} dBA (estimasi, kalibrasi: ${statusText})`;
}

/**
 * Mengembalikan badge teks untuk data simulasi agar tidak tertukar dengan data lapangan.
 */
export function getSimulatedBadgeText(isSimulated) {
  return isSimulated ? "DATA DUMMY" : "";
}

/**
 * Membedakan secara tegas kondisi perangkat "Offline" vs kondisi suara "Sunyi" saat online.
 */
export function classifyDeviceAcousticState(device, latestMeasurement = null, zone = null) {
  if (!device || device.status === "offline") {
    return {
      code: "offline",
      icon: "●",
      label: "Offline (tidak ada data terbaru)",
      tone: "danger",
    };
  }
  if (device.status !== "online") {
    return {
      code: "unknown",
      icon: "○",
      label: "Belum mengirim data",
      tone: "muted",
    };
  }
  if (!latestMeasurement || latestMeasurement.leq_dba_est === undefined || latestMeasurement.leq_dba_est === null) {
    return {
      code: "online_no_sample",
      icon: "▲",
      label: "Online (menunggu sampel)",
      tone: "neutral",
    };
  }

  const leq = Number(latestMeasurement.leq_dba_est);
  const threshold = zone?.noise_threshold_dba_est;

  if (threshold !== null && threshold !== undefined && leq > Number(threshold)) {
    return {
      code: "noisy",
      icon: "▲",
      label: "Online — Melebihi Ambang Zona (estimasi)",
      tone: "warning",
    };
  }
  if (leq < 48.0) {
    return {
      code: "quiet",
      icon: "▼",
      label: "Online — Sunyi (estimasi)",
      tone: "ok",
    };
  }
  return {
    code: "normal",
    icon: "■",
    label: "Online — Normal (estimasi)",
    tone: "ok",
  };
}

/**
 * Merangkum status perangkat, alert aktif, dan nilai terbaru per lokasi untuk halaman Overview.
 */
export function summarizeByLocation({ zones = [], devices = [], alerts = [], latestByDevice = {} }) {
  const groups = new Map();

  const ensureGroup = (locId, locName) => {
    const key = locId ?? "unassigned";
    if (!groups.has(key)) {
      groups.set(key, {
        location_id: locId ?? null,
        location_name: locName || "Belum Ditempatkan ke Lokasi",
        zones: [],
        devices: [],
        online_count: 0,
        offline_count: 0,
        unknown_count: 0,
        active_alert_count: 0,
        has_simulated_data: false,
        latest_leq_dba_est: null,
        latest_calibration_status: "uncalibrated",
      });
    }
    return groups.get(key);
  };

  for (const zone of zones) {
    const group = ensureGroup(zone.location_id, zone.location_name);
    group.zones.push(zone);
  }

  const deviceLocationMap = new Map();
  for (const dev of devices) {
    const group = ensureGroup(dev.location_id, dev.location_name);
    group.devices.push(dev);
    deviceLocationMap.set(dev.device_id, group);

    if (dev.status === "online") {
      group.online_count += 1;
    } else if (dev.status === "offline") {
      group.offline_count += 1;
    } else {
      group.unknown_count += 1;
    }

    const latest = latestByDevice[dev.device_id];
    if (latest) {
      if (latest.is_simulated) {
        group.has_simulated_data = true;
      }
      if (group.latest_leq_dba_est === null || Number(latest.leq_dba_est) > group.latest_leq_dba_est) {
        group.latest_leq_dba_est = Number(latest.leq_dba_est);
        group.latest_calibration_status = latest.calibration_status || dev.calibration_status;
      }
    }
  }

  for (const alert of alerts) {
    if (alert.status !== "active") continue;
    const group = deviceLocationMap.get(alert.device_id);
    if (group) {
      group.active_alert_count += 1;
      if (alert.is_simulated) {
        group.has_simulated_data = true;
      }
    }
  }

  return Array.from(groups.values());
}

export function formatTimestampLocal(isoStr) {
  if (!isoStr) return "—";
  const date = new Date(isoStr);
  if (Number.isNaN(date.getTime())) return String(isoStr);
  return date.toLocaleString("id-ID", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function escapeHtml(text) {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
