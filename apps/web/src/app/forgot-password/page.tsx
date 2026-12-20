"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Mail, CheckCircle2, ArrowLeft } from "lucide-react";
import { useI18n } from "@/lib/i18n/context";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export default function ForgotPasswordPage() {
  const { t } = useI18n();
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [devToken, setDevToken] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setMessage(null);
    setDevToken(null);
    try {
      const res = await fetch(`${API_BASE}/auth/forgot-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const data = await res.json();
      setMessage(data?.message || "If an account exists, recovery instructions have been prepared.");
      if (data?.dev_reset_token) setDevToken(data.dev_reset_token);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-md items-center px-4 py-12">
      <div className="w-full rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-bold text-zinc-900">{t("auth.forgot_password", "Forgot password?")}</h1>
        <p className="mt-1.5 text-sm text-zinc-600">{t("auth.login_subtitle", "Enter your email address to request a recovery link.")}</p>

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
