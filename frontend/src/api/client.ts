const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export interface FieldError {
  field?: string;
  row?: number;
  message: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly details: FieldError[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** True when the server could not be reached at all (backend not running). */
  get isNetwork(): boolean {
    return this.status === 0;
  }

  /** True when the building access code is missing or wrong. */
  get isAuth(): boolean {
    return this.status === 401 || this.status === 403;
  }
}

function parseDetail(body: unknown): FieldError[] {
  if (!body || typeof body !== "object" || !("detail" in body)) return [];
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === "string") return [{ message: detail }];
  if (Array.isArray(detail)) {
    return detail.map((item) =>
      item && typeof item === "object" && "message" in item
        ? (item as FieldError)
        : { message: String(item) },
    );
  }
  return [];
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  token?: string | null;
  body?: unknown;
}

async function send(path: string, options: RequestOptions = {}): Promise<Response> {
  const { token, body, ...init } = options;
  const headers = new Headers(init.headers);
  if (!headers.has("Accept")) headers.set("Accept", "application/json");
  if (token) headers.set("X-Building-Token", token);

  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    payload = body;
  } else if (body !== undefined) {
    headers.set("Content-Type", "application/json");
    payload = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers, body: payload });
  } catch {
    throw new ApiError("Cannot reach the NeeruGuard server", 0);
  }

  if (!response.ok) {
    let details: FieldError[] = [];
    try {
      details = parseDetail(await response.json());
    } catch {
      // body was not JSON
    }
    // The Vite proxy answers 502/504 when the backend is not running.
    const status = response.status === 502 && details.length === 0 ? 0 : response.status;
    const message = details.map((d) => d.message).join("; ") || `Request failed (${response.status})`;
    throw new ApiError(message, status, details);
  }
  return response;
}

export async function requestJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await send(path, options);
  return (await response.json()) as T;
}

export async function requestBlob(path: string, options: RequestOptions = {}): Promise<{ blob: Blob; filename: string | null }> {
  const response = await send(path, { ...options, headers: { Accept: "*/*" } });
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  return { blob: await response.blob(), filename: match ? match[1] : null };
}

export function patchJson<T>(path: string, value: object, token?: string | null): Promise<T> {
  return requestJson<T>(path, { method: "PATCH", body: value, token });
}
