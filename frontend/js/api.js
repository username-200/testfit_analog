// Thin fetch wrapper. API_BASE is same-origin by default so the app works
// behind any reverse proxy without extra configuration; override via
// window.API_BASE if the backend is served from a different origin.
const API_BASE = window.API_BASE || "/api";

const TOKEN_KEY = "tf_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export function isLoggedIn() {
  return !!getToken();
}

class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function request(method, path, { json, params, raw } = {}) {
  let url = API_BASE + path;
  if (params) {
    const qs = new URLSearchParams(params).toString();
    if (qs) url += (url.includes("?") ? "&" : "?") + qs;
  }
  const headers = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (json !== undefined) headers["Content-Type"] = "application/json";

  const resp = await fetch(url, {
    method,
    headers,
    body: json !== undefined ? JSON.stringify(json) : undefined,
  });

  if (resp.status === 204) return null;

  if (raw) {
    if (!resp.ok) throw new ApiError(`Request failed (${resp.status})`, resp.status);
    return resp;
  }

  const contentType = resp.headers.get("content-type") || "";
  const body = contentType.includes("application/json") ? await resp.json() : await resp.text();

  if (!resp.ok) {
    const detail = typeof body === "object" ? body.detail : body;
    const message = Array.isArray(detail)
      ? detail.map((d) => d.msg || JSON.stringify(d)).join("; ")
      : detail || `Request failed (${resp.status})`;
    throw new ApiError(message, resp.status, detail);
  }
  return body;
}

export const api = {
  get: (path, opts) => request("GET", path, opts),
  post: (path, json, opts) => request("POST", path, { ...opts, json }),
  put: (path, json, opts) => request("PUT", path, { ...opts, json }),
  del: (path, opts) => request("DELETE", path, opts),
  raw: (path, opts) => request("GET", path, { ...opts, raw: true }),
};

export { ApiError };
