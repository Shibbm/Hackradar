const BASE = ((import.meta.env.VITE_API_URL as string | undefined) || "https://hackradar-backend.onrender.com").replace(/\/$/, "");
const TOKEN_KEY = "hr-token";

export class ApiError extends Error {
  status: number;
  fields: { field: string; message: string }[];
  constructor(status: number, message: string, fields: { field: string; message: string }[] = []) {
    super(message);
    this.status = status;
    this.fields = fields;
  }
}

export const tokenStore = {
  get: () => { try { return localStorage.getItem(TOKEN_KEY); } catch { return null; } },
  set: (t: string | null) => {
    try { if (t) localStorage.setItem(TOKEN_KEY, t); else localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ }
  },
};

type Query = Record<string, string | number | boolean | string[] | undefined | null>;

export function qs(params: Query = {}): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => sp.append(k, x));
    else sp.append(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

export async function api<T>(path: string, opts: { method?: string; body?: unknown; query?: Query; raw?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}${qs(opts.query)}`, {
      method: opts.method ?? "GET", headers, body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Can't reach the HackRadar API. Check your connection or that the backend is running.");
  }
  if (res.status === 401 && token) tokenStore.set(null);
  if (!res.ok) {
    let msg = res.statusText || "Request failed";
    let fields: { field: string; message: string }[] = [];
    try {
      const j = await res.json();
      if (typeof j.detail === "string") msg = j.detail;
      if (Array.isArray(j.errors)) fields = j.errors;
      if (typeof j.error === "string") msg = j.error;
    } catch { /* not json */ }
    throw new ApiError(res.status, msg, fields);
  }
  if (res.status === 204) return undefined as T;
  if (opts.raw) return (await res.blob()) as T;
  return res.json() as Promise<T>;
}
