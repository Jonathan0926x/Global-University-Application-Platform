"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Mail, CheckCircle2, ArrowLeft, AlertCircle } from "lucide-react";
import { resolveApiBaseUrl } from "@/lib/api-config";
import { extractSafeApiErrorDetail, LOGIN_REQUEST_TIMEOUT_MS } from "@/lib/auth-client";
import { useI18n } from "@/lib/i18n/context";

export default function ForgotPasswordPage() {
  const { t } = useI18n();
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setMessage(null);
    setError(null);
    setDevToken(null);
    const ctrl = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      ctrl.abort();
    }, LOGIN_REQUEST_TIMEOUT_MS);
    try {
      const apiBase = resolveApiBaseUrl();
      const res = await fetch(`${apiBase}/auth/forgot-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: ctrl.signal,
        body: JSON.stringify({ email: email.trim().toLowerCase() }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(
          extractSafeApiErrorDetail(
            data,
            "Unable to process password recovery right now. Please try again."
          )
        );
        return;
      }
      setMessage(data?.message || "If an account exists, recovery instructions have been prepared.");
      if (data?.dev_reset_token) setDevToken(data.dev_reset_token);
    } catch {
      setError(
        timedOut
          ? "Request timed out after 15 seconds. The server may be waking up — please try again."
          : "Unable to reach the authentication server. Please try again."
      );
    } finally {
      clearTimeout(timer);
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-md items-center px-4 py-12">
      <div className="w-full rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-bold text-zinc-900">{t("auth.forgot_password", "Forgot password?")}</h1>
        <p className="mt-1.5 text-sm text-zinc-600">{t("auth.login_subtitle", "Enter your email address to request a recovery link.")}</p>

        {error && (
          <div role="alert" className="mt-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {message && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p>{message}</p>
                {devToken && (
                  <p className="mt-2 text-xs">
                    Dev reset token: <code className="rounded bg-white px-1 py-0.5 font-mono">{devToken}</code>{" "}
                    <Link href={`/reset-password?token=${encodeURIComponent(devToken)}`} className="font-semibold underline">
                      → {t("auth.reset_password", "Reset Password")}
                    </Link>
                  </p>
                )}
              </div>
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-zinc-700">{t("auth.email", "Email Address")}</label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-zinc-900 py-2.5 text-sm font-semibold text-white hover:bg-zinc-800 disabled:opacity-60"
          >
            {submitting ? "..." : t("auth.send_reset", "Send Recovery Instructions")}
          </button>
        </form>

        <Link href="/login" className="mt-6 inline-flex items-center gap-1.5 text-xs font-medium text-zinc-600 hover:text-zinc-900">
          <ArrowLeft className="h-3.5 w-3.5" /> {t("auth.sign_in", "Sign In")}
        </Link>
      </div>
    </div>
  );
}
