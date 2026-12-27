/**
 * Production-Grade Login & Session Verification Client.
 *
 * Designed to prevent perpetual loading states during backend restarts/cold starts
 * and eliminate stale authenticated navigation headers:
 * - Enforces a strict 15-second `AbortController` timeout on login requests.
 * - Provides a synchronous duplicate-submission lock (`LoginSubmissionGate`).
 * - Safely normalizes HTTP 400, 401, 403, 422, 429, and 5xx error responses
 *   (including FastAPI Pydantic validation arrays) without leaking secrets or internals.
 * - Validates JWT structure and `exp` timestamps before persisting or trusting sessions.
 * - Distinguishes authoritative `401/403` session rejection (clears session immediately)
 *   from transient `5xx/timeout/network` hiccups (preserves unexpired local token).
 */

import {
  ApiConfigurationError,
  type ResolveApiBaseOptions,
  resolveApiBaseUrl,
} from "./api-config.ts";
import { type AuthUser, inspectJwtToken } from "./auth/index.ts";
import {
  isStudentPathway,
  resolvePostAuthRedirect,
  type StudentPathway,
} from "./pathway-routing.ts";

export const LOGIN_REQUEST_TIMEOUT_MS = 15_000;
export const SESSION_VERIFY_TIMEOUT_MS = 8_000;

export type LoginErrorKind =
  | "timeout"
  | "unreachable"
  | "config_error"
  | "bad_request"
  | "invalid_credentials"
  | "forbidden"
  | "rate_limited"
  | "server_error"
  | "aborted";

export class LoginClientError extends Error {
  public readonly kind: LoginErrorKind;
  public readonly status: number;
  public readonly retryable: boolean;

  constructor(params: {
    kind: LoginErrorKind;
    message: string;
    status?: number;
    retryable?: boolean;
  }) {
    super(params.message);
    this.name = "LoginClientError";
    this.kind = params.kind;
    this.status = params.status ?? 0;
    this.retryable =
      params.retryable ??
      (params.kind === "timeout" ||
        params.kind === "unreachable" ||
        params.kind === "rate_limited" ||
        params.kind === "server_error");
  }
}

export class LoginSubmissionGate {
  private inFlight = false;

  public tryAcquire(): boolean {
    if (this.inFlight) return false;
    this.inFlight = true;
    return true;
  }

  public release(): void {
    this.inFlight = false;
  }

  public isLocked(): boolean {
    return this.inFlight;
  }
}

const UNSAFE_ERROR_PATTERNS = /traceback|sqlalchemy|psycopg|pg_catalog|password_hash|jwt_secret/i;

export function extractSafeApiErrorDetail(body: unknown, fallback: string): string {
  if (!body || typeof body !== "object") return fallback;
  const record = body as Record<string, unknown>;
  const detail = record.detail ?? record.message;

  if (typeof detail === "string" && detail.trim()) {
    const clean = detail.trim();
    if (UNSAFE_ERROR_PATTERNS.test(clean)) return fallback;
    return clean;
  }

  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    if (typeof first === "string" && first.trim()) {
      return first.trim();
    }
    if (first && typeof first === "object") {
      const msg = (first as Record<string, unknown>).msg;
      if (typeof msg === "string" && msg.trim()) {
        return msg.trim().replace(/^Value error,\s*/i, "");
      }
    }
  }

  return fallback;
}

export interface ServerAuthUserPayload {
  id: string;
  email: string;
  first_name?: string | null;
  last_name?: string | null;
  role?: string | null;
  preferred_language?: string | null;
  applicant_type?: StudentPathway | null;
}

export interface ServerAuthSessionPayload {
  authenticated: boolean;
  user?: ServerAuthUserPayload | null;
  has_profile: boolean;
  applicant_type?: StudentPathway | null;
  requires_pathway_selection?: boolean;
  portal_route?: string | null;
}

export interface LoginSuccessOutcome {
  accessToken: string;
  user: AuthUser;
  applicantType: StudentPathway | null;
  requiresPathwaySelection: boolean;
  destination: string;
}

