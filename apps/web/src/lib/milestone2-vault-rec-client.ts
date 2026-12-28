/**
 * Pure Milestone 2 Client Helpers for Document Vault Upload Pre-Checks and
 * Honest Recommendation Invitation Dispatch Parsing (HTTP 201 vs HTTP 503).
 *
 * Kept free of bundler-specific directory imports so `node:test` can unit-test
 * every rule directly under `--experimental-strip-types`.
 */

export const VAULT_ALLOWED_EXTENSIONS = [
  "pdf",
  "docx",
  "txt",
  "md",
  "jpg",
  "jpeg",
  "png",
  "csv",
  "xlsx",
] as const;

export const VAULT_BLOCKED_DOUBLE_EXTENSIONS = [
  "exe",
  "bat",
  "cmd",
  "sh",
  "js",
  "msi",
  "dll",
  "scr",
  "vbs",
  "ps1",
  "php",
  "py",
  "jar",
] as const;

export function validateClientVaultUploadPrecheck(params: {
  filename: string;
  sizeBytes: number;
  maxSizeBytes?: number;
}): { valid: boolean; errorCode?: "empty_file" | "file_too_large" | "blocked_executable" | "unsupported_type"; message?: string } {
  const maxBytes = params.maxSizeBytes ?? 10 * 1024 * 1024;
  if (!params.filename || !params.filename.trim() || params.sizeBytes <= 0) {
    return {
      valid: false,
      errorCode: "empty_file",
      message: "Selected file is empty.",
    };
  }
  if (params.sizeBytes > maxBytes) {
    const maxMb = Math.round((maxBytes / (1024 * 1024)) * 10) / 10;
    return {
      valid: false,
      errorCode: "file_too_large",
      message: `File exceeds the maximum allowed size (${maxMb} MB).`,
    };
  }

  const lowerParts = params.filename.trim().toLowerCase().split(".").filter(Boolean);
  if (lowerParts.length < 2) {
    return {
      valid: false,
      errorCode: "unsupported_type",
      message: "File must have a supported extension (PDF, DOCX, PNG, JPG, TXT, CSV, XLSX).",
    };
  }
  for (const part of lowerParts.slice(1)) {
    if ((VAULT_BLOCKED_DOUBLE_EXTENSIONS as readonly string[]).includes(part)) {
      return {
        valid: false,
        errorCode: "blocked_executable",
        message: "Executable or script files are strictly prohibited in the Document Vault.",
      };
    }
  }
  const finalExt = lowerParts[lowerParts.length - 1];
  if (!(VAULT_ALLOWED_EXTENSIONS as readonly string[]).includes(finalExt)) {
    return {
      valid: false,
      errorCode: "unsupported_type",
      message: `Unsupported file extension '.${finalExt}'.`,
    };
  }
  return { valid: true };
}

export interface ParsedInvitationDispatchOutcome<TInvitation = Record<string, unknown>> {
  dispatched: boolean;
  httpStatus: number;
  errorDetail?: string;
  invitation: TInvitation;
}

export function parseInvitationDispatchHttpOutcome<TInvitation = Record<string, unknown>>(
  httpStatus: number,
  body: unknown,
  fallbackError: string = "Could not create recommendation invitation."
): ParsedInvitationDispatchOutcome<TInvitation> {
  if ((httpStatus === 200 || httpStatus === 201) && body && typeof body === "object") {
    return {
      dispatched: true,
      httpStatus,
      invitation: body as TInvitation,
    };
  }
  if (
    httpStatus === 503 &&
    body &&
    typeof body === "object" &&
    (body as Record<string, unknown>).code === "email_delivery_unavailable" &&
    (body as Record<string, unknown>).invitation
  ) {
    return {
      dispatched: false,
      httpStatus: 503,
      errorDetail: String(
        (body as Record<string, unknown>).detail ||
          "Email delivery is unavailable; invitation email was not sent."
      ),
      invitation: (body as Record<string, unknown>).invitation as TInvitation,
    };
  }
  const detail =
    body && typeof body === "object" && typeof (body as Record<string, unknown>).detail === "string"
      ? String((body as Record<string, unknown>).detail)
      : fallbackError;
  const err = new Error(detail) as Error & { status?: number };
  err.status = httpStatus;
  throw err;
}
