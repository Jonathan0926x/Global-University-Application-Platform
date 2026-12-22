"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Calendar,
  ChevronDown,
  ChevronUp,
  Globe2,
  Lock,
  Mail,
  MapPin,
  Phone,
  User,
} from "lucide-react";
import { auth } from "@/lib/auth";
import { CountryItem, countryCodeToFlag, fetchCountries } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

const FALLBACK_COUNTRIES: Array<{ code: string; name: string }> = [
  { code: "HT", name: "Haiti" },
  { code: "CA", name: "Canada" },
  { code: "FR", name: "France" },
  { code: "US", name: "United States" },
  { code: "GB", name: "United Kingdom" },
  { code: "BE", name: "Belgium" },
  { code: "CH", name: "Switzerland" },
  { code: "DE", name: "Germany" },
  { code: "NG", name: "Nigeria" },
  { code: "GH", name: "Ghana" },
  { code: "SN", name: "Senegal" },
  { code: "MA", name: "Morocco" },
  { code: "BR", name: "Brazil" },
  { code: "IN", name: "India" },
  { code: "ZA", name: "South Africa" },
];

export default function RegisterPage() {
  const router = useRouter();
  const { t, language, setLanguage } = useI18n();

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [preferredFirstName, setPreferredFirstName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [preferredLang, setPreferredLang] = useState(
    ["fr-FR", "ht-HT", "en-US"].includes(language.tag) ? language.tag : "fr-FR"
  );
  const [citizenship, setCitizenship] = useState("HT");
  const [residenceCountry, setResidenceCountry] = useState("HT");
  const [residenceTouched, setResidenceTouched] = useState(false);
  const [applicantType, setApplicantType] = useState<"first_year" | "transfer" | "graduate" | "both">("first_year");
  const [addressLine1, setAddressLine1] = useState("");
  const [city, setCity] = useState("");
  const [showOptionalDetails, setShowOptionalDetails] = useState(false);
  const [countries, setCountries] = useState<CountryItem[]>([]);

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    fetchCountries()
      .then((list) => {
        if (list.length > 0) setCountries(list);
      })
      .catch(() => {});
  }, []);

  const displayCountryName = (code: string, fallback: string) => {
    try {
      return new Intl.DisplayNames([language.tag], { type: "region" }).of(code.toUpperCase()) || fallback;
    } catch {
      return fallback;
    }
  };

  const countryList = (() => {
    const base = countries.length > 0 ? countries.map((c) => ({ code: c.code, name: c.name })) : FALLBACK_COUNTRIES;
    const ht = base.find((c) => c.code === "HT") || { code: "HT", name: "Haiti" };
    const others = base
      .filter((c) => c.code !== "HT")
      .sort((a, b) => displayCountryName(a.code, a.name).localeCompare(displayCountryName(b.code, b.name)));
    return [ht, ...others];
  })();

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
          preferred_first_name: preferredFirstName || undefined,
          date_of_birth: dateOfBirth || undefined,
          phone_number: phoneNumber || undefined,
          preferred_language: preferredLang,
          citizenship_country: citizenship || undefined,
          country_of_residence: residenceCountry || citizenship || undefined,
          address_line_1: addressLine1 || undefined,
          city: city || undefined,
          applicant_type: applicantType,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data?.detail || t("auth.register_failed", "Registration failed."));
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
      setError(t("auth.network_error", "Network error. Please verify the API is reachable."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-xl items-center px-4 py-10">
      <div className="w-full rounded-2xl border border-zinc-200 bg-white p-7 sm:p-8 shadow-sm">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-900 text-white">
            <Globe2 className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900">
            {t("auth.register_title", "Create your student account")}
          </h1>
          <p className="mt-1.5 text-sm text-zinc-600">
            {t(
              "auth.register_subtitle",
              "One profile to discover universities worldwide, track requirements, and prepare official applications."
            )}
          </p>
        </div>

        {error && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.first_name", "First Name")} *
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
                {t("auth.last_name", "Last Name")} *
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

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.email", "Email Address")} *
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
                {t("auth.password", "Password")} *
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
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.preferred_language", "Preferred Language")}
              </label>
              <select
                aria-label={t("auth.preferred_language", "Preferred Language")}
                value={preferredLang}
                onChange={(e) => {
                  setPreferredLang(e.target.value);
                  setLanguage(e.target.value);
                }}
                className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                <option value="fr-FR">🇫🇷 Français</option>
                <option value="ht-HT">🇭🇹 Kreyòl Ayisyen</option>
                <option value="en-US">🇺🇸 English</option>
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("app.applicant_pathway", "Applicant Pathway")}
              </label>
              <select
                aria-label={t("app.applicant_pathway", "Applicant Pathway")}
                value={applicantType}
                onChange={(e) =>
                  setApplicantType(e.target.value as "first_year" | "transfer" | "graduate" | "both")
                }
                className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                <option value="first_year">{t("common.first_year_applicant", "First-Year Applicant")}</option>
                <option value="transfer">{t("common.transfer_applicant", "Transfer Applicant")}</option>
                <option value="graduate">{t("common.graduate_applicant", "Graduate Applicant (Master's / PhD)")}</option>
                <option value="both">{t("prof.pathway_both_title", "Dual Pathway (First-Year & Transfer)")}</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.citizenship", "Citizenship Country")}
              </label>
              <select
                aria-label={t("auth.citizenship", "Citizenship Country")}
                value={citizenship}
                onChange={(e) => {
                  const next = e.target.value;
                  setCitizenship(next);
                  if (!residenceTouched) setResidenceCountry(next);
                }}
                className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                {countryList.map((c) => (
                  <option key={c.code} value={c.code}>
                    {countryCodeToFlag(c.code)} {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("prof.residency", "Country of Residence")}
              </label>
              <select
                aria-label={t("prof.residency", "Country of Residence")}
                value={residenceCountry}
                onChange={(e) => {
                  setResidenceCountry(e.target.value);
                  setResidenceTouched(true);
                }}
                className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                {countryList.map((c) => (
                  <option key={c.code} value={c.code}>
                    {countryCodeToFlag(c.code)} {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Optional Stage 1 Onboarding Details (Save now or complete later in Universal Profile) */}
          <div className="rounded-xl border border-zinc-200 bg-zinc-50/60 p-3">
            <button
              type="button"
              onClick={() => setShowOptionalDetails((prev) => !prev)}
              className="flex w-full items-center justify-between text-xs font-semibold text-zinc-700 hover:text-zinc-900"
            >
              <span>
                {t(
                  "auth.optional_onboarding",
                  "Optional Onboarding Details (Preferred Name, Birth Date, Phone, Address — or finish later)"
                )}
              </span>
              {showOptionalDetails ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>

            {showOptionalDetails && (
              <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-zinc-200/80">
                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.preferred_name", "Preferred First Name")}
                  </label>
                  <input
                    type="text"
                    value={preferredFirstName}
                    onChange={(e) => setPreferredFirstName(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.date_of_birth", "Date of Birth")}
                  </label>
                  <div className="relative">
                    <Calendar className="absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      type="date"
                      value={dateOfBirth}
                      onChange={(e) => setDateOfBirth(e.target.value)}
                      className="w-full rounded-lg border border-zinc-300 bg-white py-1.5 pl-8 pr-2 text-xs focus:border-zinc-900 focus:outline-none"
                    />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.phone_number", "Phone Number")}
                  </label>
                  <div className="relative">
                    <Phone className="absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      type="tel"
                      value={phoneNumber}
                      onChange={(e) => setPhoneNumber(e.target.value)}
                      placeholder="+509 ..."
                      className="w-full rounded-lg border border-zinc-300 bg-white py-1.5 pl-8 pr-2 text-xs focus:border-zinc-900 focus:outline-none"
                    />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.city", "Current City")}
                  </label>
                  <div className="relative">
                    <MapPin className="absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      type="text"
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      placeholder="Port-au-Prince, Montréal, Paris..."
                      className="w-full rounded-lg border border-zinc-300 bg-white py-1.5 pl-8 pr-2 text-xs focus:border-zinc-900 focus:outline-none"
                    />
                  </div>
                </div>
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.address_line_1", "Current Street Address")}
                  </label>
                  <input
                    type="text"
                    value={addressLine1}
                    onChange={(e) => setAddressLine1(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>
              </div>
            )}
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