export interface ExecuteLoginOptions {
  email: string;
  password: string;
  apiBaseUrl?: string;
  apiConfigOptions?: ResolveApiBaseOptions;
  timeoutMs?: number;
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
  nowMs?: number;
}

export async function executeLoginRequest(
  options: ExecuteLoginOptions
): Promise<LoginSuccessOutcome> {
  const emailNorm = (options.email || "").trim().toLowerCase();
  const password = options.password || "";

  if (!emailNorm || !emailNorm.includes("@")) {
    throw new LoginClientError({
      kind: "bad_request",
      status: 400,
      retryable: false,
      message: "Please enter a valid email address.",
    });
  }
  if (!password) {
    throw new LoginClientError({
      kind: "bad_request",
      status: 400,
      retryable: false,
      message: "Please enter your password.",
    });
  }

  let baseUrl: string;
  try {
    baseUrl =
      options.apiBaseUrl !== undefined
        ? resolveApiBaseUrl({ ...options.apiConfigOptions, envApiUrl: options.apiBaseUrl })
        : resolveApiBaseUrl(options.apiConfigOptions);
  } catch (err) {
    if (err instanceof ApiConfigurationError) {
      throw new LoginClientError({
        kind: "config_error",
        status: 0,
        retryable: false,
        message: err.message,
      });
    }
    throw err;
  }

  const fetchFn = options.fetchImpl ?? fetch;
  const timeoutMs = Math.max(100, options.timeoutMs ?? LOGIN_REQUEST_TIMEOUT_MS);

  const controller = new AbortController();
  let timedOut = false;
  let callerAborted = false;

  const onCallerAbort = () => {
    callerAborted = true;
    controller.abort();
  };

  if (options.signal) {
    if (options.signal.aborted) {
      throw new LoginClientError({
        kind: "aborted",
        status: 0,
        retryable: false,
        message: "Sign-in request was cancelled.",
      });
    }
    options.signal.addEventListener("abort", onCallerAbort, { once: true });
  }

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  let res: Response;
  try {
    res = await fetchFn(`${baseUrl}/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({ email: emailNorm, password }),
      signal: controller.signal,
    });
  } catch (err) {
    if (timedOut) {
      throw new LoginClientError({
        kind: "timeout",
        status: 0,
        retryable: true,
        message:
          "Sign-in timed out after 15 seconds. The authentication server may be waking up or restarting — please click Retry.",
      });
    }
    if (
      callerAborted ||
      (err instanceof Error && err.name === "AbortError" && options.signal?.aborted)
    ) {
      throw new LoginClientError({
        kind: "aborted",
        status: 0,
        retryable: false,
        message: "Sign-in request was cancelled.",
      });
    }
    throw new LoginClientError({
      kind: "unreachable",
      status: 0,
      retryable: true,
      message:
        "Unable to reach the UniGlobe authentication server. Please verify your internet connection or retry in a moment.",
    });
  } finally {
    clearTimeout(timer);
    if (options.signal) {
      options.signal.removeEventListener("abort", onCallerAbort);
    }
  }

  const body: unknown = await res.json().catch(() => null);

  if (!res.ok) {
    if (res.status === 401) {
      throw new LoginClientError({
        kind: "invalid_credentials",
        status: 401,
        retryable: false,
        message: extractSafeApiErrorDetail(body, "Invalid email or password."),
      });
    }
    if (res.status === 403) {
      throw new LoginClientError({
        kind: "forbidden",
        status: 403,
        retryable: false,
        message: extractSafeApiErrorDetail(body, "Account is inactive or suspended."),
      });
    }
    if (res.status === 400 || res.status === 422) {
      throw new LoginClientError({
        kind: "bad_request",
        status: res.status,
        retryable: false,
        message: extractSafeApiErrorDetail(
          body,
          "Please check your email address and password format."
        ),
      });
    }
    if (res.status === 429) {
      throw new LoginClientError({
        kind: "rate_limited",
        status: 429,
        retryable: true,
        message: extractSafeApiErrorDetail(
          body,
          "Too many sign-in attempts. Please wait a moment and try again."
        ),
      });
    }
    throw new LoginClientError({
      kind: "server_error",
      status: res.status,
      retryable: true,
      message:
        res.status >= 502 && res.status <= 504
          ? "The authentication service is restarting or temporarily unavailable. Please wait a few seconds and click Retry."
          : "An unexpected server error occurred while signing in. Please try again.",
    });
  }

  if (!body || typeof body !== "object") {
    throw new LoginClientError({
      kind: "server_error",
      status: res.status,
      retryable: true,
      message: "Received an invalid response from the authentication server. Please retry.",
    });
  }

  const data = body as Record<string, unknown>;
  const rawToken = typeof data.access_token === "string" ? data.access_token.trim() : "";
  const rawUser =
    data.user && typeof data.user === "object" ? (data.user as Record<string, unknown>) : null;

  const tokenInspection = inspectJwtToken(rawToken, {
    nowMs: options.nowMs,
    allowDevMockTokens: false,
  });

  if (
    !rawToken ||
    !tokenInspection.valid ||
    !rawUser ||
    typeof rawUser.id !== "string" ||
    !rawUser.id ||
    typeof rawUser.email !== "string" ||
    !rawUser.email
  ) {
    throw new LoginClientError({
      kind: "server_error",
      status: res.status,
      retryable: true,
      message: "Authentication response failed token validation. Please try again.",
    });
  }

  const rawPathway = data.applicant_type ?? rawUser.applicant_type;
  const applicantType: StudentPathway | null = isStudentPathway(rawPathway) ? rawPathway : null;
  const requiresPathwaySelection = Boolean(data.requires_pathway_selection);
  const role = typeof rawUser.role === "string" && rawUser.role ? rawUser.role : "student";
  const preferredLanguage =
    typeof rawUser.preferred_language === "string" && rawUser.preferred_language
      ? rawUser.preferred_language
      : undefined;

  const authUser: AuthUser = {
    id: rawUser.id,
    email: rawUser.email,
    firstName: typeof rawUser.first_name === "string" ? rawUser.first_name : undefined,
    lastName: typeof rawUser.last_name === "string" ? rawUser.last_name : undefined,
    role,
    preferredLanguage,
    applicantType,
    requiresPathwaySelection,
  };

  const destination = resolvePostAuthRedirect({
    role,
    applicantType,
    requiresPathwaySelection,
    portalRouteFromServer: typeof data.portal_route === "string" ? data.portal_route : null,
  });

  return {
    accessToken: rawToken,
    user: authUser,
    applicantType,
    requiresPathwaySelection,
    destination,
  };
}

export type SessionVerificationResult =
  | { status: "missing" }
  | {
      status: "invalid";
      reason: "expired_or_malformed_jwt" | "missing_user" | "rejected_by_server";
      httpStatus?: number;
    }
  | {
      status: "valid";
      session: ServerAuthSessionPayload;
      userPatch: Partial<AuthUser>;
      destination: string;
    }
  | {
      status: "unreachable";
      reason: "timeout" | "network" | "server_error" | "config_error";
    };

export interface VerifyStoredSessionOptions {
  rawToken: string | null | undefined;
  storedUser: AuthUser | null | undefined;
  apiBaseUrl?: string;
  apiConfigOptions?: ResolveApiBaseOptions;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
  nowMs?: number;
  allowDevMockTokens?: boolean;
  onClearInvalidSession?: () => void;
}

export async function verifyStoredSession(
  options: VerifyStoredSessionOptions
): Promise<SessionVerificationResult> {
  if (!options.rawToken && !options.storedUser) {
    return { status: "missing" };
  }

  if (!options.rawToken || !options.storedUser?.id || !options.storedUser?.email) {
    options.onClearInvalidSession?.();
    return { status: "invalid", reason: "missing_user" };
  }

  const check = inspectJwtToken(options.rawToken, {
    nowMs: options.nowMs,
    allowDevMockTokens: options.allowDevMockTokens,
  });
  if (!check.valid) {
    options.onClearInvalidSession?.();
    return { status: "invalid", reason: "expired_or_malformed_jwt" };
  }

  let baseUrl: string;
  try {
    baseUrl =
      options.apiBaseUrl !== undefined
        ? resolveApiBaseUrl({ ...options.apiConfigOptions, envApiUrl: options.apiBaseUrl })
        : resolveApiBaseUrl(options.apiConfigOptions);
  } catch {
    return { status: "unreachable", reason: "config_error" };
  }

  const fetchFn = options.fetchImpl ?? fetch;
  const timeoutMs = Math.max(100, options.timeoutMs ?? SESSION_VERIFY_TIMEOUT_MS);
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const cleanToken = options.rawToken.trim().replace(/^Bearer\s+/i, "").trim();

  let res: Response;
  try {
    res = await fetchFn(`${baseUrl}/session`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${cleanToken}`,
        Accept: "application/json",
      },
      signal: controller.signal,
    });
  } catch {
    return {
      status: "unreachable",
      reason: timedOut ? "timeout" : "network",
    };
  } finally {
    clearTimeout(timer);
  }

  if (res.status === 401 || res.status === 403) {
    options.onClearInvalidSession?.();
    return {
      status: "invalid",
      reason: "rejected_by_server",
      httpStatus: res.status,
    };
  }

  if (!res.ok) {
    return { status: "unreachable", reason: "server_error" };
  }

  const payload = (await res.json().catch(() => null)) as ServerAuthSessionPayload | null;
  if (!payload || !payload.authenticated || !payload.user?.id || !payload.user?.email) {
    options.onClearInvalidSession?.();
    return { status: "invalid", reason: "rejected_by_server", httpStatus: res.status };
  }

  const rawPw = payload.applicant_type ?? payload.user.applicant_type ?? null;
  const effectivePw: StudentPathway | null = isStudentPathway(rawPw) ? rawPw : null;
  const needsSelection = Boolean(payload.requires_pathway_selection);
  const role = payload.user.role || "student";

  const userPatch: Partial<AuthUser> = {
    id: payload.user.id,
    email: payload.user.email,
    firstName: payload.user.first_name ?? options.storedUser.firstName,
    lastName: payload.user.last_name ?? options.storedUser.lastName,
    role,
    applicantType: effectivePw,
    requiresPathwaySelection: needsSelection,
    preferredLanguage: payload.user.preferred_language ?? options.storedUser.preferredLanguage,
  };

  const destination = resolvePostAuthRedirect({
    role,
    applicantType: effectivePw,
    requiresPathwaySelection: needsSelection,
    portalRouteFromServer: payload.portal_route,
  });

  return {
    status: "valid",
    session: payload,
    userPatch,
    destination,
  };
}

export async function warmupAuthBackend(options: {
  apiConfigOptions?: ResolveApiBaseOptions;
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
} = {}): Promise<boolean> {
  let baseUrl: string;
  try {
    baseUrl = resolveApiBaseUrl(options.apiConfigOptions);
  } catch {
    return false;
  }
  const fetchFn = options.fetchImpl ?? fetch;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? 12_000);
  try {
    const res = await fetchFn(`${baseUrl}/health`, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    return res.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

const UNAUTHENTICATED_AUTH_PATHS = new Set([
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
]);

export function shouldShowAuthenticatedNavigation(params: {
  pathname: string | null | undefined;
  hasValidatedRealToken: boolean;
  isAuthenticated: boolean;
}): boolean {
  const cleanPath = (params.pathname || "").split("?")[0].split("#")[0].replace(/\/+$/, "") || "/";
  if (UNAUTHENTICATED_AUTH_PATHS.has(cleanPath)) {
    return false;
  }
  return Boolean(params.hasValidatedRealToken && params.isAuthenticated);
}
