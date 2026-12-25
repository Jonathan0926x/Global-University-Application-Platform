"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  ArrowRightLeft,
  BookOpen,
  Building2,
  CheckCircle2,
  Loader2,
  LogIn,
  Plus,
  Send,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import {
  ApplicationCreationError,
  ApplicationCreationErrorCode,
  ApplicationWorkspace,
  createApplication,
  fetchApplications,
  fetchInstitutionDetail,
  Institution,
  InstitutionAutocompleteItem,
  InstitutionV3,
  isValidInstitutionUuid,
  refreshApplicationChecklist,
  searchInstitutions,
} from "@/lib/api-client";
import { auth, AuthSession } from "@/lib/auth";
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
    "id" | "official_name" | "abbreviation" | "country_code" | "state_province" | "city" | "institution_type" | "accepts_transfer" | "accepts_first_year"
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

function TransferPortalContent() {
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

  const [session, setSession] = useState<AuthSession>(() => auth.getSession());
  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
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

  useEffect(() => {
    setSession(auth.getSession());
    return auth.onAuthChange(() => setSession(auth.getSession()));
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
      const [appResult, defaultInstResult] = await Promise.allSettled([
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

      if (appResult.status === "fulfilled") {
        setApplications(appResult.value);
      }

      if (defaultInstResult.status === "fulfilled" && defaultInstResult.value) {
        if ("items" in defaultInstResult.value) {
          const ucb = defaultInstResult.value.items[0];
          if (ucb) {
            applyConsistentSelection(toAutocompleteItem(ucb));
          }
        } else {
          applyConsistentSelection(toAutocompleteItem(defaultInstResult.value));
        }
      } else if (hasUrlFilter && isValidInstitutionUuid(rawInitialId) && defaultInstResult.status === "rejected") {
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

  // Synchronize Country & University filters to shareable URL parameters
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
    setSession(currentSession);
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
        major.trim() || undefined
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
    } catch (err) {
      if (err instanceof ApplicationCreationError) {
        if (err.code === "auth_required") {
          setSession(auth.getSession());
        }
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
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      {/* Transfer Header Banner */}
      <div className="rounded-2xl border border-sky-100 bg-gradient-to-r from-sky-50 via-white to-indigo-50 p-6 sm:p-8">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-md bg-sky-100/80 px-2.5 py-1 text-xs font-semibold text-sky-800 mb-3">
              <ArrowRightLeft className="h-4 w-4" /> {t("transfer.badge", "Dedicated Transfer Admissions Intelligence")}
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-zinc-900 tracking-tight">
              {t("transfer.title", "Transfer Application Portal")}
            </h1>
            <p className="mt-2 text-sm text-zinc-600 max-w-2xl">
              {t(
                "transfer.subtitle",
                "Transferring from a community college, a 4-year university, or an international institution? Built with a specialized architecture for college transcript evaluation, course articulation, and 60-unit prerequisite milestones."
              )}
            </p>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            {!session.isAuthenticated && (
              <Link
                href="/login"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-semibold text-white shadow-xs hover:bg-zinc-800"
              >
                <LogIn className="h-4 w-4" />
                {t("auth.sign_in", "Sign In")}
              </Link>
            )}
            <Link
              href="/profile"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-white border border-zinc-200 px-4 py-2.5 text-xs font-semibold text-zinc-800 shadow-xs hover:bg-zinc-50"
            >
              <BookOpen className="h-4 w-4 text-sky-600" />
              {t("nav.profile", "Universal Profile")}
            </Link>
          </div>
        </div>
      </div>

      <div className="mt-10 grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Create New Transfer Workspace with Distinct Country & University Filters */}
        <div className="lg:col-span-1">
          <div className="rounded-xl border border-zinc-200 bg-white p-6 shadow-xs sticky top-24">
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
                  if (hydrated && hydrated.id === selectedInstId && selectedInstItem?.id !== hydrated.id) {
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
                <label htmlFor="transfer-intended-major" className="block text-xs font-semibold text-zinc-700 mb-1">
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

              {/* Accessible Error / Missing-Profile / Sign-In / Success Feedback */}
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
                        <span>{t("transfer.complete_profile_cta", "Complete Universal Student Profile")}</span>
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
                      <Link
                        href="/register"
                        data-testid="transfer-register-link"
                        className="inline-flex items-center gap-1 rounded-lg border border-red-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-zinc-900 hover:bg-zinc-50"
                      >
                        <span>{t("auth.create_account", "Create Account")}</span>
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
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-zinc-900 py-2.5 text-xs font-semibold text-white shadow-xs hover:bg-zinc-800 disabled:opacity-50 transition-colors"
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

        {/* Right Column: Transfer Workspaces & Checklists */}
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
            <div className="rounded-xl border border-dashed border-zinc-300 bg-white p-10 text-center">
              <ArrowRightLeft className="mx-auto h-8 w-8 text-zinc-400" />
              <p className="mt-2 text-sm font-semibold text-zinc-700">
                {t("transfer.empty_title", "No transfer workspaces active.")}
              </p>
              <p className="text-xs text-zinc-500">
                {t("transfer.empty_desc", "Search and add a destination university on the left to start evaluating your transfer credits.")}
              </p>
            </div>
          ) : (
            applications.map((app) => (
              <div
                key={app.id}
                data-testid={`transfer-workspace-card-${app.id}`}
                className="rounded-xl border border-zinc-200 bg-white p-6 shadow-xs"
              >
                <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-zinc-100 pb-4 gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-sky-50 border border-sky-100 px-2 py-0.5 text-[10px] font-bold text-sky-700 uppercase">
                        {t("common.transfer", "Transfer")}
                      </span>
                      <h3 className="text-base font-bold text-zinc-900">
                        {app.institution?.official_name || t("dash.institution_fallback", "Target Institution")}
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
                      <span className="text-xs font-medium text-zinc-500">{t("app.readiness_label", "Readiness")}:</span>
                      <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-extrabold text-emerald-700 border border-emerald-200">
                        {app.readiness_pct}%
                      </span>
                    </div>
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
                      className="text-[11px] font-semibold text-sky-700 hover:underline"
                    >
                      {t("app.university_requirements", "University Requirements")} →
                    </Link>
                  </div>
                </div>

                {/* Transfer Requirement Checklist */}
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
                              {req.verification_status === "verified" && (
                                <span className="rounded-full bg-emerald-50 border border-emerald-200 px-1.5 py-0.2 text-[9px] font-semibold text-emerald-700 uppercase">
                                  {t("univ.badge_verified", "VERIFIED")}
                                </span>
                              )}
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

                {/* Official Routing Notice */}
                <div className="mt-5 rounded-lg bg-zinc-50 border border-zinc-200/80 p-3 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-zinc-600">
                    <Building2 className="h-4 w-4 text-zinc-400 shrink-0" />
                    {app.verified_routes && app.verified_routes.length > 0 ? (
                      <span>
                        {t("app.verified_portal_available", "Verified Official Destination:")}{" "}
                        <strong className="text-zinc-900">{app.verified_routes[0].platform_name}</strong>
                      </span>
                    ) : (
                      <span>
                        {app.routing_notice ||
                          t(
                            "portal.fallback_exact",
                            "We have not yet verified this university's application portal. Visit the official admissions website to locate its application instructions."
                          )}
                      </span>
                    )}
                  </div>
                  <Link
                    href={`/applications?pathway=transfer&institution_id=${app.institution_id}`}
                    className="inline-flex items-center gap-1 font-semibold text-sky-700 hover:text-sky-800 shrink-0"
                  >
                    {t("portal.open_btn", "Open Official Application Portal")} <Send className="h-3 w-3" />
                  </Link>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* 3-Tier Transfer Credit & Course Articulation Intelligence Panel */}
      <TransferCreditIntelligencePanel
        selectedTargetId={selectedInstId}
        intendedMajor={major}
        targetOptions={selectedInstSummary}
      />
    </div>
  );
}

export default function TransferPortalPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-7xl px-4 py-12 text-sm text-zinc-500">Loading Transfer Application Portal...</div>}>
      <TransferPortalContent />
    </Suspense>
  );
}
