/** Request payload accepted by POST /api/v1/auth/register. */
export interface RegisterRequest {
  display_name: string;
  email: string;
  password: string;
}

/** Request payload accepted by POST /api/v1/auth/login. */
export interface LoginRequest {
  email: string;
  password: string;
}

/** Public user representation returned by the SHASHIN authentication API. */
export interface AuthUser {
  id: string;
  display_name: string;
  email: string;
  created_at: string;
}

/** Response returned by register, login, and /me. */
export interface AuthResponse {
  status: "success";
  user: AuthUser;
  csrf_token?: string;
}

/** Response returned by POST /api/v1/auth/logout. */
export interface LogoutResponse {
  status: "success";
  message: string;
}

/** FastAPI may return a string detail or a structured validation-error list. */
export interface ApiValidationIssue {
  loc?: Array<string | number>;
  msg?: string;
  type?: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

export interface ApiErrorResponse {
  detail?: string | ApiValidationIssue[];
}
