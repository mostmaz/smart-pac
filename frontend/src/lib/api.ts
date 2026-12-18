"use client";

export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public detail?: Record<string, unknown>) {
    super(message);
  }
}

export function getToken() {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem("smartpac_token");
}

export function setSession(token: string | null, user?: unknown) {
  if (token) {
    sessionStorage.setItem("smartpac_token", token);
    sessionStorage.setItem("smartpac_user", JSON.stringify(user));
  } else {
    sessionStorage.removeItem("smartpac_token");
    sessionStorage.removeItem("smartpac_user");
  }
}

export function getUser(): { id: string; full_name: string; role: string; username: string } | null {
  if (typeof window === "undefined") return null;
  const u = sessionStorage.getItem("smartpac_user");
  return u ? JSON.parse(u) : null;
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let body = init.body;
  if (init.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(init.json);
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers, body });
  if (res.status === 401 && typeof window !== "undefined" && !path.startsWith("/api/auth/login")) {
    setSession(null);
    window.location.href = "/login";
  }
  if (!res.ok) {
    let detail: { code?: string; message?: string } & Record<string, unknown> = {};
    try {
      detail = (await res.json()).detail ?? {};
    } catch {}
    throw new ApiError(res.status, detail.code ?? "error", detail.message ?? res.statusText, detail);
  }
  const ct = res.headers.get("content-type") ?? "";
  return (ct.includes("application/json") ? res.json() : res.blob()) as Promise<T>;
}

/** Opens the tab synchronously (inside the click) so popup blockers allow it, then loads the PDF.
 *  Falls back to a download if the tab could not be opened. */
export async function openPdf(path: string) {
  const w = window.open("", "_blank");
  try {
    const url = URL.createObjectURL(await api<Blob>(path));
    if (w) w.location.href = url;
    else Object.assign(document.createElement("a"), { href: url, download: "PAC.pdf" }).click();
  } catch (e) {
    w?.close();
    throw e;
  }
}
