"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  ArrowRightLeft,
  Bookmark,
  BookOpen,
  Building2,
  Calendar,
  CheckCircle2,
  Compass,
  FileCheck2,
  Layers,
  Loader2,
  LogIn,
  Plus,
  Save,
  Send,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import {
  ApplicationCreationError,
  ApplicationCreationErrorCode,
  ApplicationWorkspace,
  countryCodeToFlag,
  createApplication,
  fetchApplications,
  fetchInstitutionDetail,
  fetchTransferDashboard,
  fetchTransferProfile,
  Institution,
  InstitutionAutocompleteItem,
  InstitutionV3,
  isValidInstitutionUuid,
  refreshApplicationChecklist,
  searchInstitutions,
  TransferDashboardSummary,
  TransferProfileRecord,
  updateTransferProfile,
} from "@/lib/api-client";
import { auth } from "@/lib/auth";
import { ApplicationDestinationAction } from "@/components/applications/ApplicationDestinationAction";
import { PathwayRouteGuard } from "@/components/auth/PathwayRouteGuard";
import { TRANSFER_OS_TOOLS } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";
import { TransferCreditIntelligencePanel } from "@/components/transfer/TransferCreditIntelligencePanel";
import { CountryUniversityFilterBar } from "@/components/universities/CountryUniversityFilterBar";
import {
  detectCountryUniversityConflict,
  normalizeCountryTokenClient,
  serializeFilterQueryParams,
  splitCsvUnique,
} from "@/lib/filter-state";

interface WorkspaceCreationFeedback {
  kind: "success" | "error";
  code?: ApplicationCreationErrorCode;
  title: string;
  message: string;
}

function toAutocompleteItem(inst: InstitutionV3): InstitutionAutocompleteItem {
  return {
    id: inst.id,
    official_name: inst.official_name,
    local_name: (inst as unknown as { local_name?: string | null }).local_name || null,
    abbreviation: inst.abbreviation || null,
    campus_name: inst.campus_name || null,
    country_code: inst.country_code,
    country_name: null,
    state_province: inst.state_province || null,
    city: inst.city || null,
    institution_type: inst.institution_type,
    control_type: inst.control_type || null,
    accepts_first_year: inst.accepts_first_year,
    accepts_transfer: inst.accepts_transfer,
    accepts_international: inst.accepts_international,
    is_verified: inst.is_verified,
    catalog_status: inst.is_verified ? "verified_catalog" : "needs_verification",
    has_portal_or_admissions_url: Boolean(inst.admissions_website || inst.official_website),
  };
}

function toSummaryInstitution(
  inst: Pick<
    InstitutionAutocompleteItem,
    | "id"
    | "official_name"
    | "abbreviation"
    | "country_code"
    | "state_province"
    | "city"
    | "institution_type"
    | "accepts_transfer"
    | "accepts_first_year"
  >
): Institution {
  return {
    id: inst.id,
    official_name: inst.official_name,
    abbreviation: inst.abbreviation || undefined,
    country_code: inst.country_code,
    state_province: inst.state_province || undefined,
    city: inst.city || undefined,
    institution_type: inst.institution_type,
    accepts_transfer: inst.accepts_transfer,
    accepts_first_year: inst.accepts_first_year,
  };
}

