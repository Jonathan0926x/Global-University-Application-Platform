/**
 * Typed Application Workspace Creation Helper & Structured Error Classifier.
 *
 * Kept free of Next.js/directory imports so `node --experimental-strip-types --test`
 * can directly unit-test UUID validation, auth-header inclusion, missing-profile
 * classification, invalid-institution handling, authentication failure, and safe 5xx errors.
 */

export type ApplicationCreationErrorCode =
  | "auth_required"
  | "profile_missing"
  | "invalid_institution"
  | "pathway_not_accepted"
  | "server_error";

export class ApplicationCreationError extends Error {
  public readonly status: number;
  public readonly code: ApplicationCreationErrorCode;

  constructor(message: string, status: number, code: ApplicationCreationErrorCode) {
    super(message);
    this.name = "ApplicationCreationError";
    this.status = status;
    this.code = code;
  }
}

const UUID_V4_OR_GENERIC_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isValidInstitutionUuid(value?: string | null): boolean {
  if (!value || typeof value !== "string") return false;
  return UUID_V4_OR_GENERIC_RE.test(value.trim());
}

function sanitizeBackendDetail(rawDetail: unknown): string | null {
  if (typeof rawDetail === "string") {
    const trimmed = rawDetail.trim();
    if (!trimmed) return null;
    // Never surface raw HTML pages or SQL/traceback internals to end users
    if (
      trimmed.startsWith("<") ||
      /traceback|sqlalchemy|psycopg|syntax error at or near/i.test(trimmed)
    ) {
      return null;
    }
    return trimmed.slice(0, 320);
  }
  if (Array.isArray(rawDetail) && rawDetail.length > 0) {
    const first = rawDetail[0] as { msg?: unknown; loc?: unknown };
    if (first && typeof first.msg === "string") {
      const locParts = Array.isArray(first.loc) ? first.loc.join(".") : "";
      if (/institution_id/i.test(locParts)) {
        return "Selected institution identifier is invalid. Please choose a valid university from the catalog.";
      }
      return first.msg.slice(0, 240);
    }
  }
  if (rawDetail && typeof rawDetail === "object" && "message" in rawDetail) {
    const msg = (rawDetail as { message?: unknown }).message;
    if (typeof msg === "string" && msg.trim()) {
      return msg.trim().slice(0, 320);
    }
  }
  return null;
}

export function classifyApplicationCreationFailure(
  status: number,
  rawBody: unknown
): ApplicationCreationError {
  const detailObj =
    rawBody && typeof rawBody === "object" && "detail" in rawBody
      ? (rawBody as { detail?: unknown }).detail
      : rawBody;
  const safeDetail = sanitizeBackendDetail(detailObj);

  if (status === 401 || status === 403) {
    return new ApplicationCreationError(
      safeDetail && !/missing or invalid authentication token/i.test(safeDetail)
        ? `${safeDetail} Please sign in to create and save your application workspace.`
        : "Please sign in to your student account to create a transfer application workspace.",
      status,
      "auth_required"
    );
  }

  if (status === 400 && safeDetail && /student profile required/i.test(safeDetail)) {
    return new ApplicationCreationError(
      "Complete your Universal Student Profile (name, citizenship/residency, academic pathway, and prior college enrollment) before creating a transfer application workspace.",
      status,
      "profile_missing"
    );
  }

  if (
    status === 400 &&
    safeDetail &&
    /does not (currently )?accept (transfer|first-year)/i.test(safeDetail)
  ) {
    return new ApplicationCreationError(safeDetail, status, "pathway_not_accepted");
  }

  if (status === 404 || status === 422) {
    return new ApplicationCreationError(
      safeDetail || "Target institution not found. Please select a valid university from the catalog.",
      status,
      "invalid_institution"
    );
  }

  if (status >= 500 || status === 0) {
    return new ApplicationCreationError(
      "The application service encountered a temporary server error while creating your workspace. Please try again.",
      status,
      "server_error"
    );
  }

  return new ApplicationCreationError(
    safeDetail || "Unable to create application workspace. Please check your selection and try again.",
    status,
    "server_error"
  );
}

export interface SubmitApplicationWorkspaceOptions<TWorkspace> {
  apiBaseUrl: string;
  institutionId: string;
  applicantType: "first_year" | "transfer" | "graduate";
  intendedMajor?: string;
  intendedTerm?: string;
  routeId?: string;
  authHeaders: Record<string, string>;
  isAuthenticated: boolean;
  onUnauthorized?: () => void;
  fetchImpl?: typeof fetch;
}

export async function submitApplicationWorkspace<TWorkspace>(
  opts: SubmitApplicationWorkspaceOptions<TWorkspace>
): Promise<TWorkspace> {
  const cleanId = (opts.institutionId || "").trim();
  if (!isValidInstitutionUuid(cleanId)) {
    throw new ApplicationCreationError(
      "Please select a valid target university from the catalog before creating a workspace.",
      422,
      "invalid_institution"
    );
  }

  const hasAuthHeader = Boolean(
    opts.authHeaders &&
      typeof opts.authHeaders.Authorization === "string" &&
      opts.authHeaders.Authorization.trim().length > 0
  );
  if (!opts.isAuthenticated || !hasAuthHeader) {
    throw new ApplicationCreationError(
      "Please sign in to your student account to create an application workspace.",
      401,
      "auth_required"
    );
  }

  const fetcher = opts.fetchImpl || fetch;
  let res: Response;
  try {
    res = await fetcher(`${opts.apiBaseUrl}/applications`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...opts.authHeaders,
      },
      body: JSON.stringify({
        institution_id: cleanId,
        applicant_type: opts.applicantType,
        intended_major: opts.intendedMajor?.trim() || undefined,
        intended_term: opts.intendedTerm?.trim() || undefined,
        route_id: opts.routeId || undefined,
      }),
    });
  } catch {
    throw new ApplicationCreationError(
      "Could not reach the UniGlobe application server. Check your connection and try again.",
      0,
      "server_error"
    );
  }

  if (!res.ok) {
    let parsedBody: unknown = null;
    try {
      parsedBody = await res.json();
    } catch {
      parsedBody = null;
    }
    if (res.status === 401) {
      opts.onUnauthorized?.();
    }
    throw classifyApplicationCreationFailure(res.status, parsedBody);
  }

  return (await res.json()) as TWorkspace;
}
