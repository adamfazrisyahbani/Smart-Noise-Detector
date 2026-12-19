/**
 * Klien HTTP REST API untuk backend CNMS dengan autentikasi JWT Bearer.
 */

const TOKEN_STORAGE_KEY = "cnms_jwt_token";

export class ApiError extends Error {
  constructor(status, message, detail = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredToken() {
  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY) || "";
}

export function setStoredToken(token) {
  if (token) {
    window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export function createApiClient({ getApiBase, onUnauthorized }) {
  async function request(path, options = {}) {
    const base = getApiBase();
    const token = getStoredToken();
    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    let response;
    try {
      response = await fetch(`${base}${path}`, {
        ...options,
        headers,
      });
    } catch (err) {
      throw new ApiError(0, "Gagal terhubung ke server backend. Periksa koneksi/API URL.", err);
    }

    if (response.status === 401) {
      if (onUnauthorized && path !== "/auth/login") {
        onUnauthorized();
      }
    }

    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json")
      ? await response.json().catch(() => null)
      : await response.text().catch(() => "");

    if (!response.ok) {
      const detail = typeof body === "object" && body !== null ? body.detail || JSON.stringify(body) : body;
      throw new ApiError(response.status, detail || `Permintaan gagal (HTTP ${response.status})`, detail);
    }
    return body;
  }

  function toQuery(params = {}) {
    const search = new URLSearchParams();
    for (const [key, val] of Object.entries(params)) {
      if (val !== undefined && val !== null && val !== "") {
        search.set(key, String(val));
      }
    }
    const qs = search.toString();
    return qs ? `?${qs}` : "";
  }

  return {
    login: (username, password) =>
      request("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      }),
    getMe: () => request("/auth/me"),
    getHealth: () => request("/health"),
    getDevices: () => request("/devices"),
    getDevice: (deviceRef) => request(`/devices/${encodeURIComponent(deviceRef)}`),
    updateDeviceCalibration: (deviceRef, payload) =>
      request(`/devices/${encodeURIComponent(deviceRef)}/calibration`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    getZones: () => request("/zones"),
    updateZoneThreshold: (zoneId, payload) =>
      request(`/zones/${encodeURIComponent(zoneId)}/threshold`, {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    getMeasurements: (params) => request(`/measurements${toQuery(params)}`),
    getAlerts: (params) => request(`/alerts${toQuery(params)}`),
  };
}
