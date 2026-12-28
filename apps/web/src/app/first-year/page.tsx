"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Bookmark,
  Building2,
  Calendar,
  CheckCircle2,
  Coins,
  Compass,
  FileText,
  GraduationCap,
  Loader2,
  LogIn,
  PenLine,
  Plus,
  Save,
  School,
  Send,
  Sparkles,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import {
  ApplicationCreationError,
  ApplicationCreationErrorCode,
  ApplicationWorkspace,
  countryCodeToFlag,
  createApplication,
  fetchApplications,
  fetchFirstYearDashboard,
  fetchFirstYearProfile,
  FirstYearDashboardSummary,
  FirstYearProfileRecord,
  InstitutionAutocompleteItem,
  isValidInstitutionUuid,
  refreshApplicationChecklist,
  updateFirstYearProfile,
} from "@/lib/api-client";
import { auth } from "@/lib/auth";
import { ApplicationDestinationAction } from "@/components/applications/ApplicationDestinationAction";
import { PathwayRouteGuard } from "@/components/auth/PathwayRouteGuard";
import { FIRST_YEAR_OS_TOOLS } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";
import { CountryUniversityFilterBar } from "@/components/universities/CountryUniversityFilterBar";
import {
  detectCountryUniversityConflict,
  normalizeCountryTokenClient,
  serializeFilterQueryParams,
  splitCsvUnique,
} from "@/lib/filter-state";

