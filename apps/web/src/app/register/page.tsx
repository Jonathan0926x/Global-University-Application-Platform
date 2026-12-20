"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Globe2, Lock, Mail, User, ArrowRight, AlertCircle } from "lucide-react";
import { auth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export default function RegisterPage() {
  const router = useRouter();
  const { t, language, setLanguage } = useI18n();
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [preferredLang, setPreferredLang] = useState(
    ["fr-FR", "ht-HT", "en-US"].includes(language.tag) ? language.tag : "fr-FR"
  );
  const [citizenship, setCitizenship] = useState("HT");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          password,
          first_name: firstName || undefined,
          last_name: lastName || undefined,
          preferred_language: preferredLang,
          citizenship_country: citizenship || undefined,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data?.detail || "Registration failed.");
        return;
      }
      auth.setSession(data.access_token, {
        id: data.user.id,
        email: data.user.email,
        firstName: firstName || undefined,
        lastName: lastName || undefined,
        role: data.user.role || "student",
        preferredLanguage: data.user.preferred_language,
      });
      setLanguage(preferredLang);
      router.push("/profile");
    } catch {
      setError("Network error. Please verify the API is reachable.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-md items-center px-4 py-10">
      <div className="w-full rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-900 text-white">
            <Globe2 className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900">
            {t("auth.register_title", "Create your student account")}
          </h1>
          <p className="mt-1.5 text-sm text-zinc-600">
            {t("auth.register_subtitle", "One profile to discover universities worldwide, track requirements, and prepare official applications.")}
          </p>
        </div>

        {error && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.first_name", "First Name")}
              </label>
              <div className="relative">
                <User className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
                <input
                  type="text"
                  required
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.last_name", "Last Name")}
              </label>
              <input
                type="text"
                required
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-zinc-700">
              {t("auth.email", "Email Address")}
            </label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
                placeholder="etudiant@exemple.ht"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-zinc-700">
              {t("auth.password", "Password")}
            </label>
            <div className="relative">
              <Lock className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
              />
            </div>
            <p className="mt-1 text-[11px] text-zinc-500">{t("auth.password_hint", "Minimum 8 characters")}</p>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.preferred_language", "Preferred Language")}
              </label>
              <select
                value={preferredLang}
                onChange={(e) => setPreferredLang(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                <option value="fr-FR">🇫🇷 Français</option>
                <option value="ht-HT">🇭🇹 Kreyòl Ayisyen</option>
                <option value="en-US">🇺🇸 English</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.citizenship", "Citizenship Country")}
              </label>
              <select
                value={citizenship}
                onChange={(e) => setCitizenship(e.target.value)}
                className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                <option value="HT">🇭🇹 Haiti (HT)</option>
                <option value="US">🇺🇸 United States (US)</option>
                <option value="CA">🇨🇦 Canada (CA)</option>
                <option value="FR">🇫🇷 France (FR)</option>
                <option value="BR">🇧🇷 Brazil (BR)</option>
                <option value="NG">🇳🇬 Nigeria (NG)</option>
                <option value="MA">🇲🇦 Morocco (MA)</option>
                <option value="MR">🇲🇷 Mauritania (MR)</option>
                <option value="GH">🇬🇭 Ghana (GH)</option>
                <option value="SN">🇸🇳 Senegal (SN)</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-zinc-900 py-2.5 text-sm font-semibold text-white hover:bg-zinc-800 disabled:opacity-60"
          >
            <span>{submitting ? "..." : t("auth.create_account", "Create Account")}</span>
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-zinc-600">
          {t("auth.have_account", "Already have an account?")}{" "}
          <Link href="/login" className="font-semibold text-indigo-600 hover:underline">
            {t("auth.sign_in", "Sign In")}
          </Link>
        </p>
      </div>
    </div>
  );
}
