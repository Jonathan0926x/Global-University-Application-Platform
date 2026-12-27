/**
 * Authentication Provider Abstraction (Client-Side)
 *
 * Supports real JWT email/password sessions (stored in localStorage) and Clerk mode,
 * with dev-only mock fallback strictly restricted to non-production local dev/tests.
 *
 * Security Guarantees:
 * - Never trusts a cached user object alone without a structurally valid, unexpired token.
 * - Automatically purges expired or malformed JWTs on read so stale authenticated navigation
 *   cannot persist after token expiry or partial storage state.
 */

export interface AuthUser {
  id: string;
  email: string;
  firstName?: string;
  lastName?: string;
  role: string;
  preferredLanguage?: string;
  applicantType?: "first_year" | "transfer" | null;
  requiresPathwaySelection?: boolean;
}

export interface AuthSession {
  isAuthenticated: boolean;
  user: AuthUser | null;
  token: string | null;
}

export interface JwtInspectionResult {
  valid: boolean;
  isExpired: boolean;
  expMs: number | null;
  sub: string | null;
  role: string | null;
  isDevMock: boolean;
}

const TOKEN_KEY = "uniglobe_access_token";
const USER_KEY = "uniglobe_auth_user";
const AUTH_CHANGE_EVENT = "uniglobe-auth-change";

// Development/test-only mock session (never used in production builds)
export const mockDevSession: AuthSession = {
  isAuthenticated: true,
  user: {
    id: "user_dev_123",
    email: "dev.student@uniglobe.edu",
    firstName: "Jordan",
    lastName: "Taylor",
    role: "student",
  },
  token: "Bearer dev_token",
};

const EMPTY_SESSION: AuthSession = {
  isAuthenticated: false,
  user: null,
  token: null,
};

export function isDevMockAllowed(): boolean {
  // Never permit mock authentication in production builds (client or server).
  if (process.env.NODE_ENV === "production") return false;
  const mode = (process.env.NEXT_PUBLIC_AUTH_MODE || "").toLowerCase();
  if (mode === "local_jwt" || mode === "clerk") return false;
  return true;
}

function decodeBase64UrlJson(segment: string): Record<string, unknown> | null {
  try {
    const normalized = segment.replace(/-/g, "+").replace(/_/g, "/");
    const padLen = (4 - (normalized.length % 4)) % 4;
    const padded = normalized + "=".repeat(padLen);
    let jsonStr: string;
    if (typeof atob === "function") {
      const binary = atob(padded);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i += 1) {
        bytes[i] = binary.charCodeAt(i);
      }
      jsonStr = new TextDecoder().decode(bytes);
    } else if (typeof Buffer !== "undefined") {
      jsonStr = Buffer.from(padded, "base64").toString("utf8");
    } else {
      return null;
    }
    const parsed = JSON.parse(jsonStr);
    return typeof parsed === "object" && parsed !== null && !Array.isArray(parsed)
      ? (parsed as Record<string, unknown>)
      : null;
  } catch {
    return null;
  }
}

export function inspectJwtToken(
  rawToken: string | null | undefined,
  options: { nowMs?: number; allowDevMockTokens?: boolean } = {}
): JwtInspectionResult {
  const invalid: JwtInspectionResult = {
    valid: false,
    isExpired: false,
    expMs: null,
    sub: null,
    role: null,
    isDevMock: false,
  };
  if (!rawToken || typeof rawToken !== "string") return invalid;

  const stripped = rawToken.trim().replace(/^Bearer\s+/i, "").trim();
  if (!stripped) return invalid;

  const allowMock =
    options.allowDevMockTokens !== undefined ? options.allowDevMockTokens : isDevMockAllowed();
  if (allowMock && (stripped === "dev_token" || stripped.startsWith("mock_"))) {
    return {
      valid: true,
      isExpired: false,
      expMs: null,
      sub: stripped,
      role: null,
      isDevMock: true,
    };
  }

  const parts = stripped.split(".");
  if (parts.length !== 3 || !parts[0] || !parts[1] || !parts[2]) {
    return invalid;
  }

  const header = decodeBase64UrlJson(parts[0]);
  const payload = decodeBase64UrlJson(parts[1]);
  if (!header || !payload) return invalid;

  const sub = typeof payload.sub === "string" && payload.sub.trim() ? payload.sub.trim() : null;
  if (!sub) return invalid;

  const nowMs = options.nowMs !== undefined ? options.nowMs : Date.now();
  let expMs: number | null = null;
  if (typeof payload.exp === "number" && Number.isFinite(payload.exp)) {
    expMs = payload.exp * 1000;
    if (expMs <= nowMs) {
      return {
        valid: false,
        isExpired: true,
        expMs,
        sub,
        role: typeof payload.role === "string" ? payload.role : null,
        isDevMock: false,
      };
    }
  } else {
    // Production UniGlobe and Clerk JWTs always carry numeric `exp`
    return invalid;
  }

  return {
    valid: true,
    isExpired: false,
    expMs,
    sub,
    role: typeof payload.role === "string" ? payload.role : null,
    isDevMock: false,
  };
}

