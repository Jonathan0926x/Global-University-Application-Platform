"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Globe2,
  Loader2,
  Lock,
  Mail,
  RotateCcw,
} from "lucide-react";
import { auth } from "@/lib/auth";
import {
  executeLoginRequest,
  LOGIN_REQUEST_TIMEOUT_MS,
  LoginClientError,
  LoginErrorKind,
  LoginSubmissionGate,
  verifyStoredSession,
  warmupAuthBackend,
} from "@/lib/auth-client";
import { useI18n } from "@/lib/i18n/context";

export default function LoginPage() {
  const router = useRouter();
  const { t, setLanguage } = useI18n();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [errorKind, setErrorKind] = useState<LoginErrorKind | null>(null);
  const [canRetry, setCanRetry] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [checkingExistingSession, setCheckingExistingSession] = useState(true);

  const submissionGateRef = useRef(new LoginSubmissionGate());
  const activeControllerRef = useRef<AbortController | null>(null);

  // Warm up backend & check if a genuinely valid session already exists
  useEffect(() => {
    let active = true;
    void warmupAuthBackend();

    async function checkExistingSession() {
      const hasToken = auth.hasRealSession();
      if (!hasToken) {
        if (active) setCheckingExistingSession(false);
        return;
      }

      const localSession = auth.getSession();
      const rawToken = auth.getRawToken();
      const result = await verifyStoredSession({
        rawToken,
        storedUser: localSession.user,
        onClearInvalidSession: () => auth.clearSession(),
      });

      if (!active) return;

      if (result.status === "valid") {
        auth.updateStoredUser(result.userPatch);
        router.replace(result.destination);
        return;
      }

      setCheckingExistingSession(false);
    }

    void checkExistingSession();
    return () => {
      active = false;
      activeControllerRef.current?.abort();
    };
  }, [router]);

  const performLogin = useCallback(async () => {
    // Synchronous duplicate-submission guard (prevents rapid double-clicks / Enter presses)
    if (!submissionGateRef.current.tryAcquire()) {
      return;
    }

    activeControllerRef.current?.abort();
    const controller = new AbortController();
    activeControllerRef.current = controller;

    setError(null);
    setErrorKind(null);
    setCanRetry(false);
    setSubmitting(true);

    try {
      const outcome = await executeLoginRequest({
        email,
        password,
        timeoutMs: LOGIN_REQUEST_TIMEOUT_MS,
        signal: controller.signal,
      });

      auth.setSession(outcome.accessToken, outcome.user);
      if (outcome.user.preferredLanguage) {
        setLanguage(outcome.user.preferredLanguage);
      }

      router.replace(outcome.destination);
    } catch (err) {
      if (err instanceof LoginClientError) {
        if (err.kind === "aborted") {
          return;
        }
        setErrorKind(err.kind);
        setCanRetry(err.retryable);
        if (err.kind === "invalid_credentials") {
          setError(t("auth.invalid_credentials", err.message));
        } else if (err.kind === "timeout") {
          setError(
            t(
              "auth.login_timeout",
              "Sign-in timed out after 15 seconds. The authentication server may be waking up or restarting — please click Retry."
            )
          );
        } else if (err.kind === "unreachable") {
          setError(
            t(
              "auth.network_error",
              "Unable to reach the UniGlobe authentication server. Please verify your internet connection or retry in a moment."
            )
          );
        } else {
          setError(err.message);
        }
      } else {
        setErrorKind("unreachable");
        setCanRetry(true);
        setError(
          t(
            "auth.network_error",
            "Unable to reach the UniGlobe authentication server. Please verify your internet connection or retry in a moment."
          )
        );
      }
    } finally {
      submissionGateRef.current.release();
      if (activeControllerRef.current === controller) {
        activeControllerRef.current = null;
      }
      setSubmitting(false);
    }
  }, [email, password, router, setLanguage, t]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await performLogin();
  };

  if (checkingExistingSession) {
    return (
      <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-md items-center justify-center px-4 py-12">
        <div
          role="status"
          aria-live="polite"
          data-testid="login-session-check"
          className="flex items-center gap-2.5 text-sm font-medium text-zinc-600"
        >
          <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
          <span>{t("auth.checking_session", "Checking active session...")}</span>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-md items-center px-4 py-12">
      <div className="w-full rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-900 text-white">
            <Globe2 className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900">
            {t("auth.login_title", "Sign in to UniGlobe")}
          </h1>
          <p className="mt-1.5 text-sm text-zinc-600">
            {t("auth.login_subtitle", "Access your dedicated First-Year or Transfer Student OS.")}
          </p>
        </div>

        {error && (
          <div
            role="alert"
            aria-live="assertive"
            data-testid="login-error-banner"
            data-error-kind={errorKind || "error"}
            className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800 space-y-2.5"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <span className="leading-snug">{error}</span>
            </div>
            {canRetry && (
              <div className="flex justify-end">
                <button
                  type="button"
                  data-testid="login-retry-btn"
                  disabled={submitting}
                  onClick={() => void performLogin()}
                  className="inline-flex items-center gap-1.5 rounded-md border border-red-300 bg-white px-2.5 py-1 text-xs font-semibold text-red-800 hover:bg-red-100 disabled:opacity-60"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>{t("auth.retry_sign_in", "Retry Sign In")}</span>
                </button>
              </div>
            )}
          </div>
        )}

        <form onSubmit={handleSubmit} aria-busy={submitting} className="space-y-4">
          <div>
            <label htmlFor="login-email" className="mb-1 block text-xs font-semibold text-zinc-700">
              {t("auth.email", "Email Address")}
            </label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                id="login-email"
                type="email"
                required
                autoComplete="email"
                disabled={submitting}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none disabled:bg-zinc-50"
                placeholder="student@example.edu"
              />
            </div>
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between">
              <label htmlFor="login-password" className="text-xs font-semibold text-zinc-700">
                {t("auth.password", "Password")}
              </label>
              <Link href="/forgot-password" className="text-xs font-medium text-indigo-600 hover:underline">
                {t("auth.forgot_password", "Forgot password?")}
              </Link>
            </div>
            <div className="relative">
              <Lock className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                id="login-password"
                type="password"
                required
                autoComplete="current-password"
                disabled={submitting}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none disabled:bg-zinc-50"
              />
            </div>
          </div>

          <button
            type="submit"
            data-testid="login-submit-btn"
            disabled={submitting}
            aria-disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-zinc-900 py-2.5 text-sm font-semibold text-white hover:bg-zinc-800 disabled:opacity-60"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>{t("auth.signing_in", "Signing in...")}</span>
              </>
            ) : (
              <>
                <span>{t("auth.sign_in", "Sign In")}</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>

          {submitting && (
            <p
              role="status"
              aria-live="polite"
              data-testid="login-loading-status"
              className="text-center text-xs text-zinc-500"
            >
              {t(
                "auth.verifying_credentials_notice",
                "Verifying your credentials with UniGlobe (up to 15s if server is waking up)..."
              )}
            </p>
          )}
        </form>

        <p className="mt-6 text-center text-xs text-zinc-600">
          {t("auth.no_account", "Don't have an account?")}{" "}
          <Link href="/" className="font-semibold text-indigo-600 hover:underline">
            {t("auth.choose_pathway_cta", "Choose Applicant Pathway")}
          </Link>
        </p>
      </div>
    </div>
  );
}
