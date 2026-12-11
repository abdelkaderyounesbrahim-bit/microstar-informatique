let csrfToken: string | null = null;
let csrfPromise: Promise<string> | null = null;

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : "Request failed");
    this.status = status;
    this.detail = detail;
  }
}

export async function getCsrfToken(force = false): Promise<string> {
  if (csrfToken && !force) return csrfToken;
  if (csrfPromise && !force) return csrfPromise;
  csrfPromise = fetch("/api/v1/session", { credentials: "include", cache: "no-store" })
    .then(async (response) => {
      if (!response.ok) throw new ApiError(response.status, await response.json().catch(() => null));
      const data = (await response.json()) as { csrf_token: string; };
      csrfToken = data.csrf_token;
      return data.csrf_token;
    })
    .finally(() => { csrfPromise = null; });
  return csrfPromise;
}

export function resetCsrfToken() { csrfToken = null; csrfPromise = null; }

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers || {});
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS") {
    headers.set("X-CSRF-Token", await getCsrfToken());
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`/api/v1${path}`, { ...init, method, headers, credentials: "include", cache: "no-store" });
  if (!response.ok) {
    const data = await response.json().catch(() => ({ detail: response.statusText }));
    if (response.status === 401 && !path.includes("/admin/login")) {
      // Let route guards decide whether to redirect; never silently retry a mutation.
    }
    throw new ApiError(response.status, data.detail ?? data);
  }
  if (response.status === 204) return undefined as T;
  const type = response.headers.get("content-type") || "";
  if (type.includes("application/pdf")) return (await response.blob()) as T;
  const data = await response.json();
  // Login regenerates the session and CSRF token; keep the new token in sync.
  if (data && typeof data.csrf_token === "string") csrfToken = data.csrf_token;
  return data as T;
}

export async function downloadPdf(path: string, filename: string) {
  const response = await fetch(`/api/v1${path}`, { credentials: "include", cache: "no-store" });
  if (!response.ok) throw new ApiError(response.status, await response.json().catch(() => null));
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}
