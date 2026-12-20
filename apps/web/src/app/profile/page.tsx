"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  User,
  GraduationCap,
  Plus,
  CheckCircle2,
  AlertCircle,
  Building2,
  Layers,
  Sparkles,
  Save,
  ArrowRight,
} from "lucide-react";
import {
  fetchProfile,
  fetchCountries,
  createOrUpdateProfile,
  addEnrollment,
  StudentProfile,
  CountryItem,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export default function ProfilePage() {
  const { t, formatNumber, language } = useI18n();
  const localizeTerm = (term?: string | null) => {
    if (!term) return t("common.tbd", "TBD");
    const slug = term.toLowerCase().replace(/\s+/g, "_");
    return t(`term.${slug}`, term);
  };
  const displayCountryName = (code: string, fallback: string) => {
    try {
      return new Intl.DisplayNames([language.tag], { type: "region" }).of(code.toUpperCase()) || fallback;
    } catch {
      return fallback;
    }
  };
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [countries, setCountries] = useState<CountryItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"general" | "academic" | "pathway">("general");

  // Form state (blank honest defaults — never fabricate personal identity)
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [preferredName, setPreferredName] = useState("");
  const [countryCode, setCountryCode] = useState("HT");
  const [countryResidence, setCountryResidence] = useState("HT");
  const [applicantType, setApplicantType] = useState<"first_year" | "transfer" | "both">("first_year");
  const [intendedMajor, setIntendedMajor] = useState("");
  const [intendedTerm, setIntendedTerm] = useState("Fall 2027");

  // Add Enrollment state
  const [showAddEnrollment, setShowAddEnrollment] = useState(false);
  const [instName, setInstName] = useState("");
  const [instType, setInstType] = useState("secondary");
  const [instDegree, setInstDegree] = useState("Baccalauréat (Philo / NSIV)");
  const [instGPA, setInstGPA] = useState("");
  const [instScale, setInstScale] = useState("20");
  const [instCredits, setInstCredits] = useState("0");

  useEffect(() => {
    async function loadData() {
      try {
        const [p, countryList] = await Promise.all([fetchProfile(), fetchCountries()]);
        setCountries(countryList);
        if (p) {
          setProfile(p);
          setFirstName(p.first_name || "");
          setLastName(p.last_name || "");
          setPreferredName(p.preferred_first_name || "");
          if (p.country_code) setCountryCode(p.country_code);
          if (p.country_of_residence) setCountryResidence(p.country_of_residence);
          if (p.applicant_type && p.applicant_type !== "undecided") {
            setApplicantType(p.applicant_type as "first_year" | "transfer" | "both");
          }
          if (p.intended_major) setIntendedMajor(p.intended_major);
          if (p.intended_enrollment_term) setIntendedTerm(p.intended_enrollment_term);
        }
      } catch (err) {
        console.error("Failed to load profile:", err);
      }
    }
    loadData();
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveSuccess(false);
    setSaveError(null);
    try {
      const updated = await createOrUpdateProfile({
        first_name: firstName,
        last_name: lastName,
        preferred_first_name: preferredName,
        country_code: countryCode,
        country_of_residence: countryResidence,
        applicant_type: applicantType,
        intended_major: intendedMajor,
        intended_enrollment_term: intendedTerm,
      });
      setProfile(updated);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err) {
      console.error("Save failed:", err);
      setSaveError(t("prof.save_error", "Could not save profile. Please sign in and try again."));
    } finally {
      setSaving(false);
    }
  };

  const handleAddEnrollment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!instName.trim()) return;
    setSaveError(null);
    const parsedGpa = instGPA.trim() ? parseFloat(instGPA.replace(",", ".")) : undefined;
    const parsedScale = parseFloat(instScale) || 20;
    const parsedCredits = instCredits.trim() ? parseFloat(instCredits.replace(",", ".")) : 0;

    try {
      await addEnrollment({
        institution_name_manual: instName.trim(),
        institution_country: countryResidence || countryCode || "HT",
        enrollment_type: instType,
        degree_type: instDegree.trim() || undefined,
        cumulative_gpa: parsedGpa !== undefined && Number.isFinite(parsedGpa) ? parsedGpa : undefined,
        gpa_scale: parsedScale,
        total_credits_earned: Number.isFinite(parsedCredits) ? parsedCredits : 0,
        is_current_institution: true,
      });
      const reloaded = await fetchProfile();
      if (reloaded) setProfile(reloaded);
      setShowAddEnrollment(false);
      setInstName("");
      setInstGPA("");
      setInstCredits("0");
    } catch (err) {
      console.error("Add enrollment failed:", err);
      setSaveError(t("prof.save_error", "Could not save profile. Please sign in and try again."));
    }
  };

  const completionPct = profile?.profile_completion_pct ?? 0;
  const fullName = `${firstName} ${lastName}`.trim();
  const initials = `${firstName.charAt(0)}${lastName.charAt(0)}`.toUpperCase();

  const enrollmentTypeLabel = (type: string) => {
    if (type === "secondary" || type === "high_school") {
      return t("prof.inst_type_secondary", "Secondary / High School");
    }
    if (type === "community_college") {
      return t("prof.inst_type_cc", "Community College / Junior College");
    }
    return t("prof.inst_type_ug", "University / Four-Year College");
  };

  const countryOptions =
    countries.length > 0
      ? countries
      : [
          { code: "HT", name: "Haiti" },
          { code: "FR", name: "France" },
          { code: "CA", name: "Canada" },
          { code: "US", name: "United States" },
          { code: "BE", name: "Belgium" },
          { code: "CH", name: "Switzerland" },
          { code: "GB", name: "United Kingdom" },
          { code: "DE", name: "Germany" },
        ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      {/* Top Banner & Completion Progress */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-brand-600 to-indigo-600 flex items-center justify-center text-white font-bold text-2xl shadow-md shrink-0">
              {initials || <User className="w-7 h-7" />}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                  {fullName || t("prof.unnamed_student", "Your Student Profile")}
                </h1>
                <span className="text-xs px-2.5 py-1 rounded-full font-medium bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> {t("profile.badge", "Universal Profile Active")}
                </span>
              </div>
              <p className="text-sm text-slate-600 dark:text-slate-400 mt-0.5">
                {t("prof.targeting", "Targeting")}: {intendedMajor || t("common.not_set", "Not set")} &bull;{" "}
                {localizeTerm(intendedTerm)}
              </p>
            </div>
          </div>

          {/* Profile Completion Bar */}
          <div className="w-full md:w-72 bg-slate-50 dark:bg-slate-800/60 p-3.5 rounded-xl border border-slate-100 dark:border-slate-800">
            <div className="flex items-center justify-between text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
              <span>{t("profile.title", "Universal Student Profile")}</span>
              <span className="font-bold text-brand-600 dark:text-brand-400">{completionPct}%</span>
            </div>
            <div className="w-full bg-slate-200 dark:bg-slate-700 h-2.5 rounded-full overflow-hidden">
              <div
                className="bg-brand-600 h-2.5 rounded-full transition-all duration-500"
                style={{ width: `${completionPct}%` }}
              />
            </div>
            <p className="text-[11px] text-slate-500 mt-1">
              {t(
                "profile.subtitle",
                "A reusable, globally recognized student profile that adapts across university admissions requirements worldwide."
              )}
            </p>
          </div>
        </div>

        {/* Tab navigation */}
        <div className="flex flex-wrap border-b border-slate-200 dark:border-slate-800 mt-6 -mb-2 gap-6 sm:gap-8 text-sm">
          <button
            onClick={() => setActiveTab("general")}
            className={`pb-3 font-medium transition-colors border-b-2 flex items-center gap-2 ${
              activeTab === "general"
                ? "border-brand-600 text-brand-600 dark:text-brand-400 dark:border-brand-400"
                : "border-transparent text-slate-500 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            <User className="w-4 h-4" /> {t("prof.tab_identity", "Identity & Demographics")}
          </button>
          <button
            onClick={() => setActiveTab("pathway")}
            className={`pb-3 font-medium transition-colors border-b-2 flex items-center gap-2 ${
              activeTab === "pathway"
                ? "border-brand-600 text-brand-600 dark:text-brand-400 dark:border-brand-400"
                : "border-transparent text-slate-500 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            <Layers className="w-4 h-4" /> {t("prof.tab_pathway", "Pathway & Strategy")}
          </button>
          <button
            onClick={() => setActiveTab("academic")}
            className={`pb-3 font-medium transition-colors border-b-2 flex items-center gap-2 ${
              activeTab === "academic"
                ? "border-brand-600 text-brand-600 dark:text-brand-400 dark:border-brand-400"
                : "border-transparent text-slate-500 hover:text-slate-900 dark:hover:text-white"
            }`}
          >
            <GraduationCap className="w-4 h-4" /> {t("prof.tab_academic", "Academic History & Courses")}
          </button>
        </div>
      </div>

      {saveSuccess && (
        <div className="p-4 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-xl text-emerald-800 dark:text-emerald-300 text-sm flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          {t("prof.saved", "Profile saved!")}
        </div>
      )}

      {saveError && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-red-800 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
          <span>{saveError}</span>
        </div>
      )}

      <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-4 text-xs text-indigo-900">
        <p className="font-semibold">{t("prof.haiti_note_title", "Support for Haitian & International Credentials")}</p>
        <p className="mt-1 text-indigo-800">
          {t(
            "prof.haiti_note_body",
            "Enter your school and grading scale honestly (e.g., Haitian Baccalauréat Philo / NSIV on 0–20, US GPA on 4.0, or IB). When official equivalency data is unavailable, each university must confirm eligibility."
          )}
        </p>
      </div>

      {/* Main Content Sections */}
      {activeTab === "general" && (
        <form
          onSubmit={handleSaveProfile}
          className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm space-y-6"
        >
          <div className="border-b border-slate-100 dark:border-slate-800 pb-4">
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {t("prof.identity_title", "Legal Identity & International Demographics")}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              {t(
                "prof.identity_subtitle",
                "Adheres to international identity standards with multi-script and localized naming formats."
              )}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                {t("prof.first_name", "First / Given Name")}
              </label>
              <input
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                {t("prof.last_name", "Last / Family Name")}
              </label>
              <input
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                {t("prof.preferred_name", "Preferred First Name")}
              </label>
              <input
                type="text"
                value={preferredName}
                onChange={(e) => setPreferredName(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                {t("prof.citizenship", "Primary Citizenship (ISO-3166)")}
              </label>
              <select
                value={countryCode}
                onChange={(e) => setCountryCode(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                {countryOptions.map((c) => (
                  <option key={c.code} value={c.code}>
                    {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                {t("prof.residency", "Country of Residence")}
              </label>
              <select
                value={countryResidence}
                onChange={(e) => setCountryResidence(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                {countryOptions.map((c) => (
                  <option key={c.code} value={c.code}>
                    {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex justify-end pt-4">
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white font-medium text-sm flex items-center gap-2 shadow-sm transition-colors disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              {saving ? t("common.saving", "Saving...") : t("prof.save_identity", "Save Identity Changes")}
            </button>
          </div>
        </form>
      )}

      {activeTab === "pathway" && (
        <form
          onSubmit={handleSaveProfile}
          className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm space-y-6"
        >
          <div className="border-b border-slate-100 dark:border-slate-800 pb-4">
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {t("prof.pathway_title", "Admissions Pathway & Major Strategy")}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              {t(
                "prof.pathway_subtitle",
                "Select your application mode. UniGlobe supports simultaneous first-year and transfer tracking in one profile."
              )}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <label
              className={`p-4 rounded-xl border cursor-pointer transition-all ${
                applicantType === "both"
                  ? "border-brand-600 bg-brand-50/40 dark:bg-brand-950/20 ring-2 ring-brand-500/20"
                  : "border-slate-200 dark:border-slate-800 hover:border-slate-300"
              }`}
            >
              <input
                type="radio"
                name="pathway"
                value="both"
                checked={applicantType === "both"}
                onChange={() => setApplicantType("both")}
                className="sr-only"
              />
              <div className="font-semibold text-slate-900 dark:text-white text-sm flex items-center justify-between">
                {t("prof.pathway_both_title", "Dual Pathway (Recommended)")}
                {applicantType === "both" && <CheckCircle2 className="w-4 h-4 text-brand-600" />}
              </div>
              <p className="text-xs text-slate-500 mt-1">
                {t(
                  "prof.pathway_both_desc",
                  "Apply directly to four-year universities while maintaining transfer eligibility options."
                )}
              </p>
            </label>

            <label
              className={`p-4 rounded-xl border cursor-pointer transition-all ${
                applicantType === "transfer"
                  ? "border-brand-600 bg-brand-50/40 dark:bg-brand-950/20 ring-2 ring-brand-500/20"
                  : "border-slate-200 dark:border-slate-800 hover:border-slate-300"
              }`}
            >
              <input
                type="radio"
                name="pathway"
                value="transfer"
                checked={applicantType === "transfer"}
                onChange={() => setApplicantType("transfer")}
                className="sr-only"
              />
              <div className="font-semibold text-slate-900 dark:text-white text-sm flex items-center justify-between">
                {t("common.transfer_applicant", "Transfer Applicant")}
                {applicantType === "transfer" && <CheckCircle2 className="w-4 h-4 text-brand-600" />}
              </div>
              <p className="text-xs text-slate-500 mt-1">
                {t(
                  "prof.pathway_transfer_desc",
                  "For community college or university students transferring earned credits to another institution."
                )}
              </p>
            </label>

            <label
              className={`p-4 rounded-xl border cursor-pointer transition-all ${
                applicantType === "first_year"
                  ? "border-brand-600 bg-brand-50/40 dark:bg-brand-950/20 ring-2 ring-brand-500/20"
                  : "border-slate-200 dark:border-slate-800 hover:border-slate-300"
              }`}
            >
              <input
                type="radio"
                name="pathway"
                value="first_year"
                checked={applicantType === "first_year"}
                onChange={() => setApplicantType("first_year")}
                className="sr-only"
              />
              <div className="font-semibold text-slate-900 dark:text-white text-sm flex items-center justify-between">
                {t("common.first_year_applicant", "First-Year Applicant")}
                {applicantType === "first_year" && <CheckCircle2 className="w-4 h-4 text-brand-600" />}
              </div>
              <p className="text-xs text-slate-500 mt-1">
                {t(
                  "prof.pathway_fy_desc",
                  "For secondary school graduates entering undergraduate higher education for the first time."
                )}
              </p>
            </label>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                {t("prof.intended_major", "Intended Field of Study / Major")}
              </label>
              <input
                type="text"
                value={intendedMajor}
                onChange={(e) => setIntendedMajor(e.target.value)}
                placeholder={t("prof.intended_major_placeholder", "e.g. Computer Science, Medicine, Law...")}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                {t("prof.target_term", "Target Matriculation Term")}
              </label>
              <select
                value={intendedTerm}
                onChange={(e) => setIntendedTerm(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="Fall 2027">{t("term.fall_2027", "Fall 2027")}</option>
                <option value="Spring 2028">{t("term.spring_2028", "Spring 2028")}</option>
                <option value="Fall 2028">{t("term.fall_2028", "Fall 2028")}</option>
              </select>
            </div>
          </div>

          <div className="flex justify-end pt-4">
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 text-white font-medium text-sm flex items-center gap-2 shadow-sm transition-colors disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              {saving ? t("common.saving", "Saving...") : t("prof.update_strategy", "Update Strategy")}
            </button>
          </div>
        </form>
      )}

      {activeTab === "academic" && (
        <div className="space-y-6">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 shadow-sm">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-4">
              <div>
                <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                  {t("prof.history_title", "Institutional Enrollment History")}
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  {t(
                    "prof.history_subtitle",
                    "Add all secondary schools, community colleges, and higher education institutions attended."
                  )}
                </p>
              </div>
              <button
                onClick={() => setShowAddEnrollment(!showAddEnrollment)}
                className="px-3.5 py-2 rounded-xl bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-xs font-semibold flex items-center gap-1.5 self-start sm:self-auto hover:opacity-90"
              >
                <Plus className="w-3.5 h-3.5" /> {t("prof.add_institution", "Add Institution")}
              </button>
            </div>

            {/* Add Enrollment Form */}
            {showAddEnrollment && (
              <form
                onSubmit={handleAddEnrollment}
                className="mt-6 p-4 rounded-xl border border-brand-200 dark:border-brand-900 bg-brand-50/30 dark:bg-brand-950/10 space-y-4"
              >
                <h3 className="text-xs font-bold uppercase tracking-wider text-brand-700 dark:text-brand-400">
                  {t("prof.add_institution_heading", "Add Academic Institution")}
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      {t("prof.inst_name", "Institution Name")}
                    </label>
                    <input
                      type="text"
                      placeholder={t("prof.inst_name_placeholder", "e.g. Lycée Alexandre Pétion, Collège Canado-Haïtien...")}
                      value={instName}
                      onChange={(e) => setInstName(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      {t("prof.inst_type", "Institution Type")}
                    </label>
                    <select
                      value={instType}
                      onChange={(e) => setInstType(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                    >
                      <option value="secondary">{t("prof.inst_type_secondary", "Secondary / High School")}</option>
                      <option value="community_college">{t("prof.inst_type_cc", "Community College / Junior College")}</option>
                      <option value="undergraduate">{t("prof.inst_type_ug", "University / Four-Year College")}</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      {t("prof.degree_type", "Diploma / Qualification")}
                    </label>
                    <input
                      type="text"
                      value={instDegree}
                      onChange={(e) => setInstDegree(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      {t("prof.gpa_scale_label", "Grading Scale")}
                    </label>
                    <select
                      value={instScale}
                      onChange={(e) => setInstScale(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                    >
                      <option value="20">{t("prof.scale_20", "0–20 (Haitian / French Baccalauréat)")}</option>
                      <option value="4">{t("prof.scale_4", "0–4.0 (US GPA)")}</option>
                      <option value="100">{t("prof.scale_100", "0–100 (Percentage)")}</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      {t("prof.gpa_label", "Grade Average / GPA")}
                    </label>
                    <input
                      type="text"
                      value={instGPA}
                      onChange={(e) => setInstGPA(e.target.value)}
                      placeholder={instScale === "20" ? "15.5" : instScale === "100" ? "85" : "3.6"}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      {t("prof.credits_label", "Credits Earned / Hours")}
                    </label>
                    <input
                      type="text"
                      value={instCredits}
                      onChange={(e) => setInstCredits(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-sm"
                    />
                  </div>
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowAddEnrollment(false)}
                    className="px-3.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium"
                  >
                    {t("common.cancel", "Cancel")}
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-1.5 rounded-lg bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
                  >
                    {t("prof.save_institution", "Save Institution")}
                  </button>
                </div>
              </form>
            )}

            {/* List of Enrollments (strictly honest — zero fake GPA/credits or fake verification badge) */}
            <div className="divide-y divide-slate-100 dark:divide-slate-800 mt-4">
              {profile?.enrollments && profile.enrollments.length > 0 ? (
                profile.enrollments.map((enr) => (
                  <div key={enr.id} className="py-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
                    <div className="flex items-start gap-3">
                      <div className="w-10 h-10 rounded-xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center text-slate-600 dark:text-slate-300 shrink-0">
                        <Building2 className="w-5 h-5" />
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h4 className="text-sm font-semibold text-slate-900 dark:text-white">
                            {enr.institution_name_manual}
                          </h4>
                          <span className="text-[10px] font-medium uppercase px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                            {enrollmentTypeLabel(enr.enrollment_type)}
                          </span>
                        </div>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {t("prof.grade_label", "Average")}:{" "}
                          <span className="font-semibold text-slate-700 dark:text-slate-300">
                            {enr.cumulative_gpa != null
                              ? `${enr.cumulative_gpa} / ${enr.gpa_scale ?? 4.0}`
                              : t("common.not_provided", "Not provided")}
                          </span>{" "}
                          &bull; {formatNumber(enr.total_credits_earned ?? 0)}{" "}
                          {t("prof.credits_unit", "credits")}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="text-xs px-2.5 py-1 rounded-full font-medium bg-amber-50 text-amber-800 border border-amber-200">
                        {t("prof.self_reported", "Self-Reported")}
                      </span>
                    </div>
                  </div>
                ))
              ) : (
                <div className="py-8 text-center text-slate-500 text-xs">
                  {t(
                    "prof.empty_enrollments",
                    'No academic institutions recorded yet. Click "Add Institution" above to add your school history.'
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Honest Credential & Transfer Reference Card */}
          <div className="bg-indigo-50/70 border border-indigo-200 rounded-2xl p-6">
            <div className="flex items-start gap-4">
              <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                <Sparkles className="w-5 h-5" />
              </div>
              <div className="space-y-1">
                <h3 className="text-sm font-semibold text-slate-900">
                  {t("prof.articulation_title", "International & Transfer Credential Reference")}
                </h3>
                <p className="text-xs text-slate-700 leading-relaxed">
                  {t(
                    "prof.articulation_body",
                    "Review documented credit pathways and credential references for US, European, and Haitian/French diplomas. When official equivalency is unavailable, each university must confirm eligibility."
                  )}
                </p>
                <div className="pt-2">
                  <Link
                    href="/credentials"
                    className="text-xs font-semibold text-indigo-700 hover:underline flex items-center gap-1"
                  >
                    {t("prof.articulation_link", "View credential & transfer equivalency tools")}{" "}
                    <ArrowRight className="w-3 h-3" />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
