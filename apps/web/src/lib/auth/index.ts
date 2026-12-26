/**
 * Authentication Provider Abstraction (Client-Side)
 *
 * Supports real JWT email/password sessions (stored in localStorage) and Clerk mode,
 * with dev-only mock fallback strictly restricted to non-production local dev/tests.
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

function isDevMockAllowed(): boolean {
  // Never permit mock authentication in production builds (client or server).
  if (process.env.NODE_ENV === "production") return false;
  const mode = (process.env.NEXT_PUBLIC_AUTH_MODE || "").toLowerCase();
  if (mode === "local_jwt" || mode === "clerk") return false;
  return true;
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

  public getSession(): AuthSession {
    if (typeof window !== "undefined") {
      const storedToken = window.localStorage.getItem(TOKEN_KEY);
      const storedUser = window.localStorage.getItem(USER_KEY);
      if (storedToken && storedUser) {
        try {
          const parsed = JSON.parse(storedUser) as AuthUser;
          const bearer = storedToken.startsWith("Bearer ") ? storedToken : `Bearer ${storedToken}`;
          return {
            isAuthenticated: true,
            user: parsed,
            token: bearer,
          };
        } catch {
          this.clearSession();
        }
      }
    }
    if (isDevMockAllowed()) {
      return mockDevSession;
    }
    return EMPTY_SESSION;
  }

  public hasRealSession(): boolean {
    if (typeof window === "undefined") return false;
    return Boolean(window.localStorage.getItem(TOKEN_KEY));
  }

  public setSession(accessToken: string, user: AuthUser): void {
    if (typeof window === "undefined") return;
    window.localStorage.setItem(TOKEN_KEY, accessToken);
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
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(USER_KEY);
    window.dispatchEvent(new CustomEvent(AUTH_CHANGE_EVENT));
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
