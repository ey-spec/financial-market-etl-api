import type { ApiErrorEnvelope } from "@/types/api";

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details: unknown;
  public readonly requestId: string | null;

  constructor(
    message: string,
    opts: { status: number; code?: string; details?: unknown; requestId?: string | null },
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = opts.status;
    this.code = opts.code ?? "api_error";
    this.details = opts.details ?? null;
    this.requestId = opts.requestId ?? null;
  }
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";

export type QueryParamValue = string | number | boolean | null | undefined | string[];

export function buildQueryString(params?: Record<string, QueryParamValue>): string {
  if (!params) return "";
  const searchParams = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) {
      for (const item of value) {
        if (item !== undefined && item !== null && item !== "") {
          searchParams.append(key, String(item));
        }
      }
    } else {
      searchParams.set(key, String(value));
    }
  }
  const qs = searchParams.toString();
  return qs ? `?${qs}` : "";
}

export function buildApiUrl(path: string, params?: Record<string, QueryParamValue>): string {
  return `${API_BASE_URL}${path}${buildQueryString(params)}`;
}

export async function apiGet<T>(
  path: string,
  params?: Record<string, QueryParamValue>,
  signal?: AbortSignal,
): Promise<T> {
  const url = buildApiUrl(path, params);
  let response: Response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (err) {
    throw new ApiClientError("Unable to reach the backend API server.", {
      status: 0,
      code: "network_error",
      details: err instanceof Error ? err.message : String(err),
    });
  }

  if (!response.ok) {
    let parsed: ApiErrorEnvelope | null = null;
    try {
      parsed = (await response.json()) as ApiErrorEnvelope;
    } catch {
      parsed = null;
    }
    const errBody = parsed?.error;
    const fallbackMessage =
      response.status >= 500 && !errBody
        ? "Backend API server is unreachable (ensure FastAPI is running on port 8000)."
        : `Request failed with status ${response.status}`;
    throw new ApiClientError(errBody?.message || fallbackMessage, {
      status: response.status,
      code: errBody?.code || `http_${response.status}`,
      details: errBody?.details ?? null,
      requestId: errBody?.request_id ?? response.headers.get("X-Request-ID"),
    });
  }

  return (await response.json()) as T;
}
