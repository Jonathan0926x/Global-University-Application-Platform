/**
 * Centralized API Base URL Resolution & Production Localhost-Fallback Protection.
 *
 * Guarantees:
 * 1. Normalizes `NEXT_PUBLIC_API_URL` (trims trailing slashes, appends `/api/v1` if bare origin).
 * 2. Never allows a production browser deployment on a public domain (e.g. `*.vercel.app`)
 *    to silently fall back to `http://127.0.0.1:8000/api/v1` or `http://localhost:8000/api/v1`.
 * 3. Preserves `http://127.0.0.1:8000/api/v1` fallback for local development, automated tests,
 *    and local `next start` previews running on `localhost` / `127.0.0.1`.
 */

const LOCAL_DEV_DEFAULT_API_URL = "http://127.0.0.1:8000/api/v1";

export class ApiConfigurationError extends Error {
  public readonly code = "api_configuration_error";

  constructor(message: string) {
    super(message);
    this.name = "ApiConfigurationError";
  }
}

export function isLocalLoopbackHostname(hostname: string | null | undefined): boolean {
  if (!hostname) return false;
  const h = hostname.trim().toLowerCase();
  return (
    h === "localhost" ||
    h === "127.0.0.1" ||
    h === "::1" ||
    h === "[::1]" ||
    h.endsWith(".localhost") ||
    h.endsWith(".local")
  );
}

export interface ResolveApiBaseOptions {
  envApiUrl?: string | null;
  nodeEnv?: string | null;
  browserHostname?: string | null;
}

export function resolveApiBaseUrl(options: ResolveApiBaseOptions = {}): string {
  const rawEnvUrl =
    options.envApiUrl !== undefined
      ? options.envApiUrl
      : process.env.NEXT_PUBLIC_API_URL;
  const nodeEnv =
    options.nodeEnv !== undefined
      ? options.nodeEnv
      : process.env.NODE_ENV;
  const browserHostname =
    options.browserHostname !== undefined
      ? options.browserHostname
      : typeof window !== "undefined" && window.location
        ? window.location.hostname
        : null;

  const isPublicProductionBrowser =
    nodeEnv === "production" &&
    Boolean(browserHostname) &&
    !isLocalLoopbackHostname(browserHostname);

  const trimmed = (rawEnvUrl || "").trim();

  if (!trimmed) {
    if (isPublicProductionBrowser) {
      throw new ApiConfigurationError(
        "Service configuration error: NEXT_PUBLIC_API_URL is missing in this production deployment."
      );
    }
    return LOCAL_DEV_DEFAULT_API_URL;
  }

  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    throw new ApiConfigurationError(
      "Service configuration error: NEXT_PUBLIC_API_URL is not a valid HTTP(S) URL."
    );
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new ApiConfigurationError(
      "Service configuration error: NEXT_PUBLIC_API_URL must use http:// or https://."
    );
  }

  if (isPublicProductionBrowser && isLocalLoopbackHostname(parsed.hostname)) {
    throw new ApiConfigurationError(
      "Service configuration error: NEXT_PUBLIC_API_URL points to localhost in a public production deployment."
    );
  }

  const normalizedOriginAndPath = trimmed.replace(/\/+$/, "");
  if (parsed.pathname === "/" || parsed.pathname === "") {
    return `${normalizedOriginAndPath}/api/v1`;
  }
  return normalizedOriginAndPath;
}

/**
 * Module-top-level safe accessor that returns a usable string during SSR/static build
 * while enforcing strict runtime checks via `resolveApiBaseUrl()` when requests execute.
 */
export function getConfiguredApiBaseUrl(): string {
  try {
    return resolveApiBaseUrl();
  } catch {
    return "";
  }
}
