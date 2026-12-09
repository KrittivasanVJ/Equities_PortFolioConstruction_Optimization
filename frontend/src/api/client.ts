/**
 * The one place that talks to the API.
 *
 * Every request goes through `request`, which adds the session token, and turns every kind
 * of failure into an `ApiError` whose message can be shown to the user as it is.
 */
import type {
  Analysis,
  AnalysisRequest,
  CodeTopic,
  Meta,
  Session,
  SourceCode,
  User,
} from "./types";

const BASE_URL = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Turn FastAPI's error body into one readable sentence. */
export function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    // Validation errors: [{ msg: "Value error, These do not look like ticker symbols: ..." }]
    const first = detail[0] as { msg?: string };
    if (first.msg) return first.msg.replace(/^Value error, /, "");
  }
  if (status === 401) return "Please sign in again.";
  return "The server could not complete the request. Please try again.";
}

let accessToken: string | null = null;
let onUnauthorized: (() => void) | null = null;

/** Called by the auth layer whenever the session changes. */
export function setAccessToken(token: string | null): void {
  accessToken = token;
}

/** Called by the auth layer: what to do when the server says the session is no longer valid. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

async function request<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }

  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && accessToken) onUnauthorized?.();
    throw new ApiError(response.status, errorMessage(payload, response.status));
  }
  return payload as T;
}

export const api = {
  signIn: (email: string, password: string) =>
    request<Session>("POST", "/api/auth/sign-in", { email, password }),
  openReviewLink: (token: string) => request<Session>("POST", "/api/auth/review", { token }),
  me: () => request<User>("GET", "/api/auth/me"),
  meta: () => request<Meta>("GET", "/api/meta"),
  analyse: (body: AnalysisRequest) => request<Analysis>("POST", "/api/analysis", body),
  /** The server's own source code for one step of the analysis (for the code windows). */
  source: (topic: CodeTopic) => request<SourceCode>("GET", `/api/source/${topic}`),
};