function isValidStoredUser(value: unknown): value is AuthUser {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.id === "string" &&
    candidate.id.trim().length > 0 &&
    typeof candidate.email === "string" &&
    candidate.email.trim().length > 0
  );
}

export class AuthManager {
  private static instance: AuthManager;
  private providerType: "clerk" | "local_jwt" | "mock" = "mock";

  private constructor() {
    if (process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY) {
      this.providerType = "clerk";
    } else if (process.env.NEXT_PUBLIC_AUTH_MODE === "local_jwt" || process.env.NODE_ENV === "production") {
      this.providerType = "local_jwt";
    }
  }

  public static getInstance(): AuthManager {
    if (!AuthManager.instance) {
      AuthManager.instance = new AuthManager();
    }
    return AuthManager.instance;
  }

  private readValidatedBrowserSession(): AuthSession | null {
    if (typeof window === "undefined") return null;
    const storedToken = window.localStorage.getItem(TOKEN_KEY);
    const storedUser = window.localStorage.getItem(USER_KEY);

    if (!storedToken && !storedUser) {
      return null;
    }

    // Never trust a cached user object without a valid token, or a token without user metadata
    if (!storedToken || !storedUser) {
      this.clearSession();
      return null;
    }

    const tokenCheck = inspectJwtToken(storedToken);
    if (!tokenCheck.valid) {
      this.clearSession();
      return null;
    }

    try {
      const parsed = JSON.parse(storedUser);
      if (!isValidStoredUser(parsed)) {
        this.clearSession();
        return null;
      }
      const cleanRaw = storedToken.trim().replace(/^Bearer\s+/i, "").trim();
      return {
        isAuthenticated: true,
        user: parsed,
        token: `Bearer ${cleanRaw}`,
      };
    } catch {
      this.clearSession();
      return null;
    }
  }

  public getSession(): AuthSession {
    const validated = this.readValidatedBrowserSession();
    if (validated) {
      return validated;
    }
    if (isDevMockAllowed()) {
      return mockDevSession;
    }
    return EMPTY_SESSION;
  }

  public hasRealSession(): boolean {
    return this.readValidatedBrowserSession() !== null;
  }

  public getRawToken(): string | null {
    const validated = this.readValidatedBrowserSession();
    if (!validated || !validated.token) return null;
    return validated.token.replace(/^Bearer\s+/i, "").trim();
  }

  public setSession(accessToken: string, user: AuthUser): void {
    if (typeof window === "undefined") return;
    const cleanToken = accessToken.trim().replace(/^Bearer\s+/i, "").trim();
    window.localStorage.setItem(TOKEN_KEY, cleanToken);
    window.localStorage.setItem(USER_KEY, JSON.stringify(user));
    window.dispatchEvent(new CustomEvent(AUTH_CHANGE_EVENT));
  }

  public updateStoredUser(patch: Partial<AuthUser>): void {
    if (typeof window === "undefined") return;
    const rawUser = window.localStorage.getItem(USER_KEY);
    if (!rawUser) return;
    try {
      const current = JSON.parse(rawUser) as AuthUser;
      const merged: AuthUser = { ...current, ...patch };
      window.localStorage.setItem(USER_KEY, JSON.stringify(merged));
      window.dispatchEvent(new CustomEvent(AUTH_CHANGE_EVENT));
    } catch {
      // Ignore malformed stored user JSON
    }
  }

  public clearSession(): void {
    if (typeof window === "undefined") return;
    const hadItems =
      window.localStorage.getItem(TOKEN_KEY) !== null ||
      window.localStorage.getItem(USER_KEY) !== null;
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(USER_KEY);
    if (hadItems) {
      window.dispatchEvent(new CustomEvent(AUTH_CHANGE_EVENT));
    }
  }

  public onAuthChange(listener: () => void): () => void {
    if (typeof window === "undefined") return () => {};
    window.addEventListener(AUTH_CHANGE_EVENT, listener);
    return () => window.removeEventListener(AUTH_CHANGE_EVENT, listener);
  }

  public getAuthHeader(): Record<string, string> {
    const session = this.getSession();
    return session.token ? { Authorization: session.token } : {};
  }
}

export const auth = AuthManager.getInstance();
