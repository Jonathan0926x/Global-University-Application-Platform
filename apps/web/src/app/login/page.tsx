"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Globe2, Lock, Mail, ArrowRight, AlertCircle } from "lucide-react";
import { auth } from "@/lib/auth";
import { resolvePostAuthRedirect } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export default function LoginPage() {
  const router = useRouter();
  const { t, setLanguage } = useI18n();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), password }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(data?.detail || t("auth.invalid_credentials", "Invalid email or password."));
        return;
      }

      const applicantType =
        data.applicant_type === "first_year" || data.applicant_type === "transfer"
          ? data.applicant_type
          : null;
      const requiresPathwaySelection = Boolean(data.requires_pathway_selection);

      auth.setSession(data.access_token, {
        id: data.user.id,
        email: data.user.email,
        role: data.user.role || "student",
        preferredLanguage: data.user.preferred_language,
        applicantType,
        requiresPathwaySelection,
      });
      if (data.user.preferred_language) {
        setLanguage(data.user.preferred_language);
      }

      const destination = resolvePostAuthRedirect({
        role: data.user.role || "student",
        applicantType,
        requiresPathwaySelection,
        portalRouteFromServer: data.portal_route,
      });
      router.push(destination);
    } catch {
      setError(t("auth.network_error", "Network error. Please verify the API is reachable."));
    } finally {
      setSubmitting(false);
    }
  };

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
            data-testid="login-error-banner"
            className="mb-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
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
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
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
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            data-testid="login-submit-btn"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-zinc-900 py-2.5 text-sm font-semibold text-white hover:bg-zinc-800 disabled:opacity-60"
          >
            <span>{submitting ? "..." : t("auth.sign_in", "Sign In")}</span>
            <ArrowRight className="h-4 w-4" />
          </button>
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
