"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  ArrowRightLeft,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  GraduationCap,
  Lock,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
  User,
} from "lucide-react";
import { auth } from "@/lib/auth";
import { resolveApiBaseUrl } from "@/lib/api-config";
import { extractSafeApiErrorDetail, LOGIN_REQUEST_TIMEOUT_MS } from "@/lib/auth-client";
import { CountryItem, countryCodeToFlag, fetchCountries } from "@/lib/api-client";
import {
  evaluatePasswordStrength,
  isStudentPathway,
  StudentPathway,
  validateRegistrationInput,
} from "@/lib/pathway-routing";
import { getOnboardingRouteForPathway } from "@/lib/onboarding-engine";
import { useI18n } from "@/lib/i18n/context";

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

function RegisterFormContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { t, language, setLanguage } = useI18n();

  const rawQueryPathway = searchParams.get("pathway");
  const initialPathway: StudentPathway | null = isStudentPathway(rawQueryPathway)
    ? rawQueryPathway
    : null;

  const [selectedPathway, setSelectedPathway] = useState<StudentPathway | null>(initialPathway);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [citizenship, setCitizenship] = useState("HT");
  const [residenceCountry, setResidenceCountry] = useState("HT");
  const [residenceTouched, setResidenceTouched] = useState(false);
  const [preferredLang, setPreferredLang] = useState(
    ["fr-FR", "ht-HT", "en-US"].includes(language.tag) ? language.tag : "en-US"
  );
  const [acceptTerms, setAcceptTerms] = useState(false);

  // Optional identity enrichment fields
  const [preferredFirstName, setPreferredFirstName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [addressLine1, setAddressLine1] = useState("");
  const [city, setCity] = useState("");
  const [showOptionalDetails, setShowOptionalDetails] = useState(false);
  const [countries, setCountries] = useState<CountryItem[]>([]);

  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isStudentPathway(rawQueryPathway)) {
      setSelectedPathway(rawQueryPathway);
    }
  }, [rawQueryPathway]);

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

  const countryList = useMemo(() => {
    const base =
      countries.length > 0
        ? countries.map((c) => ({ code: c.code, name: c.name }))
        : FALLBACK_COUNTRIES;
    const ht = base.find((c) => c.code === "HT") || { code: "HT", name: "Haiti" };
    const others = base
      .filter((c) => c.code !== "HT")
      .sort((a, b) =>
        displayCountryName(a.code, a.name).localeCompare(displayCountryName(b.code, b.name))
      );
    return [ht, ...others];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [countries, language.tag]);

  const pwStrength = useMemo(() => evaluatePasswordStrength(password), [password]);

  const handleSelectPathwayStep = (pathway: StudentPathway) => {
    setSelectedPathway(pathway);
    setError(null);
    setFieldErrors({});
    router.replace(`/register?pathway=${pathway}`, { scroll: false });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const validation = validateRegistrationInput({
      firstName,
      lastName,
      email,
      password,
      confirmPassword,
      citizenshipCountry: citizenship,
      residenceCountry: residenceCountry || citizenship,
      preferredLanguage: preferredLang,
      applicantType: selectedPathway,
      acceptTerms,
    });

    if (!validation.valid || !selectedPathway) {
      setFieldErrors(validation.fieldErrors as Record<string, string>);
      setError(
        validation.summaryError ||
          t("auth.register_validation_error", "Please complete all required registration fields.")
      );
      return;
    }

    setFieldErrors({});
    setSubmitting(true);
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, LOGIN_REQUEST_TIMEOUT_MS);
    try {
      const apiBase = resolveApiBaseUrl();
      const res = await fetch(`${apiBase}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          email: email.trim(),
          password,
          confirm_password: confirmPassword,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          preferred_first_name: preferredFirstName.trim() || undefined,
          date_of_birth: dateOfBirth || undefined,
          phone_number: phoneNumber.trim() || undefined,
          preferred_language: preferredLang,
          citizenship_country: citizenship,
          country_of_residence: residenceCountry || citizenship,
          address_line_1: addressLine1.trim() || undefined,
          city: city.trim() || undefined,
          applicant_type: selectedPathway,
          accept_terms: acceptTerms,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(
          extractSafeApiErrorDetail(data, t("auth.register_failed", "Registration failed."))
        );
        return;
      }

      const confirmedPathway: StudentPathway =
        data.applicant_type === "transfer" ? "transfer" : "first_year";

      auth.setSession(data.access_token, {
        id: data.user.id,
        email: data.user.email,
        firstName: firstName.trim(),
        lastName: lastName.trim(),
        role: data.user.role || "student",
        preferredLanguage: data.user.preferred_language || preferredLang,
        applicantType: confirmedPathway,
        requiresPathwaySelection: false,
      });
      setLanguage(preferredLang);

      const destination =
        (data.user.role || "student") === "student"
          ? getOnboardingRouteForPathway(confirmedPathway)
          : "/operations";
      router.push(destination);
    } catch (err) {
      if (timedOut) {
        setError(
          t(
            "auth.login_timeout",
            "Request timed out after 15 seconds. The authentication server may be waking up or restarting — please try again."
          )
        );
      } else if (err instanceof Error && err.name === "ApiConfigurationError") {
        setError(err.message);
      } else {
        setError(t("auth.network_error", "Network error. Please verify the API is reachable."));
      }
    } finally {
      clearTimeout(timer);
      setSubmitting(false);
    }
  };

  // Step 0: If user navigated to /register directly without ?pathway=..., require explicit pathway choice first
  if (!selectedPathway) {
    return (
      <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-4xl items-center px-4 py-12">
        <div
          data-testid="register-pathway-chooser"
          className="w-full rounded-3xl border border-zinc-200 bg-white p-7 sm:p-10 shadow-sm space-y-6"
        >
          <div className="text-center max-w-2xl mx-auto space-y-2">
            <span className="inline-flex items-center rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-xs font-bold text-indigo-900">
              {t("reg.step_1_badge", "Step 1 of 2 • Select Your Applicant Pathway")}
            </span>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900">
              {t("reg.choose_pathway_title", "Which type of student account are you creating?")}
            </h1>
            <p className="text-sm text-zinc-600">
              {t(
                "reg.choose_pathway_subtitle",
                "UniGlobe creates a dedicated Student OS tailored specifically to your First-Year or Transfer journey."
              )}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <button
              type="button"
              data-testid="choose-pathway-first-year"
              onClick={() => handleSelectPathwayStep("first_year")}
              className="text-left rounded-2xl border-2 border-indigo-200 bg-indigo-50/30 p-6 hover:border-indigo-600 hover:bg-indigo-50/60 transition-all space-y-3"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white">
                <GraduationCap className="h-6 w-6" />
              </div>
              <h2 className="text-lg font-extrabold text-zinc-900">
                {t("onb.pathway.fy_title", "First-Year Applicant")}
              </h2>
              <p className="text-xs leading-relaxed text-zinc-600">
                {t(
                  "onb.pathway.fy_desc",
                  "For students applying to university for the first time, including students currently completing secondary school or who have already graduated."
                )}
              </p>
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-indigo-700">
                {t("onb.pathway.fy_cta", "Continue as First-Year Applicant")} <ArrowRight className="h-3.5 w-3.5" />
              </span>
            </button>

            <button
              type="button"
              data-testid="choose-pathway-transfer"
              onClick={() => handleSelectPathwayStep("transfer")}
              className="text-left rounded-2xl border-2 border-sky-200 bg-sky-50/30 p-6 hover:border-sky-600 hover:bg-sky-50/60 transition-all space-y-3"
            >
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-900 text-white">
                <ArrowRightLeft className="h-6 w-6 text-sky-300" />
              </div>
              <h2 className="text-lg font-extrabold text-zinc-900">
                {t("onb.pathway.tr_title", "Transfer Applicant")}
              </h2>
              <p className="text-xs leading-relaxed text-zinc-600">
                {t(
                  "onb.pathway.tr_desc",
                  "For students who have attended or are currently attending a university or college and want to transfer to another institution."
                )}
              </p>
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-sky-700">
                {t("onb.pathway.tr_cta", "Continue as Transfer Applicant")}{" "}
                <ArrowRight className="h-3.5 w-3.5" />
              </span>
            </button>
          </div>

          <p className="text-center text-xs text-zinc-600 pt-2">
            {t("auth.have_account", "Already have an account?")}{" "}
            <Link href="/login" className="font-bold text-indigo-700 hover:underline">
              {t("auth.sign_in", "Sign In")}
            </Link>
          </p>
        </div>
      </div>
    );
  }

  const isTransfer = selectedPathway === "transfer";

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-2xl items-center px-4 py-10">
      <div className="w-full rounded-3xl border border-zinc-200 bg-white p-7 sm:p-9 shadow-sm">
        <div className="mb-5 flex items-center justify-between gap-2">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-600 hover:text-zinc-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>{t("reg.back_to_pathways", "Back to Pathway Selection")}</span>
          </Link>
          <button
            type="button"
            data-testid="register-switch-pathway-btn"
            onClick={() => handleSelectPathwayStep(isTransfer ? "first_year" : "transfer")}
            className="text-xs font-semibold text-indigo-700 hover:underline"
          >
            {isTransfer
              ? t("reg.switch_to_fy", "Need a First-Year Account instead?")
              : t("reg.switch_to_transfer", "Need a Transfer Account instead?")}
          </button>
        </div>

        {/* Locked Visible Applicant Pathway Header Card */}
        <div
          data-testid="register-selected-pathway"
          className={`mb-6 rounded-2xl border p-4 flex items-start gap-3.5 ${
            isTransfer
              ? "border-sky-200 bg-sky-50/70 text-sky-950"
              : "border-indigo-200 bg-indigo-50/70 text-indigo-950"
          }`}
        >
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-white ${
              isTransfer ? "bg-zinc-900" : "bg-indigo-600"
            }`}
          >
            {isTransfer ? (
              <ArrowRightLeft className="h-5 w-5 text-sky-300" />
            ) : (
              <GraduationCap className="h-5 w-5" />
            )}
          </div>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider opacity-80">
                {t("app.applicant_pathway", "Applicant Pathway")}:
              </span>
              <span
                data-testid="register-pathway-badge"
                className="rounded-full bg-white px-2.5 py-0.5 text-xs font-extrabold shadow-2xs"
              >
                {isTransfer
                  ? t("landing.transfer_title", "Transfer Student")
                  : t("landing.fy_title", "First-Year Student")}
              </span>
            </div>
            <p className="text-xs leading-relaxed opacity-90">
              {isTransfer
                ? t(
                    "reg.transfer_banner_desc",
                    "Creates your dedicated Transfer Student OS (/transfer) with college transcript tracking, 3-tier course equivalency evaluation, and transfer workspaces."
                  )
                : t(
                    "reg.fy_banner_desc",
                    "Creates your dedicated First-Year Student OS (/first-year) with secondary school profile, essays, recommendations, scholarships, and first-year workspaces."
                  )}
            </p>
          </div>
        </div>

        <div className="mb-6">
          <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900">
            {isTransfer
              ? t("reg.title_transfer", "Create Your Transfer Student Account")
              : t("reg.title_fy", "Create Your First-Year Student Account")}
          </h1>
          <p className="mt-1 text-sm text-zinc-600">
            {t(
              "auth.register_subtitle",
              "One profile to discover universities worldwide, track requirements, and prepare official applications."
            )}
          </p>
        </div>

        {error && (
          <div
            role="alert"
            aria-live="assertive"
            data-testid="register-error-banner"
            className="mb-5 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-3 text-xs font-medium text-red-800"
          >
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-red-600" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {/* First Name & Last Name */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label htmlFor="reg-first-name" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.first_name", "First Name")} *
              </label>
              <div className="relative">
                <User className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
                <input
                  id="reg-first-name"
                  type="text"
                  required
                  autoComplete="given-name"
                  aria-invalid={Boolean(fieldErrors.firstName)}
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
                />
              </div>
            </div>
            <div>
              <label htmlFor="reg-last-name" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.last_name", "Last Name")} *
              </label>
              <input
                id="reg-last-name"
                type="text"
                required
                autoComplete="family-name"
                aria-invalid={Boolean(fieldErrors.lastName)}
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              />
            </div>
          </div>

          {/* Email Address */}
          <div>
            <label htmlFor="reg-email" className="mb-1 block text-xs font-semibold text-zinc-700">
              {t("auth.email", "Email Address")} *
            </label>
            <div className="relative">
              <Mail className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
              <input
                id="reg-email"
                type="email"
                required
                autoComplete="email"
                aria-invalid={Boolean(fieldErrors.email)}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="student@example.edu"
                className="w-full rounded-xl border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
              />
            </div>
          </div>

          {/* Password & Confirm Password */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label htmlFor="reg-password" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.password", "Password")} *
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
                <input
                  id="reg-password"
                  type="password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  aria-invalid={Boolean(fieldErrors.password)}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="reg-confirm-password" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.confirm_password", "Confirm Password")} *
              </label>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
                <input
                  id="reg-confirm-password"
                  type="password"
                  required
                  minLength={8}
                  autoComplete="new-password"
                  aria-invalid={Boolean(fieldErrors.confirmPassword)}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white py-2 pl-9 pr-3 text-sm focus:border-zinc-900 focus:outline-none"
                />
              </div>
            </div>
          </div>

          {/* Live Password Strength Indicator */}
          <div className="flex flex-wrap items-center gap-3 text-[11px] text-zinc-600">
            <span className={pwStrength.minLength ? "text-emerald-700 font-semibold" : ""}>
              • {t("reg.pw_rule_len", "8+ characters")}
            </span>
            <span className={pwStrength.hasLetter ? "text-emerald-700 font-semibold" : ""}>
              • {t("reg.pw_rule_letter", "At least 1 letter")}
            </span>
            <span className={pwStrength.hasNumberOrSymbol ? "text-emerald-700 font-semibold" : ""}>
              • {t("reg.pw_rule_num", "At least 1 number or symbol")}
            </span>
            {confirmPassword.length > 0 && (
              <span
                className={
                  password === confirmPassword
                    ? "text-emerald-700 font-semibold"
                    : "text-red-600 font-semibold"
                }
              >
                •{" "}
                {password === confirmPassword
                  ? t("reg.pw_match_ok", "Passwords match")
                  : t("reg.pw_match_err", "Passwords do not match")}
              </span>
            )}
          </div>

          {/* Country of Citizenship & Country of Residence */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label htmlFor="reg-citizenship" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.citizenship", "Country of Citizenship")} *
              </label>
              <select
                id="reg-citizenship"
                value={citizenship}
                onChange={(e) => {
                  const next = e.target.value;
                  setCitizenship(next);
                  if (!residenceTouched) setResidenceCountry(next);
                }}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                {countryList.map((c) => (
                  <option key={c.code} value={c.code}>
                    {countryCodeToFlag(c.code)} {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="reg-residence" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("prof.residency", "Country of Residence")} *
              </label>
              <select
                id="reg-residence"
                value={residenceCountry}
                onChange={(e) => {
                  setResidenceCountry(e.target.value);
                  setResidenceTouched(true);
                }}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                {countryList.map((c) => (
                  <option key={c.code} value={c.code}>
                    {countryCodeToFlag(c.code)} {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Preferred Platform Language & Visible Locked Pathway Field */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label htmlFor="reg-language" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("auth.preferred_language", "Preferred Platform Language")} *
              </label>
              <select
                id="reg-language"
                value={preferredLang}
                onChange={(e) => {
                  setPreferredLang(e.target.value);
                  setLanguage(e.target.value);
                }}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
              >
                <option value="en-US">🇺🇸 English</option>
                <option value="fr-FR">🇫🇷 Français</option>
                <option value="ht-HT">🇭🇹 Kreyòl Ayisyen</option>
              </select>
            </div>

            <div>
              <label htmlFor="reg-pathway-readonly" className="mb-1 block text-xs font-semibold text-zinc-700">
                {t("app.applicant_pathway", "Applicant Pathway")}
              </label>
              <div
                id="reg-pathway-readonly"
                aria-readonly="true"
                className="flex items-center justify-between rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm font-bold text-zinc-900"
              >
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  {isTransfer
                    ? t("landing.transfer_title", "Transfer Student")
                    : t("landing.fy_title", "First-Year Student")}
                </span>
                <span className="text-[10px] font-semibold uppercase text-zinc-500">
                  {isTransfer ? "/transfer" : "/first-year"}
                </span>
              </div>
            </div>
          </div>

          {/* Optional Stage 1 Details */}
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
                  <label htmlFor="reg-pref-name" className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.preferred_name", "Preferred First Name")}
                  </label>
                  <input
                    id="reg-pref-name"
                    type="text"
                    value={preferredFirstName}
                    onChange={(e) => setPreferredFirstName(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor="reg-dob" className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.date_of_birth", "Date of Birth")}
                  </label>
                  <div className="relative">
                    <Calendar className="absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      id="reg-dob"
                      type="date"
                      value={dateOfBirth}
                      onChange={(e) => setDateOfBirth(e.target.value)}
                      className="w-full rounded-lg border border-zinc-300 bg-white py-1.5 pl-8 pr-2 text-xs focus:border-zinc-900 focus:outline-none"
                    />
                  </div>
                </div>
                <div>
                  <label htmlFor="reg-phone" className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.phone_number", "Phone Number")}
                  </label>
                  <div className="relative">
                    <Phone className="absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      id="reg-phone"
                      type="tel"
                      value={phoneNumber}
                      onChange={(e) => setPhoneNumber(e.target.value)}
                      placeholder="+509 ..."
                      className="w-full rounded-lg border border-zinc-300 bg-white py-1.5 pl-8 pr-2 text-xs focus:border-zinc-900 focus:outline-none"
                    />
                  </div>
                </div>
                <div>
                  <label htmlFor="reg-city" className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.city", "Current City")}
                  </label>
                  <div className="relative">
                    <MapPin className="absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
                    <input
                      id="reg-city"
                      type="text"
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      placeholder="Port-au-Prince, Montréal, Paris..."
                      className="w-full rounded-lg border border-zinc-300 bg-white py-1.5 pl-8 pr-2 text-xs focus:border-zinc-900 focus:outline-none"
                    />
                  </div>
                </div>
                <div className="sm:col-span-2">
                  <label htmlFor="reg-addr" className="mb-1 block text-[11px] font-semibold text-zinc-700">
                    {t("prof.address_line_1", "Current Street Address")}
                  </label>
                  <input
                    id="reg-addr"
                    type="text"
                    value={addressLine1}
                    onChange={(e) => setAddressLine1(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs focus:border-zinc-900 focus:outline-none"
                  />
                </div>
              </div>
            )}
          </div>

          {/* Terms of Service & Privacy Policy Acceptance */}
          <label
            htmlFor="reg-accept-terms"
            className={`flex items-start gap-2.5 rounded-xl border p-3.5 text-xs cursor-pointer ${
              fieldErrors.acceptTerms
                ? "border-red-300 bg-red-50/50 text-red-900"
                : "border-zinc-200 bg-zinc-50/50 text-zinc-700"
            }`}
          >
            <input
              id="reg-accept-terms"
              data-testid="register-accept-terms"
              type="checkbox"
              checked={acceptTerms}
              onChange={(e) => setAcceptTerms(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-zinc-300 text-indigo-600 focus:ring-indigo-600"
            />
            <span className="leading-relaxed">
              <ShieldCheck className="inline h-3.5 w-3.5 text-emerald-600 mr-1 -mt-0.5" />
              {t(
                "reg.terms_agreement",
                "I agree to UniGlobe's Terms of Service and Privacy Policy, and understand that my account will be initialized under the selected applicant pathway."
              )}{" "}
              *
            </span>
          </label>

          <button
            type="submit"
            data-testid="register-submit-btn"
            disabled={submitting}
            className={`flex w-full items-center justify-center gap-2 rounded-xl py-3 text-sm font-bold text-white shadow-xs disabled:opacity-60 transition-colors ${
              isTransfer ? "bg-zinc-900 hover:bg-zinc-800" : "bg-indigo-600 hover:bg-indigo-700"
            }`}
          >
            <span>
              {submitting
                ? t("common.creating", "Creating...")
                : isTransfer
                  ? t("landing.cta_create_transfer", "Create Transfer Account")
                  : t("landing.cta_create_fy", "Create First-Year Account")}
            </span>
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

export default function RegisterPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-xl px-4 py-16 text-center text-sm text-zinc-500">
          Loading pathway registration...
        </div>
      }
    >
      <RegisterFormContent />
    </Suspense>
  );
}