function TransferStudentOsContent() {
  const { t } = useI18n();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const initialCountries = Array.from(
    new Set(
      splitCsvUnique(searchParams.get("country_codes") || searchParams.get("country"))
        .map((c) => normalizeCountryTokenClient(c))
        .filter(Boolean)
    )
  );
  const initialInstIds = splitCsvUnique(
    searchParams.get("institution_ids") || searchParams.get("institution_id")
  );
  const rawInitialId = initialInstIds[0] || "";
  const hasUrlFilter = initialCountries.length > 0 || initialInstIds.length > 0;

  const [dashboard, setDashboard] = useState<TransferDashboardSummary | null>(null);
  const [trProfile, setTrProfile] = useState<TransferProfileRecord | null>(null);
  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);

  // College & Transfer Academic Profile editor state
  const [showTransferEditor, setShowTransferEditor] = useState(false);
  const [currentCollege, setCurrentCollege] = useState("");
  const [collegeCountry, setCollegeCountry] = useState("US");
  const [collegeType, setCollegeType] = useState("community_college");
  const [currentlyEnrolled, setCurrentlyEnrolled] = useState(true);
  const [previousColleges, setPreviousColleges] = useState("");
  const [currentMajor, setCurrentMajor] = useState("");
  const [intendedTransferMajor, setIntendedTransferMajor] = useState("Computer Science");
  const [collegeGpa, setCollegeGpa] = useState("");
  const [collegeGpaScale, setCollegeGpaScale] = useState("4.0");
  const [earnedCredits, setEarnedCredits] = useState("30");
  const [creditSystem, setCreditSystem] = useState("US Semester Credits");
  const [transferTerm, setTransferTerm] = useState("Fall 2027");
  const [academicStanding, setAcademicStanding] = useState("good_standing");
  const [transcriptsReady, setTranscriptsReady] = useState(false);
  const [syllabiAvailable, setSyllabiAvailable] = useState(false);
  const [savingTrProfile, setSavingTrProfile] = useState(false);
  const [trSaveMessage, setTrSaveMessage] = useState<string | null>(null);

  // Target workspace selector state
  const [selectedCountries, setSelectedCountries] = useState<string[]>(initialCountries);
  const [selectedInstId, setSelectedInstId] = useState<string>(
    isValidInstitutionUuid(rawInitialId) ? rawInitialId : ""
  );
  const [selectedInstItem, setSelectedInstItem] = useState<InstitutionAutocompleteItem | null>(null);
  const [selectedInstSummary, setSelectedInstSummary] = useState<Institution[]>([]);
  const [major, setMajor] = useState("Computer Science");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<WorkspaceCreationFeedback | null>(() =>
    rawInitialId && !isValidInstitutionUuid(rawInitialId)
      ? {
          kind: "error",
          code: "invalid_institution",
          title: t("transfer.err_invalid_inst_title", "Invalid Target University"),
          message: t(
            "transfer.err_invalid_inst_msg",
            "The institution identifier in the URL is invalid. Please select a transfer-accepting university from the catalog."
          ),
        }
      : null
  );
  const inFlightRef = useRef(false);

  const hydrateTransferForm = useCallback((rec: TransferProfileRecord | null) => {
    if (!rec) return;
    setTrProfile(rec);
    setCurrentCollege(rec.current_institution_name || "");
    setCollegeCountry(rec.current_institution_country || "US");
    setIntendedTransferMajor(rec.intended_transfer_major || "Computer Science");
    if (rec.intended_transfer_major) setMajor(rec.intended_transfer_major);
    setCollegeGpa(
      rec.cumulative_college_gpa !== null && rec.cumulative_college_gpa !== undefined
        ? String(rec.cumulative_college_gpa)
        : ""
    );
    setCollegeGpaScale(
      rec.gpa_scale !== null && rec.gpa_scale !== undefined
        ? String(rec.gpa_scale)
        : "4.0"
    );
    setEarnedCredits(
      rec.earned_credits !== null && rec.earned_credits !== undefined
        ? String(rec.earned_credits)
        : "0"
    );
    setCreditSystem(rec.credit_system || "semester_hours");
    setAcademicStanding(rec.academic_standing || "good_standing");
    setTranscriptsReady(rec.transcript_status === "official_ready" || rec.transcript_status === "unofficial_ready");
    setSyllabiAvailable(rec.syllabus_status === "ready" || rec.syllabus_status === "partial");
    if (Array.isArray(rec.previous_institutions) && rec.previous_institutions.length > 0) {
      setPreviousColleges(
        rec.previous_institutions
          .map((p) => String(p.name || ""))
          .filter(Boolean)
          .join(", ")
      );
    }
  }, []);

  const applyConsistentSelection = useCallback((item: InstitutionAutocompleteItem | null) => {
    if (!item) {
      setSelectedInstId("");
      setSelectedInstItem(null);
      setSelectedInstSummary([]);
      return;
    }
    setSelectedInstId(item.id);
    setSelectedInstItem(item);
    setSelectedInstSummary([toSummaryInstitution(item)]);
  }, []);

  useEffect(() => {
    let active = true;
    async function loadData() {
      const [dashRes, profRes, appResult, defaultInstResult] = await Promise.allSettled([
        fetchTransferDashboard(),
        fetchTransferProfile(),
        fetchApplications("transfer"),
        hasUrlFilter
          ? isValidInstitutionUuid(rawInitialId)
            ? fetchInstitutionDetail(rawInitialId)
            : Promise.resolve(null)
          : searchInstitutions({
              q: "University of California, Berkeley",
              accepts_transfer: true,
              page_size: 1,
            }),
      ]);

      if (!active) return;

      if (dashRes.status === "fulfilled") setDashboard(dashRes.value);
      if (profRes.status === "fulfilled") hydrateTransferForm(profRes.value);
      if (appResult.status === "fulfilled") setApplications(appResult.value);

      if (defaultInstResult.status === "fulfilled" && defaultInstResult.value) {
        if ("items" in defaultInstResult.value) {
          const ucb = defaultInstResult.value.items[0];
          if (ucb) applyConsistentSelection(toAutocompleteItem(ucb));
        } else {
          applyConsistentSelection(toAutocompleteItem(defaultInstResult.value));
        }
      } else if (
        hasUrlFilter &&
        isValidInstitutionUuid(rawInitialId) &&
        defaultInstResult.status === "rejected"
      ) {
        setSelectedInstId("");
        setFeedback({
          kind: "error",
          code: "invalid_institution",
          title: t("transfer.err_invalid_inst_title", "Target University Not Found"),
          message: t(
            "transfer.err_not_found_msg",
            "The requested university could not be found in the published catalog. Please select another transfer destination."
          ),
        });
      }
    }
    loadData();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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

  const handleSaveTransferSubprofile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingTrProfile(true);
    setTrSaveMessage(null);
    try {
      const parsedGpa = collegeGpa.trim() ? parseFloat(collegeGpa.replace(",", ".")) : null;
      const parsedScale = collegeGpaScale.trim() ? parseFloat(collegeGpaScale) : 4.0;
      const parsedCredits = earnedCredits.trim() ? parseFloat(earnedCredits.replace(",", ".")) : 0;
      const prevList = previousColleges
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((name) => ({ name }));
      const updated = await updateTransferProfile({
        current_institution_name: currentCollege.trim() || null,
        current_institution_country: collegeCountry.trim().toUpperCase() || null,
        previous_institutions: prevList,
        intended_transfer_major: intendedTransferMajor.trim() || null,
        cumulative_college_gpa: parsedGpa !== null && Number.isFinite(parsedGpa) ? parsedGpa : null,
        gpa_scale: Number.isFinite(parsedScale) ? parsedScale : 4.0,
        earned_credits: Number.isFinite(parsedCredits) ? parsedCredits : 0,
        credit_system: creditSystem,
        academic_standing: academicStanding,
        transcript_status: transcriptsReady ? "official_ready" : "pending",
        syllabus_status: syllabiAvailable ? "ready" : "not_started",
      });
      hydrateTransferForm(updated);
      const refreshedDash = await fetchTransferDashboard();
      if (refreshedDash) setDashboard(refreshedDash);
      setTrSaveMessage(t("transfer.profile_saved", "Transfer college & credit profile saved."));
      setShowTransferEditor(false);
    } catch (err) {
      setTrSaveMessage(
        err instanceof Error ? err.message : t("prof.save_error", "Could not save profile.")
      );
    } finally {
      setSavingTrProfile(false);
    }
  };

  const handleCreateWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (inFlightRef.current || submitting || conflictState.conflict) return;

    if (!selectedInstId || !isValidInstitutionUuid(selectedInstId)) {
      setFeedback({
        kind: "error",
        code: "invalid_institution",
        title: t("transfer.err_invalid_inst_title", "Select a Valid University"),
        message: t(
          "transfer.err_select_inst_msg",
          "Please search and select a valid transfer-accepting university before creating a workspace."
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
        title: t("transfer.err_auth_title", "Student Sign-In Required"),
        message: t(
          "transfer.err_auth_msg",
          "Please sign in to your UniGlobe student account so your transfer checklist and credit evaluation are saved to your profile."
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
        "transfer",
        major.trim() || undefined,
        transferTerm || undefined
      );
      setApplications((prev) => [newApp, ...prev.filter((a) => a.id !== newApp.id)]);
      const uniName =
        newApp.institution?.official_name ||
        selectedInstItem?.official_name ||
        t("dash.institution_fallback", "Target Institution");
      setFeedback({
        kind: "success",
        title: t("transfer.success_title", "Transfer Workspace Ready"),
        message: t(
          "transfer.success_msg",
          "Transfer application workspace active for {name}. Review your transfer checklist on the right."
        ).replace("{name}", uniName),
      });
      const refreshedDash = await fetchTransferDashboard().catch(() => null);
      if (refreshedDash) setDashboard(refreshedDash);
    } catch (err) {
      if (err instanceof ApplicationCreationError) {
        const titles: Record<ApplicationCreationErrorCode, string> = {
          auth_required: t("transfer.err_auth_title", "Student Sign-In Required"),
          profile_missing: t("transfer.err_profile_title", "Complete Your Universal Student Profile First"),
          invalid_institution: t("transfer.err_invalid_inst_title", "Invalid Target University"),
          pathway_not_accepted: t("transfer.err_pathway_title", "Transfer Pathway Unavailable"),
          server_error: t("transfer.err_server_title", "Could Not Create Transfer Workspace"),
        };
        setFeedback({
          kind: "error",
          code: err.code,
          title: titles[err.code],
          message: err.message,
        });
      } else {
        setFeedback({
          kind: "error",
          code: "server_error",
          title: t("transfer.err_server_title", "Could Not Create Transfer Workspace"),
          message: t(
            "transfer.err_server_fallback",
            "An unexpected error occurred while creating your transfer workspace. Please try again."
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
      {/* Transfer Student OS Welcome Header */}
      <div className="rounded-3xl border border-sky-200 bg-gradient-to-r from-sky-50 via-white to-cyan-50/70 p-6 sm:p-8 shadow-2xs">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-sky-100 px-3 py-1 text-xs font-bold text-sky-900 mb-3">
              <ArrowRightLeft className="h-4 w-4" />
              <span>{t("transfer.os_badge", "Transfer Student OS • Credit Mobility & Articulation")}</span>
            </div>
            <h1
              data-testid="transfer-dashboard-heading"
              className="text-2xl sm:text-3xl font-extrabold text-zinc-950 tracking-tight"
            >
              {t("transfer.welcome_heading", "Welcome, {name}").replace(
                "{name}",
                dashboard?.student_name || t("landing.transfer_title", "Transfer Student")
              )}
            </h1>
            <p className="mt-2 text-sm text-zinc-600 max-w-2xl">
              {t(
                "transfer.subtitle",
                "Manage your college enrollment history, earned university credits, course syllabi, 3-tier transfer equivalency evaluations, major prerequisites, and official transfer portals from one dedicated OS."
              )}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/onboarding/transfer"
              data-testid="transfer-guided-onboarding-link"
              className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-sky-700"
            >
              <Sparkles className="h-4 w-4" />
              <span>{t("onb.tr_wizard_btn", "Transfer Profile Wizard")}</span>
            </Link>
            <button
              type="button"
              data-testid="toggle-transfer-profile-editor-btn"
              onClick={() => setShowTransferEditor((prev) => !prev)}
              className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-zinc-800"
            >
              <Layers className="h-4 w-4 text-sky-300" />
              <span>{t("transfer.edit_college_btn", "College Credits & Standing")}</span>
            </button>
            <Link
              href="/universities?pathway=transfer"
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              <Compass className="h-4 w-4 text-sky-600" />
              <span>{t("tr.tool_discovery", "Transfer University Discovery")}</span>
            </Link>
            <Link
              href="/documents"
              data-testid="tr-document-vault-link"
              className="inline-flex items-center gap-2 rounded-xl border border-sky-200 bg-white px-4 py-2.5 text-xs font-bold text-sky-900 hover:bg-sky-50"
            >
              <BookOpen className="h-4 w-4 text-sky-600" />
              <span>{t("vault.nav_short", "Document Vault")}</span>
            </Link>
            <Link
              href="/recommendations"
              data-testid="tr-recommendations-link"
              className="inline-flex items-center gap-2 rounded-xl border border-sky-200 bg-white px-4 py-2.5 text-xs font-bold text-sky-900 hover:bg-sky-50"
            >
              <Compass className="h-4 w-4 text-sky-600" />
              <span>{t("rec.nav_title", "Recommendations")}</span>
            </Link>
            <Link
              href="/profile"
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              <BookOpen className="h-4 w-4 text-sky-600" />
              <span>{t("nav.profile", "Student Profile")}</span>
            </Link>
          </div>
        </div>

        {/* Dedicated 16-Tool Transfer Student OS Navigation Strip (Zero First-Year Tools) */}
        <nav
          aria-label={t("transfer.tools_nav_aria", "Transfer Student OS Tools")}
          data-testid="transfer-os-tools-nav"
          className="mt-6 pt-5 border-t border-sky-100 flex flex-wrap gap-1.5"
        >
          {TRANSFER_OS_TOOLS.map((tool) => (
            <Link
              key={tool.id}
              href={tool.href}
              data-testid={`transfer-os-tool-${tool.number}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-sky-200/80 bg-white/90 px-3 py-1 text-[11px] font-semibold text-zinc-800 hover:border-sky-600 hover:text-sky-900 transition-colors"
            >
              <span className="text-[10px] font-extrabold text-sky-700">{tool.number}.</span>
              <span>{t(tool.labelKey, tool.fallbackLabel)}</span>
            </Link>
          ))}
        </nav>
      </div>

      {trSaveMessage && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-900 flex items-center justify-between"
        >
          <span>{trSaveMessage}</span>
          <button type="button" onClick={() => setTrSaveMessage(null)}>
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Collapsible College History, Credits & Transcript Readiness Editor */}
      {showTransferEditor && (
        <form
          onSubmit={handleSaveTransferSubprofile}
          data-testid="transfer-subprofile-card"
          className="rounded-2xl border border-sky-200 bg-white p-6 shadow-xs space-y-4"
        >
          <div className="flex items-center justify-between border-b border-zinc-100 pb-3">
            <div>
              <h2 className="text-base font-bold text-zinc-900">
                {t("transfer.subprofile_title", "Transfer College Enrollment, Earned Credits & Transcript Profile")}
              </h2>
              <p className="text-xs text-zinc-500">
                {t(
                  "transfer.subprofile_desc",
                  "Stored in your dedicated TransferProfile for credit articulation, major prerequisite audits, and transfer GPA eligibility."
                )}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowTransferEditor(false)}
              className="text-xs font-semibold text-zinc-500 hover:text-zinc-800"
            >
              {t("common.cancel", "Cancel")}
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("transfer.current_college", "Current or Most Recent College / University")}
              </label>
              <input
                type="text"
                value={currentCollege}
                onChange={(e) => setCurrentCollege(e.target.value)}
                placeholder="e.g. Miami Dade College, Université d'État d'Haïti, Santa Monica College..."
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("transfer.college_country", "Institution Country Code")}
              </label>
              <input
                type="text"
                maxLength={2}
                value={collegeCountry}
                onChange={(e) => setCollegeCountry(e.target.value.toUpperCase())}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs uppercase"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("transfer.college_type", "Institution Type")}
              </label>
              <select
                value={collegeType}
                onChange={(e) => setCollegeType(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              >
                <option value="community_college">Community / Junior College (2-Year)</option>
                <option value="four_year_university">4-Year University / College</option>
                <option value="international_university">International University</option>
                <option value="technical_institute">Technical / Polytechnic Institute</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("transfer.current_major", "Current College Major")}
              </label>
              <input
                type="text"
                value={currentMajor}
                onChange={(e) => setCurrentMajor(e.target.value)}
                placeholder="e.g. Mathematics / General Studies"
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("transfer.intended_major", "Intended Transfer Major")}
              </label>
              <input
                type="text"
                value={intendedTransferMajor}
                onChange={(e) => setIntendedTransferMajor(e.target.value)}
                placeholder="e.g. Computer Science"
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("transfer.cum_gpa", "College GPA")}
                </label>
                <input
                  type="text"
                  value={collegeGpa}
                  onChange={(e) => setCollegeGpa(e.target.value)}
                  placeholder="3.65"
                  className="w-full rounded-xl border border-zinc-300 bg-white px-2.5 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("fy.sec_scale", "Scale")}
                </label>
                <select
                  value={collegeGpaScale}
                  onChange={(e) => setCollegeGpaScale(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white px-2 py-2 text-xs"
                >
                  <option value="4.0">/ 4.0</option>
                  <option value="20">/ 20</option>
                  <option value="100">/ 100</option>
                  <option value="4.3">/ 4.3</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("transfer.earned_credits", "Earned Credits")}
                </label>
                <input
                  type="text"
                  value={earnedCredits}
                  onChange={(e) => setEarnedCredits(e.target.value)}
                  placeholder="45"
                  className="w-full rounded-xl border border-zinc-300 bg-white px-2.5 py-2 text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("transfer.credit_system", "Credit System")}
                </label>
                <select
                  value={creditSystem}
                  onChange={(e) => setCreditSystem(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white px-2 py-2 text-xs"
                >
                  <option value="US Semester Credits">US Semester</option>
                  <option value="ECTS">ECTS (Europe)</option>
                  <option value="US Quarter Units">US Quarter</option>
                  <option value="UK Credits">UK Credits</option>
                </select>
              </div>
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("transfer.prev_colleges", "Previous Colleges / Universities Attended (if multiple)")}
              </label>
              <input
                type="text"
                value={previousColleges}
                onChange={(e) => setPreviousColleges(e.target.value)}
                placeholder="List any prior postsecondary institutions for official transcript tracking..."
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("transfer.standing", "Academic Standing")}
              </label>
              <select
                value={academicStanding}
                onChange={(e) => setAcademicStanding(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              >
                <option value="good_standing">Good Academic Standing</option>
                <option value="deans_list">Dean&apos;s List / Honors</option>
                <option value="probation_resolved">Prior Probation Resolved</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("app.intended_term", "Target Transfer Term")}
              </label>
              <select
                value={transferTerm}
                onChange={(e) => setTransferTerm(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              >
                <option value="Fall 2027">{t("term.fall_2027", "Fall 2027")}</option>
                <option value="Spring 2028">{t("term.spring_2028", "Spring 2028")}</option>
                <option value="Fall 2028">{t("term.fall_2028", "Fall 2028")}</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-5 pt-2 text-xs text-zinc-700">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={currentlyEnrolled}
                onChange={(e) => setCurrentlyEnrolled(e.target.checked)}
              />
              <span>{t("transfer.currently_enrolled", "Currently enrolled in college")}</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={transcriptsReady}
                onChange={(e) => setTranscriptsReady(e.target.checked)}
              />
              <span>{t("transfer.transcripts_ready", "Official college transcripts ready")}</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={syllabiAvailable}
                onChange={(e) => setSyllabiAvailable(e.target.checked)}
              />
              <span>{t("transfer.syllabi_ready", "Course syllabi available for credit evaluation")}</span>
            </label>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={savingTrProfile}
              className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              <span>
                {savingTrProfile
                  ? t("common.saving", "Saving...")
                  : t("transfer.save_subprofile_btn", "Save Transfer Academic Profile")}
              </span>
            </button>
          </div>
        </form>
      )}

      {/* Section 4B — Dedicated Transfer Dashboard Intelligence Cards */}
      <section
        aria-label={t("transfer.dashboard_section_aria", "Transfer Dashboard Metrics")}
        data-testid="transfer-dashboard-grid"
        className="space-y-4"
      >
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("transfer.card_profile_pct", "Transfer Profile Completion")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-sky-700">
                {dashboard?.profile_completion_pct ?? 0}%
              </span>
              <span className="text-[11px] text-zinc-500 truncate max-w-[120px]">
                {trProfile?.current_institution_name ||
                  dashboard?.institutions_attended?.[0]?.name ||
                  t("transfer.add_college_hint", "Add current college")}
              </span>
            </div>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("transfer.card_institutions", "Colleges Attended")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-zinc-900">
                {Math.max(
                  dashboard?.institutions_attended?.length ?? 0,
                  trProfile?.current_institution_name ? 1 : 0
                )}
              </span>
              <Link href="/profile?tab=academic" className="text-[11px] font-bold text-sky-700 hover:underline">
                {t("transfer.manage_courses", "Courses & GPA")}
              </Link>
            </div>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("transfer.card_saved_apps", "Active Transfer Applications")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-zinc-900">
                {applications.length || dashboard?.active_applications_count || 0}
              </span>
              <span className="text-[11px] text-zinc-500">
                <Bookmark className="inline h-3 w-3 mr-0.5 text-sky-600" />
                {dashboard?.saved_universities_count ?? 0} {t("transfer.saved_short", "saved")}
              </span>
            </div>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs">
            <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500">
              {t("transfer.card_credits", "Earned Credits Logged")}
            </span>
            <div className="mt-2 flex items-baseline justify-between">
              <span className="text-2xl font-extrabold text-emerald-700">
                {dashboard?.credit_evaluation_progress.earned_credits ?? 0}
              </span>
              <span className="text-[11px] text-zinc-500">
                {dashboard?.credit_evaluation_progress.completed_courses_count ?? 0}{" "}
                {t("transfer.courses_short", "courses")}
              </span>
            </div>
          </div>
        </div>

        {/* Second Row: Transcripts, Articulation Tiers, Major Prerequisites, Deadlines & Missing Docs */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3.5">
          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <FileCheck2 className="h-3.5 w-3.5 text-sky-600" />
                  {t("transfer.card_transcripts", "College Transcripts & Syllabi")}
                </span>
                <span className="text-sky-700">
                  {dashboard?.transcript_progress.completed_records ?? 0}{" "}
                  {t("transfer.ready_short", "ready")}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500">
                {dashboard?.transcript_progress.pending_records ?? 0}{" "}
                {t("transfer.pending_transcripts", "pending transcripts")} •{" "}
                {dashboard?.credit_evaluation_progress.courses_with_syllabi ?? 0}{" "}
                {t("transfer.syllabi_attached", "syllabi attached")}
              </p>
            </div>
            <Link
              href="/documents"
              className="mt-3 text-[11px] font-bold text-sky-700 hover:underline inline-flex items-center gap-1"
            >
              {t("transfer.open_transcript_vault", "Manage Transcripts & Syllabi")}{" "}
              <ArrowRight className="h-3 w-3" />
            </Link>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <ArrowRightLeft className="h-3.5 w-3.5 text-sky-600" />
                  {t("transfer.card_articulation", "Course Articulation Status")}
                </span>
                <span className="text-sky-700">
                  {(dashboard?.articulation_status.tier1_officially_verified ?? 0) +
                    (dashboard?.articulation_status.tier2_historically_observed ?? 0) +
                    (dashboard?.articulation_status.tier3_ai_predicted ?? 0)}{" "}
                  {t("transfer.evaluated_short", "evaluated")}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500">
                Tier 1: {dashboard?.articulation_status.tier1_officially_verified ?? 0} • Tier 2:{" "}
                {dashboard?.articulation_status.tier2_historically_observed ?? 0} • Tier 3:{" "}
                {dashboard?.articulation_status.tier3_ai_predicted ?? 0}
              </p>
            </div>
            <a
              href="#credit-intelligence"
              className="mt-3 text-[11px] font-bold text-sky-700 hover:underline inline-flex items-center gap-1"
            >
              {t("transfer.open_equivalency_engine", "Run Course Equivalency Engine")}{" "}
              <ArrowRight className="h-3 w-3" />
            </a>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <Layers className="h-3.5 w-3.5 text-emerald-600" />
                  {t("transfer.card_prereqs", "Major Prerequisite Progress")}
                </span>
                <span className="text-emerald-700">
                  {trProfile?.cumulative_college_gpa
                    ? `${trProfile.cumulative_college_gpa}/${trProfile.gpa_scale || 4.0}`
                    : "GPA —"}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500 truncate">
                {t("transfer.target_major_label", "Target Major")}:{" "}
                <strong>
                  {trProfile?.intended_transfer_major || major || "Undeclared"}
                </strong>
              </p>
            </div>
            <a
              href="#credit-intelligence"
              className="mt-3 text-[11px] font-bold text-emerald-700 hover:underline inline-flex items-center gap-1"
            >
              {t("transfer.audit_degree_applicability", "Audit Prerequisites & Credits")}{" "}
              <ArrowRight className="h-3 w-3" />
            </a>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between text-xs font-bold text-zinc-800">
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="h-3.5 w-3.5 text-amber-600" />
                  {t("transfer.card_deadlines_docs", "Transfer Deadlines & Missing Docs")}
                </span>
                <span className="text-amber-700">
                  {dashboard?.missing_documents?.length ?? 0}{" "}
                  {t("transfer.missing_short", "missing")}
                </span>
              </div>
              <p className="mt-1.5 text-[11px] text-zinc-500 truncate">
                {dashboard?.upcoming_deadlines?.[0]
                  ? `${dashboard.upcoming_deadlines[0].institution_name} (${dashboard.upcoming_deadlines[0].deadline_date || "TBD"})`
                  : `${dashboard?.upcoming_deadlines?.length ?? 0} ${t("fy.deadlines_short", "upcoming deadlines")}`}
              </p>
            </div>
            <Link
              href="/applications?tab=deadlines"
              className="mt-3 text-[11px] font-bold text-amber-700 hover:underline inline-flex items-center gap-1"
            >
              {t("transfer.view_transfer_deadlines", "Transfer Deadlines Calendar")}{" "}
              <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>

        {/* Personalized Transfer University Recommendations */}
        {dashboard?.personalized_recommendations &&
          dashboard.personalized_recommendations.length > 0 && (
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-2xs">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-sky-600" />
                  <h2 className="text-sm font-bold text-zinc-900">
                    {t(
                      "transfer.personalized_recs_title",
                      "Personalized Transfer-Friendly University Recommendations"
                    )}
                  </h2>
                </div>
                <Link href="/matching" className="text-xs font-bold text-sky-700 hover:underline">
                  {t("transfer.open_full_matching", "Open Transfer Match Engine →")}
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
                        setSelectedCountries([]);
                        setSelectedInstId(rec.institution_id);
                      }}
                      className="text-left text-[11px] font-bold text-sky-700 hover:underline"
                    >
                      + {t("transfer.select_for_workspace", "Select for Transfer Workspace")}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
      </section>

      {/* Transfer Application Workspaces Section */}
      <div id="workspaces" className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Create New Transfer Workspace */}
        <div className="lg:col-span-1">
          <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs sticky top-24">
            <h2 className="text-base font-bold text-zinc-900 flex items-center gap-2">
              <Plus className="h-4 w-4 text-sky-600" />
              {t("transfer.add_target_heading", "Add Transfer Target Destination")}
            </h2>
            <p className="mt-1 text-xs text-zinc-500">
              {t(
                "transfer.add_target_desc",
                "Filter by Country and search any transfer-accepting institution worldwide to evaluate articulation and requirements."
              )}
            </p>

            <form onSubmit={handleCreateWorkspace} className="mt-5 space-y-4" noValidate>
              <CountryUniversityFilterBar
                countryCodes={selectedCountries}
                onCountryCodesChange={(codes) => {
                  setSelectedCountries(codes);
                  setFeedback((prev) => (prev?.kind === "error" ? null : prev));
                }}
                institutionIds={selectedInstId ? [selectedInstId] : []}
                onInstitutionIdsChange={(ids, items) => {
                  const nextId = ids[0] || "";
                  const item = items[0] || null;
                  setFeedback((prev) => (prev?.kind === "error" ? null : prev));
                  if (item) {
                    applyConsistentSelection(item);
                  } else if (!nextId) {
                    applyConsistentSelection(null);
                  } else {
                    setSelectedInstId(nextId);
                  }
                }}
                onSelectedUniversitiesChange={(items) => {
                  const hydrated = items[0] || null;
                  if (
                    hydrated &&
                    hydrated.id === selectedInstId &&
                    selectedInstItem?.id !== hydrated.id
                  ) {
                    setSelectedInstItem(hydrated);
                    setSelectedInstSummary([toSummaryInstitution(hydrated)]);
                  }
                }}
                multipleCountries={true}
                multipleUniversities={false}
                acceptsTransfer={true}
                layout="stacked"
                onClearAll={() => {
                  setSelectedCountries([]);
                  applyConsistentSelection(null);
                  setFeedback(null);
                }}
              />

              <div>
                <label
                  htmlFor="transfer-intended-major"
                  className="block text-xs font-semibold text-zinc-700 mb-1"
                >
                  {t("app.intended_major", "Intended Major")}
                </label>
                <input
                  id="transfer-intended-major"
                  type="text"
                  value={major}
                  onChange={(e) => setMajor(e.target.value)}
                  placeholder={t("prof.intended_major_placeholder", "e.g. Computer Science")}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-800 focus:border-sky-600 focus:outline-hidden"
                />
              </div>

              {feedback && feedback.kind === "error" && (
                <div
                  role="alert"
                  aria-live="assertive"
                  data-testid="transfer-workspace-error"
                  className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-950 space-y-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-2">
                      <AlertCircle className="h-4 w-4 text-red-600 shrink-0 mt-0.5" />
                      <div className="space-y-1">
                        <p className="font-bold text-red-950">{feedback.title}</p>
                        <p className="text-red-900 leading-relaxed">{feedback.message}</p>
                      </div>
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
                    <div className="pl-6 space-y-2">
                      <ul className="list-disc pl-4 text-[11px] text-red-900 space-y-0.5">
                        <li>
                          {t(
                            "transfer.profile_req_identity",
                            "Legal first & last name, citizenship, and country of residence"
                          )}
                        </li>
                        <li>
                          {t(
                            "transfer.profile_req_academic",
                            "Applicant pathway (Transfer) and prior college/university enrollment record"
                          )}
                        </li>
                      </ul>
                      <Link
                        href="/profile"
                        data-testid="transfer-complete-profile-link"
                        className="inline-flex items-center gap-1.5 rounded-lg bg-red-700 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-red-800"
                      >
                        <UserCheck className="h-3.5 w-3.5" />
                        <span>
                          {t("transfer.complete_profile_cta", "Complete Universal Student Profile")}
                        </span>
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    </div>
                  )}

                  {feedback.code === "auth_required" && (
                    <div className="pl-6 flex flex-wrap items-center gap-2">
                      <Link
                        href="/login"
                        data-testid="transfer-sign-in-link"
                        className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-zinc-800"
                      >
                        <LogIn className="h-3.5 w-3.5" />
                        <span>{t("auth.sign_in", "Sign In")}</span>
                      </Link>
                    </div>
                  )}
                </div>
              )}

              {feedback && feedback.kind === "success" && (
                <div
                  role="status"
                  aria-live="polite"
                  data-testid="transfer-workspace-success"
                  className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-950 flex items-start justify-between gap-2"
                >
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                    <div className="space-y-0.5">
                      <p className="font-bold text-emerald-950">{feedback.title}</p>
                      <p className="text-emerald-900 leading-relaxed">{feedback.message}</p>
                    </div>
                  </div>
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

              <div className="rounded-lg bg-sky-50/60 p-3 text-[11px] text-sky-800 border border-sky-100 flex items-start gap-2">
                <Sparkles className="h-4 w-4 shrink-0 text-sky-600 mt-0.5" />
                <span>
                  {t(
                    "transfer.engine_hint",
                    "The Transfer Intelligence Engine compares your completed university courses against the receiving institution's degree requirements."
                  )}
                </span>
              </div>

              <button
                type="submit"
                data-testid="create-transfer-workspace-btn"
                aria-busy={submitting}
                disabled={submitting || !selectedInstId || conflictState.conflict}
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-900 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-zinc-800 disabled:opacity-50 transition-colors"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>
                  {submitting
                    ? t("common.creating", "Creating...")
                    : t("transfer.create_btn", "Create Transfer Workspace")}
                </span>
              </button>
            </form>
          </div>
        </div>

        {/* Right Column: Active Transfer Workspaces */}
        <div className="lg:col-span-2 space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-zinc-900">
              {t("transfer.active_workspaces", "Active Transfer Workspaces")} ({applications.length})
            </h2>
            <span className="text-xs text-zinc-500">
              {t("transfer.mobility_note", "Auto-evaluates credit mobility")}
            </span>
          </div>

          {applications.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center">
              <ArrowRightLeft className="mx-auto h-8 w-8 text-zinc-400" />
              <p className="mt-2 text-sm font-semibold text-zinc-700">
                {t("transfer.empty_title", "No transfer workspaces active.")}
              </p>
              <p className="text-xs text-zinc-500">
                {t(
                  "transfer.empty_desc",
                  "Search and add a destination university on the left to start evaluating your transfer credits."
                )}
              </p>
            </div>
          ) : (
            applications.map((app) => (
              <div
                key={app.id}
                data-testid={`transfer-workspace-card-${app.id}`}
                className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs"
              >
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-zinc-100 pb-4 gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-sky-50 border border-sky-100 px-2 py-0.5 text-[10px] font-bold text-sky-700 uppercase">
                        {t("common.transfer", "Transfer")}
                      </span>
                      <h3 className="text-base font-bold text-zinc-900">
                        {app.institution?.official_name ||
                          t("dash.institution_fallback", "Target Institution")}
                      </h3>
                    </div>
                    <p className="mt-1 text-xs text-zinc-500">
                      {t("dash.intended_major", "Major")}:{" "}
                      <span className="font-semibold text-zinc-700">
                        {app.intended_major || t("common.undeclared", "Undeclared")}
                      </span>{" "}
                      • {t("dash.target_term", "Target")}: {app.intended_term || "Fall 2027"}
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
                      className="inline-flex items-center gap-1.5 rounded-lg bg-sky-700 px-3 py-1.5 text-[11px] font-bold text-white shadow-2xs hover:bg-sky-800"
                    >
                      <Send className="h-3 w-3" />
                      <span>{t("builder.open_btn", "Open Native Application Builder")}</span>
                    </Link>
                    <button
                      type="button"
                      onClick={async () => {
                        const updated = await refreshApplicationChecklist(app.id);
                        if (updated) {
                          setApplications((prev) =>
                            prev.map((a) => (a.id === app.id ? updated : a))
                          );
                        }
                      }}
                      className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-700 hover:bg-zinc-50"
                    >
                      {t("app.sync_checklist", "Sync Checklist")}
                    </button>
                    <Link
                      href={`/universities/${app.institution_id}`}
                      className="text-[11px] font-semibold text-sky-700 hover:underline"
                    >
                      {t("app.university_requirements", "University Requirements")} →
                    </Link>
                  </div>
                </div>

                <div className="mt-4">
                  <span className="text-xs font-bold uppercase tracking-wider text-zinc-400">
                    {t("adm.tab_tr", "Transfer Admission Requirements")}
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
                            {req.notes && (
                              <p className="text-[11px] text-zinc-500 mt-0.5">{req.notes}</p>
                            )}
                          </div>
                        </div>

                        <div className="flex items-center gap-2.5 shrink-0">
                          {req.source_url && (
                            <a
                              href={req.source_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-[10px] font-semibold text-sky-700 hover:underline"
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
                    pathway="transfer"
                    applicationId={app.id}
                    initialAction={app.destination_action}
                    size="sm"
                  />
                  <Link
                    href={`/applications?app_id=${app.id}`}
                    className="text-xs font-semibold text-sky-700 hover:underline"
                  >
                    {t("dash.link_workspace", "Application Workspace")} →
                  </Link>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* 3-Tier Transfer Credit & Course Articulation Intelligence Panel */}
      <div id="credit-intelligence">
        <TransferCreditIntelligencePanel
          selectedTargetId={selectedInstId}
          intendedMajor={major}
          targetOptions={selectedInstSummary}
        />
      </div>
    </div>
  );
}

export default function TransferPortalPage() {
  return (
    <PathwayRouteGuard requiredPathway="transfer">
      <Suspense
        fallback={
          <div className="mx-auto max-w-7xl px-4 py-12 text-sm text-zinc-500">
            Loading Transfer Student OS...
          </div>
        }
      >
        <TransferStudentOsContent />
      </Suspense>
    </PathwayRouteGuard>
  );
}
