/**
 * Penentuan URL dasar REST API secara otomatis untuk mode Docker Nginx (/api)
 * maupun pengembangan lokal langsung ke FastAPI (http://127.0.0.1:8000).
 */

const STORAGE_KEY_API_BASE = "cnms_api_base";

export function getInitialApiBase() {
  if (typeof window !== "undefined") {
    if (window.__CNMS_API_BASE__) {
      return String(window.__CNMS_API_BASE__).replace(/\/$/, "");
    }
    const saved = window.localStorage?.getItem(STORAGE_KEY_API_BASE);
    if (saved) {
      return saved.replace(/\/$/, "");
    }
    // Di Docker Compose Nginx, port 80/3000 mem-proxy /api -> backend:8000
    const port = window.location?.port;
    if (port === "5173") {
      return "http://127.0.0.1:8000";
    }
  }
  return "/api";
}

export async function resolveApiBase() {
  const initial = getInitialApiBase();
  const candidates = initial === "/api" ? ["/api", "http://127.0.0.1:8000", "http://localhost:8000"] : [initial];

  for (const base of candidates) {
    try {
      const resp = await fetch(`${base}/health`, { method: "GET" });
      const contentType = resp.headers.get("content-type") || "";
      if (resp.ok && contentType.includes("application/json")) {
        const data = await resp.json();
        if (data && data.service === "cnms-backend") {
          return base;
        }
      }
    } catch {
      // Coba kandidat berikutnya bila tidak terjangkau
    }
  }
  return initial;
}
