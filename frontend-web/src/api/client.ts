const rawApiBase = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api").trim().replace(/\/$/, "");
const API_BASE = rawApiBase.endsWith("/api") ? rawApiBase : `${rawApiBase}/api`;

export class ApiError extends Error {
  constructor(public status: number, public body: unknown) {
    super(extractMessage(body) || `Error HTTP ${status}`);
    this.name = "ApiError";
  }
}

function extractMessage(body: unknown): string {
  if (typeof body === "string") return body;
  if (body && typeof body === "object") {
    const data = body as Record<string, unknown>;
    if (typeof data.detail === "string") return data.detail;
    return Object.entries(data)
      .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : String(value)}`)
      .join(" · ");
  }
  return "";
}

function clearSession() {
  sessionStorage.removeItem("capricho.access");
  sessionStorage.removeItem("capricho.refresh");
  window.dispatchEvent(new Event("capricho:auth-expired"));
}

async function refreshAccessToken(): Promise<string | null> {
  const refresh = sessionStorage.getItem("capricho.refresh");
  if (!refresh) return null;
  try {
    const response = await fetch(`${API_BASE}/auth/token/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (!response.ok) return null;
    const data = (await response.json()) as { access: string };
    sessionStorage.setItem("capricho.access", data.access);
    return data.access;
  } catch {
    return null;
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (init.body && !isFormData && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const access = sessionStorage.getItem("capricho.access");
  if (access) headers.set("Authorization", `Bearer ${access}`);

  let response: Response;
  const url = `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
  try {
    response = await fetch(url, {
      ...init,
      headers,
    });
  } catch (err) {
    const detail = err instanceof Error ? err.message : String(err);
    throw new Error(`No se pudo conectar con el backend (${url}): ${detail}`);
  }

  if (response.status === 401 && retry && access && !path.includes("/auth/token")) {
    const renewed = await refreshAccessToken();
    if (renewed) return apiRequest<T>(path, init, false);
    clearSession();
  }
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  const body = text ? parseBody(text) : null;
  if (!response.ok) throw new ApiError(response.status, body);
  return body as T;
}

function parseBody(text: string): unknown {
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

export async function apiList<T>(path: string): Promise<T[]> {
  const result = await apiRequest<T[] | { results: T[] }>(path);
  return Array.isArray(result) ? result : result.results;
}

export function jsonBody(value: unknown): string {
  return JSON.stringify(value);
}

export function money(value: string | number): string {
  return new Intl.NumberFormat("es-PE", { style: "currency", currency: "PEN" }).format(Number(value));
}

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat("es-PE", { dateStyle: "short", timeStyle: "short" }).format(new Date(value));
}