function FirstYearStudentOsContent() {
  const { t } = useI18n();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [dashboard, setDashboard] = useState<FirstYearDashboardSummary | null>(null);
  const [fyProfile, setFyProfile] = useState<FirstYearProfileRecord | null>(null);
  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
  const [loadingOs, setLoadingOs] = useState(true);

  // Secondary School & First-Year Academic Profile form state
  const [showProfileEditor, setShowProfileEditor] = useState(false);
  const [schoolName, setSchoolName] = useState("");
  const [schoolCountry, setSchoolCountry] = useState("HT");
  const [graduationDate, setGraduationDate] = useState("2027-06-15");
  const [curriculum, setCurriculum] = useState("Haitian Baccalauréat (NSIV / Philo)");
  const [examSystem, setExamSystem] = useState("Baccalauréat");
  const [examResults, setExamResults] = useState("");
  const [secGpa, setSecGpa] = useState("");
  const [secGpaScale, setSecGpaScale] = useState("20");
  const [counselorName, setCounselorName] = useState("");
  const [counselorEmail, setCounselorEmail] = useState("");
  const [entryTerm, setEntryTerm] = useState("Fall 2027");
  const [savingFyProfile, setSavingFyProfile] = useState(false);
  const [fySaveMessage, setFySaveMessage] = useState<string | null>(null);

  // Workspace creation controls
  const [selectedCountries, setSelectedCountries] = useState<string[]>(
    Array.from(
      new Set(
        splitCsvUnique(searchParams.get("country_codes") || searchParams.get("country"))
          .map((c) => normalizeCountryTokenClient(c))
          .filter(Boolean)
      )
    )
  );
  const initialInstIds = splitCsvUnique(
    searchParams.get("institution_ids") || searchParams.get("institution_id")
  );
  const [selectedInstId, setSelectedInstId] = useState<string>(initialInstIds[0] || "");
  const [selectedInstItem, setSelectedInstItem] = useState<InstitutionAutocompleteItem | null>(null);
  const [major, setMajor] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: "success" | "error";
    code?: ApplicationCreationErrorCode;
    message: string;
  } | null>(null);
  const inFlightRef = useRef(false);

  const hydrateFyForm = useCallback((rec: FirstYearProfileRecord | null) => {
    if (!rec) return;
    setFyProfile(rec);
    setSchoolName(rec.secondary_school_name || "");
    setSchoolCountry(rec.secondary_school_country || "HT");
    setGraduationDate(rec.graduation_date || "2027-06-15");
    setCurriculum(rec.high_school_curriculum || "Haitian Baccalauréat (NSIV / Philo)");
    setExamSystem(rec.examination_system || "Baccalauréat");
    setExamResults(rec.predicted_or_final_results || "");
    setSecGpa(rec.secondary_gpa !== null && rec.secondary_gpa !== undefined ? String(rec.secondary_gpa) : "");
    setSecGpaScale(
      rec.secondary_gpa_scale !== null && rec.secondary_gpa_scale !== undefined
        ? String(rec.secondary_gpa_scale)
        : "20"
    );
    setCounselorName(rec.counselor_name || "");
    setCounselorEmail(rec.counselor_email || "");
  }, []);

  const reloadAll = useCallback(async () => {
    setLoadingOs(true);
    try {
      const [dashData, profData, appsData] = await Promise.all([
        fetchFirstYearDashboard(),
        fetchFirstYearProfile(),
        fetchApplications("first_year"),
      ]);
      setDashboard(dashData);
      hydrateFyForm(profData);
      setApplications(appsData);
    } catch (err) {
      console.error("Error loading First-Year Student OS:", err);
    } finally {
      setLoadingOs(false);
    }
  }, [hydrateFyForm]);

  useEffect(() => {
    reloadAll();
  }, [reloadAll]);

  useEffect(() => {
    const qs = serializeFilterQueryParams({
      countryCodes: selectedCountries,
      institutionIds: selectedInstId ? [selectedInstId] : [],
    });
    const targetUrl = qs ? `${pathname}?${qs}` : pathname;
    router.replace(targetUrl, { scroll: false });
  }, [pathname, router, selectedCountries, selectedInstId]);

  const conflictState = useMemo(
    () =>
      detectCountryUniversityConflict(
        selectedCountries,
        selectedInstItem ? [selectedInstItem] : []
      ),
    [selectedCountries, selectedInstItem]
  );

  const handleSaveFySubprofile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingFyProfile(true);
    setFySaveMessage(null);
    try {
      const parsedGpa = secGpa.trim() ? parseFloat(secGpa.replace(",", ".")) : null;
      const parsedScale = secGpaScale.trim() ? parseFloat(secGpaScale) : 20;
      const updated = await updateFirstYearProfile({
        secondary_school_name: schoolName.trim() || null,
        secondary_school_country: schoolCountry.trim().toUpperCase() || null,
        graduation_date: graduationDate || null,
        high_school_curriculum: curriculum.trim() || null,
        examination_system: examSystem.trim() || null,
        predicted_or_final_results: examResults.trim() || null,
        secondary_gpa: parsedGpa !== null && Number.isFinite(parsedGpa) ? parsedGpa : null,
        secondary_gpa_scale: Number.isFinite(parsedScale) ? parsedScale : 20,
        counselor_name: counselorName.trim() || null,
        counselor_email: counselorEmail.trim() || null,
      });
      hydrateFyForm(updated);
      const refreshedDash = await fetchFirstYearDashboard();
      if (refreshedDash) setDashboard(refreshedDash);
      setFySaveMessage(t("fy.profile_saved", "First-Year secondary school profile saved."));
      setShowProfileEditor(false);
    } catch (err) {
      setFySaveMessage(
        err instanceof Error ? err.message : t("prof.save_error", "Could not save profile.")
      );
    } finally {
      setSavingFyProfile(false);
    }
  };

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (inFlightRef.current || submitting || conflictState.conflict) return;
    if (!selectedInstId || !isValidInstitutionUuid(selectedInstId)) {
      setFeedback({
        kind: "error",
        code: "invalid_institution",
        message: t(
          "transfer.err_select_inst_msg",
          "Please search and select a valid university before creating a workspace."
        ),
      });
      return;
    }
    const currentSession = auth.getSession();
    const currentHeaders = auth.getAuthHeader();
    if (!currentSession.isAuthenticated || !currentHeaders.Authorization) {
      setFeedback({
        kind: "error",
        code: "auth_required",
        message: t(
          "transfer.err_auth_msg",
          "Please sign in to your UniGlobe student account to create an application workspace."
        ),
      });
      return;
    }

    inFlightRef.current = true;
    setSubmitting(true);
    setFeedback(null);
    try {
      const newApp = await createApplication(
        selectedInstId,
        "first_year",
        major.trim() || undefined,
        entryTerm || undefined
      );
      setApplications((prev) => [newApp, ...prev.filter((a) => a.id !== newApp.id)]);
      setFeedback({
        kind: "success",
        message: t("fy.success_msg", "First-year application workspace ready for {name}.").replace(
          "{name}",
          newApp.institution?.official_name || selectedInstItem?.official_name || "Institution"
        ),
      });
      const refreshedDash = await fetchFirstYearDashboard().catch(() => null);
      if (refreshedDash) setDashboard(refreshedDash);
    } catch (err) {
      if (err instanceof ApplicationCreationError) {
        setFeedback({ kind: "error", code: err.code, message: err.message });
      } else {
        setFeedback({
          kind: "error",
          code: "server_error",
          message: t(
            "fy.err_server_fallback",
            "An unexpected error occurred while creating your first-year workspace. Please try again."
          ),
        });
      }
    } finally {
      inFlightRef.current = false;
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
      {/* First-Year Student OS Welcome Header */}
      <div className="rounded-3xl border border-indigo-200 bg-gradient-to-r from-indigo-50 via-white to-violet-50/70 p-6 sm:p-8 shadow-2xs">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-3 py-1 text-xs font-bold text-indigo-900 mb-3">
              <GraduationCap className="h-4 w-4" />
              <span>{t("fy.os_badge", "First-Year Student OS • Undergraduate Admissions")}</span>
            </div>
            <h1
              data-testid="first-year-dashboard-heading"
              className="text-2xl sm:text-3xl font-extrabold text-zinc-950 tracking-tight"
            >
              {t("fy.welcome_heading", "Welcome, {name}").replace(
                "{name}",
                dashboard?.student_name || t("landing.fy_title", "First-Year Student")
              )}
            </h1>
            <p className="mt-2 text-sm text-zinc-600 max-w-2xl">
              {t(
                "fy.subtitle",
                "Manage your secondary school record, national examinations, personal statements, teacher recommendations, scholarships, and official first-year university applications in one dedicated workspace."
              )}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/onboarding/first-year"
              data-testid="fy-guided-onboarding-link"
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-indigo-700"
            >
              <Sparkles className="h-4 w-4" />
              <span>{t("onb.fy_wizard_btn", "First-Year Profile Wizard")}</span>
            </Link>
            <button
              type="button"
              data-testid="toggle-fy-profile-editor-btn"
              onClick={() => setShowProfileEditor((prev) => !prev)}
              className="inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-white px-4 py-2.5 text-xs font-bold text-indigo-800 hover:bg-indigo-50"
            >
              <School className="h-4 w-4" />
              <span>{t("fy.edit_secondary_btn", "Secondary School & Exams")}</span>
            </button>
            <Link
              href="/universities?pathway=first_year"
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              <Compass className="h-4 w-4 text-indigo-600" />
              <span>{t("fy.tool_discovery", "Global University Discovery")}</span>
            </Link>
            <Link
              href="/documents"
              data-testid="fy-document-vault-link"
              className="inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-white px-4 py-2.5 text-xs font-bold text-indigo-800 hover:bg-indigo-50"
            >
              <FileText className="h-4 w-4 text-indigo-600" />
              <span>{t("vault.nav_short", "Document Vault")}</span>
            </Link>
            <Link
              href="/recommendations"
              data-testid="fy-recommendations-link"
              className="inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-white px-4 py-2.5 text-xs font-bold text-indigo-800 hover:bg-indigo-50"
            >
              <Compass className="h-4 w-4 text-indigo-600" />
              <span>{t("rec.nav_title", "Recommendations")}</span>
            </Link>
            <Link
              href="/profile"
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              <FileText className="h-4 w-4 text-zinc-500" />
              <span>{t("nav.profile", "Student Profile")}</span>
            </Link>
          </div>
        </div>

        {/* Dedicated 14-Tool First-Year Student OS Navigation Strip (Zero Transfer Tools) */}
        <nav
          aria-label={t("fy.tools_nav_aria", "First-Year Student OS Tools")}
          data-testid="first-year-os-tools-nav"
          className="mt-6 pt-5 border-t border-indigo-100 flex flex-wrap gap-1.5"
        >
          {FIRST_YEAR_OS_TOOLS.map((tool) => (
            <Link
              key={tool.id}
              href={tool.href}
              data-testid={`fy-os-tool-${tool.number}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200/80 bg-white/90 px-3 py-1 text-[11px] font-semibold text-zinc-800 hover:border-indigo-500 hover:text-indigo-800 transition-colors"
            >
              <span className="text-[10px] font-extrabold text-indigo-600">{tool.number}.</span>
              <span>{t(tool.labelKey, tool.fallbackLabel)}</span>
            </Link>
          ))}
        </nav>
      </div>

      {fySaveMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900 flex items-center justify-between"
        >
          <span>{fySaveMessage}</span>
          <button type="button" onClick={() => setFySaveMessage(null)}>
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Collapsible Secondary School & National Examination Profile Editor */}
      {showProfileEditor && (
        <form
          onSubmit={handleSaveFySubprofile}
          data-testid="first-year-subprofile-card"
          className="rounded-2xl border border-indigo-200 bg-white p-6 shadow-xs space-y-4"
        >
          <div className="flex items-center justify-between border-b border-zinc-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-zinc-900">
                {t("fy.sec_profile_title", "First-Year Secondary School, Curriculum & Exam Profile")}
              </h2>
              <p className="text-xs text-zinc-500">
                {t(
                  "fy.sec_profile_desc",
                  "Stored in your dedicated FirstYearProfile for high school transcripts, predicted/final national exams, and counselor recommendations."
                )}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowProfileEditor(false)}
              className="text-xs font-semibold text-zinc-500 hover:text-zinc-800"
            >
              {t("common.cancel", "Cancel")}
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.school_name", "Secondary / High School Name")}
              </label>
              <input
                type="text"
                value={schoolName}
                onChange={(e) => setSchoolName(e.target.value)}
                placeholder="e.g. Collège Saint-Louis de Bourdon, Lycée Alexandre Pétion..."
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.school_country", "School Country Code")}
              </label>
              <input
                type="text"
                maxLength={2}
                value={schoolCountry}
                onChange={(e) => setSchoolCountry(e.target.value.toUpperCase())}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs uppercase"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.grad_date", "Graduation Date")}
              </label>
              <input
                type="date"
                value={graduationDate}
                onChange={(e) => setGraduationDate(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.curriculum", "Secondary Curriculum")}
              </label>
              <input
                type="text"
                value={curriculum}
                onChange={(e) => setCurriculum(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.exam_system", "National / International Exam")}
              </label>
              <input
                type="text"
                value={examSystem}
                onChange={(e) => setExamSystem(e.target.value)}
                placeholder="Baccalauréat, IB, A-Levels, SAT..."
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.exam_results", "Predicted or Final Exam Results")}
              </label>
              <input
                type="text"
                value={examResults}
                onChange={(e) => setExamResults(e.target.value)}
                placeholder="e.g. 16.4/20 Mention Très Bien"
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("fy.sec_gpa", "Average / GPA")}
                </label>
                <input
                  type="text"
                  value={secGpa}
                  onChange={(e) => setSecGpa(e.target.value)}
                  placeholder="16.2"
                  className="w-full rounded-xl border border-zinc-300 bg-white px-2.5 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("fy.sec_scale", "Scale")}
                </label>
                <select
                  value={secGpaScale}
                  onChange={(e) => setSecGpaScale(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white px-2 py-2 text-xs"
                >
                  <option value="20">/ 20</option>
                  <option value="4">/ 4.0</option>
                  <option value="100">/ 100</option>
                  <option value="45">/ 45 (IB)</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.counselor_name", "School Counselor Name")}
              </label>
              <input
                type="text"
                value={counselorName}
                onChange={(e) => setCounselorName(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fy.counselor_email", "School Counselor Email")}
              </label>
              <input
                type="email"
                value={counselorEmail}
                onChange={(e) => setCounselorEmail(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("app.intended_term", "Intended Entry Term")}
              </label>
              <select
                value={entryTerm}
                onChange={(e) => setEntryTerm(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              >
                <option value="Fall 2027">{t("term.fall_2027", "Fall 2027")}</option>
                <option value="Spring 2028">{t("term.spring_2028", "Spring 2028")}</option>
                <option value="Fall 2028">{t("term.fall_2028", "Fall 2028")}</option>
              </select>
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={savingFyProfile}
              className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              <span>
                {savingFyProfile
                  ? t("common.saving", "Saving...")
                  : t("fy.save_sec_btn", "Save First-Year Academic Profile")}
              </span>
            </button>
          </div>
        </form>
      )}

      {/* Section 4A — Dedicated First-Year Dashboard Intelligence Cards */}
      <section
        aria-label={t("fy.dashboard_section_aria", "First-Year Dashboard Metrics")}
        data-testid="first-year-dashboard-grid"
        className="space-y-4"
      >
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("fy.card_profile_pct", "First-Year Profile Completion")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-indigo-700">
                {dashboard?.profile_completion_pct ?? 0}%
              </span>
              <span className="text-[11px] text-zinc-500">
                {fyProfile?.secondary_school_name || t("fy.add_school_hint", "Add secondary school")}
              </span>
            </div>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("fy.card_saved_unis", "Universities Saved")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-zinc-900">
                {dashboard?.saved_universities_count ?? 0}
              </span>
              <Link href="/universities?pathway=first_year" className="text-[11px] font-bold text-indigo-600 hover:underline">
                <Bookmark className="inline h-3 w-3 mr-0.5" />
                {t("common.explore", "Explore")}
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("fy.card_active_apps", "Active First-Year Applications")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-zinc-900">
                {applications.length || dashboard?.active_applications_count || 0}
              </span>
              <Link href="/applications" className="text-[11px] font-bold text-indigo-600 hover:underline">
                {t("fy.view_tracker", "Open Tracker")}
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("fy.card_missing_reqs", "Missing First-Year Requirements")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-amber-700">
                {dashboard?.missing_requirements?.length ?? 0}
              </span>
              <span className="text-[11px] text-zinc-500">
                {dashboard?.upcoming_deadlines?.length ?? 0}{" "}
                {t("fy.deadlines_short", "upcoming deadlines")}
              </span>
            </div>
          </div>
        </div>

        {/* Second Row: Essays, Recommendations, Financial Aid, and Upcoming Deadlines */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3.5">
          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <PenLine className="h-3.5 w-3.5 text-indigo-600" />
                  {t("fy.card_essays", "Essay Completion")}
                </span>
                <span className="text-indigo-700">
                  {dashboard?.essay_progress.completed ?? 0}/
                  {dashboard?.essay_progress.total ?? 0}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500">
                {t(
                  "fy.card_essays_desc",
                  "Personal statement & university supplemental prompts."
                )}
              </p>
            </div>
            <Link
              href="/applications?tab=essays"
              className="mt-3 text-[11px] font-bold text-indigo-600 hover:underline inline-flex items-center gap-1"
            >
              {t("fy.open_essay_studio", "Open Essay Workspace")} <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <Users className="h-3.5 w-3.5 text-indigo-600" />
                  {t("fy.card_recs", "Recommendation Progress")}
                </span>
                <span className="text-indigo-700">
                  {dashboard?.recommendation_progress.completed ?? 0}/
                  {dashboard?.recommendation_progress.assigned_to_applications ?? 0}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500">
                {dashboard?.recommendation_progress.recommenders_saved ?? 0}{" "}
                {t("fy.card_recs_saved", "teachers & school counselors saved.")}
              </p>
            </div>
            <Link
              href="/applications?tab=recommendations"
              className="mt-3 text-[11px] font-bold text-indigo-600 hover:underline inline-flex items-center gap-1"
            >
              {t("fy.manage_recommenders", "Manage Recommendations")} <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <Coins className="h-3.5 w-3.5 text-emerald-600" />
                  {t("fy.card_fin_aid", "Scholarships & Net Price")}
                </span>
                <span className="text-emerald-700">
                  {dashboard?.financial_aid_progress.configured
                    ? t("fy.configured", "Active")
                    : t("fy.setup", "Set Budget")}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500">
                {dashboard?.financial_aid_progress.annual_budget_amount
                  ? `${dashboard.financial_aid_progress.annual_budget_amount.toLocaleString()} ${dashboard.financial_aid_progress.annual_budget_currency || "USD"}/yr`
                  : t("fy.card_fin_aid_desc", "Match verified international first-year scholarships.")}
              </p>
            </div>
            <Link
              href="/financial"
              className="mt-3 text-[11px] font-bold text-emerald-700 hover:underline inline-flex items-center gap-1"
            >
              {t("fy.open_scholarships", "Scholarships & Net Price")} <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="h-3.5 w-3.5 text-amber-600" />
                  {t("fy.card_deadlines", "Upcoming First-Year Deadlines")}
                </span>
                <span className="text-amber-700">{dashboard?.upcoming_deadlines?.length ?? 0}</span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500 truncate">
                {dashboard?.upcoming_deadlines?.[0]
                  ? `${dashboard.upcoming_deadlines[0].institution_name} (${dashboard.upcoming_deadlines[0].deadline_date || "TBD"})`
                  : t("fy.no_urgent_deadlines", "Add a target institution to track Early & Regular deadlines.")}
              </p>
            </div>
            <Link
              href="/applications?tab=deadlines"
              className="mt-3 text-[11px] font-bold text-amber-700 hover:underline inline-flex items-center gap-1"
            >
              {t("fy.open_deadlines", "View Deadlines Calendar")} <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>

        {/* Personalized First-Year University Recommendations */}
        {dashboard?.personalized_recommendations && dashboard.personalized_recommendations.length > 0 && (
          <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-2xs">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-indigo-600" />
                <h2 className="text-sm font-bold text-zinc-900">
                  {t("fy.personalized_recs_title", "Personalized First-Year University Recommendations")}
                </h2>
              </div>
              <Link href="/matching" className="text-xs font-bold text-indigo-600 hover:underline">
                {t("fy.open_full_matching", "Open First-Year Match Engine →")}
              </Link>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {dashboard.personalized_recommendations.map((rec) => (
                <div
                  key={rec.institution_id}
                  className="rounded-xl border border-zinc-200 bg-zinc-50/60 p-3.5 flex flex-col justify-between gap-2"
                >
                  <div>
                    <span className="text-xs font-semibold text-zinc-500">
                      {countryCodeToFlag(rec.country_code)} {rec.country_code}
                      {rec.city ? ` • ${rec.city}` : ""}
                    </span>
                    <h3 className="mt-1 text-xs font-bold text-zinc-900 line-clamp-2">
                      {rec.official_name}
                    </h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedInstId(rec.institution_id);
                      setSelectedCountries([]);
                    }}
                    className="text-left text-[11px] font-bold text-indigo-700 hover:underline"
                  >
                    + {t("fy.select_for_workspace", "Select for First-Year Workspace")}
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Main Workspace Grid */}
      <div id="workspaces" className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Create First-Year Application Workspace */}
        <div className="lg:col-span-1">
          <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs sticky top-24">
            <h2 className="text-base font-bold text-zinc-900 flex items-center gap-2">
              <Plus className="h-4 w-4 text-indigo-600" />
              {t("fy.add_target_heading", "Add First-Year Target Institution")}
            </h2>
            <p className="mt-1 text-xs text-zinc-500">
              {t(
                "fy.add_target_desc",
                "Filter by Country and search any university across the global catalog to generate a first-year checklist."
              )}
            </p>

            <form onSubmit={handleCreateWorkspace} className="mt-5 space-y-4">
              <CountryUniversityFilterBar
                countryCodes={selectedCountries}
                onCountryCodesChange={(codes) => setSelectedCountries(codes)}
                institutionIds={selectedInstId ? [selectedInstId] : []}
                onInstitutionIdsChange={(ids, items) => {
                  setSelectedInstId(ids[0] || "");
                  setSelectedInstItem(items[0] || null);
                  setFeedback((prev) => (prev?.kind === "error" ? null : prev));
                }}
                onSelectedUniversitiesChange={(items) => {
                  const hydrated = items[0] || null;
                  if (hydrated && hydrated.id === selectedInstId && selectedInstItem?.id !== hydrated.id) {
                    setSelectedInstItem(hydrated);
                  }
                }}
                multipleCountries={true}
                multipleUniversities={false}
                acceptsFirstYear={true}
                layout="stacked"
                onClearAll={() => {
                  setSelectedCountries([]);
                  setSelectedInstId("");
                  setSelectedInstItem(null);
                }}
              />

              <div>
                <label htmlFor="fy-intended-major" className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("app.intended_major", "Intended Major")}
                </label>
                <input
                  id="fy-intended-major"
                  type="text"
                  value={major}
                  onChange={(e) => setMajor(e.target.value)}
                  placeholder={t("prof.intended_major_placeholder", "e.g. Computer Science, Medicine, Law...")}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-800 focus:border-indigo-600 focus:outline-hidden"
                />
              </div>

              {feedback && feedback.kind === "error" && (
                <div
                  role="alert"
                  aria-live="assertive"
                  data-testid="first-year-workspace-error"
                  className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-950 space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-2">
                      <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
                      <p className="text-red-900 leading-relaxed">{feedback.message}</p>
                    </div>
                    <button
                      type="button"
                      aria-label={t("common.dismiss", "Dismiss")}
                      onClick={() => setFeedback(null)}
                      className="text-red-500 hover:text-red-800 shrink-0"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  {feedback.code === "profile_missing" && (
                    <Link
                      href="/profile"
                      className="inline-flex items-center gap-1.5 rounded-lg bg-red-700 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-red-800"
                    >
                      <UserCheck className="h-3.5 w-3.5" />
                      <span>{t("transfer.complete_profile_cta", "Complete Universal Student Profile")}</span>
                      <ArrowRight className="h-3 w-3" />
                    </Link>
                  )}
                  {feedback.code === "auth_required" && (
                    <Link
                      href="/login"
                      className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-zinc-800"
                    >
                      <LogIn className="h-3.5 w-3.5" />
                      <span>{t("auth.sign_in", "Sign In")}</span>
                    </Link>
                  )}
                </div>
              )}

              {feedback && feedback.kind === "success" && (
                <div
                  role="status"
                  aria-live="polite"
                  data-testid="first-year-workspace-success"
                  className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-950 flex items-center justify-between gap-2"
                >
                  <span className="inline-flex items-center gap-2 font-medium">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                    {feedback.message}
                  </span>
                  <button
                    type="button"
                    aria-label={t("common.dismiss", "Dismiss")}
                    onClick={() => setFeedback(null)}
                    className="text-emerald-600 hover:text-emerald-900 shrink-0"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}

              <button
                type="submit"
                data-testid="create-first-year-workspace-btn"
                aria-busy={submitting}
                disabled={submitting || !selectedInstId || conflictState.conflict}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>
                  {submitting
                    ? t("common.creating", "Creating...")
                    : t("fy.create_workspace_btn", "Create First-Year Workspace")}
                </span>
              </button>
            </form>
          </div>
        </div>

        {/* Right Column: Active First-Year Workspaces */}
        <div className="lg:col-span-2 space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-zinc-900">
              {t("fy.active_workspaces", "Active First-Year Workspaces")} ({applications.length})
            </h2>
            <span className="text-xs text-zinc-500">
              {loadingOs
                ? t("common.loading", "Refreshing...")
                : t("fy.linked_profile_note", "Linked from your First-Year Student Profile")}
            </span>
          </div>

          {applications.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center">
              <GraduationCap className="mx-auto h-8 w-8 text-zinc-400" />
              <p className="mt-2 text-sm font-semibold text-zinc-700">
                {t("app.empty_tracker_title", "No first-year workspaces created yet.")}
              </p>
              <p className="text-xs text-zinc-500">
                {t(
                  "app.empty_tracker_desc",
                  "Search and select an institution on the left to start your first application."
                )}
              </p>
            </div>
          ) : (
            applications.map((app) => (
              <div
                key={app.id}
                data-testid={`first-year-workspace-card-${app.id}`}
                className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs"
              >
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-zinc-100 pb-4 gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-indigo-50 border border-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-700 uppercase">
                        {t("common.first_year", "First-Year")}
                      </span>
                      <h3 className="text-base font-bold text-zinc-900">
                        {app.institution?.official_name || t("dash.institution_fallback", "University")}
                      </h3>
                    </div>
                    <p className="mt-1 text-xs text-zinc-500">
                      {t("dash.intended_major", "Major")}:{" "}
                      <span className="font-semibold text-zinc-700">
                        {app.intended_major || t("common.undeclared", "Undeclared")}
                      </span>{" "}
                      • {t("dash.target_term", "Term")}: {app.intended_term || "Fall 2027"}
                    </p>
                  </div>

                  <div className="flex items-center gap-3 flex-wrap">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-medium text-zinc-500">
                        {t("app.readiness_label", "Readiness")}:
                      </span>
                      <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-extrabold text-emerald-700 border border-emerald-200">
                        {app.readiness_pct}%
                      </span>
                    </div>
                    <Link
                      href={`/applications/${app.id}/builder`}
                      data-testid={`open-native-builder-${app.id}`}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-bold text-white shadow-2xs hover:bg-indigo-700"
                    >
                      <Send className="h-3 w-3" />
                      <span>{t("builder.open_btn", "Open Native Application Builder")}</span>
                    </Link>
                    <button
                      type="button"
                      onClick={async () => {
                        const updated = await refreshApplicationChecklist(app.id);
                        if (updated) {
                          setApplications((prev) => prev.map((a) => (a.id === app.id ? updated : a)));
                        }
                      }}
                      className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-700 hover:bg-zinc-50"
                    >
                      {t("app.sync_checklist", "Sync Checklist")}
                    </button>
                    <Link
                      href={`/universities/${app.institution_id}`}
                      className="text-[11px] font-semibold text-indigo-600 hover:underline"
                    >
                      {t("app.university_requirements", "University Requirements")} →
                    </Link>
                  </div>
                </div>

                <div className="mt-4">
                  <span className="text-xs font-bold uppercase tracking-wider text-zinc-400">
                    {t("dash.req_progress", "First-Year Admission Requirement Checklist")}
                  </span>
                  <div className="mt-3 space-y-2.5">
                    {app.requirements_status.map((req) => (
                      <div
                        key={req.id}
                        className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border border-zinc-100 bg-zinc-50/60 p-3 text-xs"
                      >
                        <div className="flex items-start gap-2.5">
                          <CheckCircle2
                            className={`h-4 w-4 mt-0.5 shrink-0 ${
                              req.status === "completed" ? "text-emerald-600" : "text-zinc-300"
                            }`}
                          />
                          <div>
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="font-semibold text-zinc-900">{req.title}</span>
                              <span className="rounded-full bg-zinc-200 px-1.5 py-0.2 text-[9px] font-medium text-zinc-700 uppercase">
                                {t(`req.imp.${req.importance}`, req.importance)}
                              </span>
                            </div>
                            {req.notes && <p className="text-[11px] text-zinc-500 mt-0.5">{req.notes}</p>}
                          </div>
                        </div>

                        <div className="flex items-center gap-2.5 shrink-0">
                          {req.source_url && (
                            <a
                              href={req.source_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-[10px] font-semibold text-indigo-600 hover:underline"
                            >
                              {t("app.source_label", "Source")} ↗
                            </a>
                          )}
                          <span className="font-medium capitalize text-zinc-600 text-[11px]">
                            {req.status.replace(/_/g, " ")}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="mt-5 flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-zinc-100">
                  <ApplicationDestinationAction
                    institutionId={app.institution_id}
                    pathway="first_year"
                    applicationId={app.id}
                    initialAction={app.destination_action}
                    size="sm"
                  />
                  <Link
                    href={`/applications?app_id=${app.id}`}
                    className="text-xs font-semibold text-indigo-600 hover:underline"
                  >
                    {t("dash.link_workspace", "Application Workspace")} →
                  </Link>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

export default function FirstYearPortalPage() {
  return (
    <PathwayRouteGuard requiredPathway="first_year">
      <Suspense
        fallback={
          <div className="mx-auto max-w-7xl px-4 py-12 text-sm text-zinc-500">
            Loading First-Year Student OS...
          </div>
        }
      >
        <FirstYearStudentOsContent />
      </Suspense>
    </PathwayRouteGuard>
  );
}
