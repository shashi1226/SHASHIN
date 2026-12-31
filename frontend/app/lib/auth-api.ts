import type {
  ApiErrorResponse,
  ApiValidationIssue,
  AuthResponse,
  LoginRequest,
  LogoutResponse,
  RegisterRequest,
} from "@/app/types/auth";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "");
const AUTH_BASE_PATH = "/api/v1/auth";
let csrfTokenMemory: string | null = null;

/** CSRF token is non-authenticating and held in memory for cross-origin API calls. */
export function getCsrfToken(): string | null {
  return csrfTokenMemory;
}

function captureCsrfToken(response: AuthResponse): AuthResponse {
  csrfTokenMemory = typeof response.csrf_token === "string" ? response.csrf_token : null;
  return response;
}

/** Error raised when the authentication API returns a non-successful response. */
export class AuthApiError extends Error {
  readonly status: number;
  readonly detail: string | ApiValidationIssue[] | undefined;

  constructor(
    message: string,
    status: number,
    detail?: string | ApiValidationIssue[],
  ) {
    super(message);
    this.name = "AuthApiError";
    this.status = status;
    this.detail = detail;
  }
}

function getApiUrl(path: string): string {
  if (!API_BASE_URL) {
    throw new Error("NEXT_PUBLIC_API_URL is not configured");
  }

  return `${API_BASE_URL}${path}`;
}

function getValidationMessage(issues: ApiValidationIssue[]): string {
  return issues
    .map((issue) => issue.msg)
    .filter((message): message is string => Boolean(message))
    .join("; ");
}

async function handleApiResponse<T>(response: Response): Promise<T> {
  if (response.ok) {
    return (await response.json()) as T;
  }

  let errorBody: ApiErrorResponse | undefined;

  try {
    errorBody = (await response.json()) as ApiErrorResponse;
  } catch {
    // The server or an intermediary may return an empty or non-JSON error body.
  }

  const detail = errorBody?.detail;
  const message =
    typeof detail === "string"
      ? detail
      : Array.isArray(detail)
        ? getValidationMessage(detail) || `Request failed (${response.status}).`
        : `Request failed (${response.status}).`;

  throw new AuthApiError(message, response.status, detail);
}

/** Register a user. The backend sets the session and CSRF cookies on success. */
export async function register(
  payload: RegisterRequest,
): Promise<AuthResponse> {
  const response = await fetch(getApiUrl(`${AUTH_BASE_PATH}/register`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });

  return captureCsrfToken(await handleApiResponse<AuthResponse>(response));
}

/** Log in a user. The backend sets the session and CSRF cookies on success. */
export async function login(payload: LoginRequest): Promise<AuthResponse> {
  const response = await fetch(getApiUrl(`${AUTH_BASE_PATH}/login`), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(payload),
  });

  return captureCsrfToken(await handleApiResponse<AuthResponse>(response));
}

/** Log out using the CSRF token issued by the backend authentication response. */
export async function logout(): Promise<LogoutResponse> {
  const csrfToken = getCsrfToken();
  if (!csrfToken) {
    throw new AuthApiError(
      "The CSRF token is unavailable. Please refresh the page and try again.",
      403,
    );
  }

  const response = await fetch(getApiUrl(`${AUTH_BASE_PATH}/logout`), {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
    credentials: "include",
  });

  const result = await handleApiResponse<LogoutResponse>(response);
  csrfTokenMemory = null;
  return result;
}

/** Return the currently authenticated user, or throw on an invalid session. */
export async function getCurrentUser(): Promise<AuthResponse> {
  const response = await fetch(getApiUrl(`${AUTH_BASE_PATH}/me`), {
    method: "GET",
    credentials: "include",
  });

  return captureCsrfToken(await handleApiResponse<AuthResponse>(response));
}
