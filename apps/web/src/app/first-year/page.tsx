"use client";

import React, { Suspense, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  GraduationCap,
  CheckCircle2,
  FileText,
  Building2,
  Loader2,
  LogIn,
  Send,
  Plus,
  UserCheck,
  X,
} from "lucide-react";
import {
  ApplicationCreationError,
  ApplicationCreationErrorCode,
  fetchApplications,
  createApplication,
  isValidInstitutionUuid,
  refreshApplicationChecklist,
  ApplicationWorkspace,
  InstitutionAutocompleteItem,
} from "@/lib/api-client";
import { auth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";
import { CountryUniversityFilterBar } from "@/components/universities/CountryUniversityFilterBar";
import {
  detectCountryUniversityConflict,
  normalizeCountryTokenClient,
  serializeFilterQueryParams,
  splitCsvUnique,
} from "@/lib/filter-state";

function FirstYearPortalContent() {
  const { t } = useI18n();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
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

  useEffect(() => {
    fetchApplications("first_year")
      .then(setApplications)
      .catch((err) => console.error("Error loading first-year data:", err));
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
      const newApp = await createApplication(selectedInstId, "first_year", major.trim() || undefined);
      setApplications((prev) => [newApp, ...prev.filter((a) => a.id !== newApp.id)]);
      setFeedback({
        kind: "success",
        message: t(
          "fy.success_msg",
          "First-year application workspace ready for {name}."
        ).replace(
          "{name}",
          newApp.institution?.official_name || selectedInstItem?.official_name || "Institution"
        ),
      });
    } catch (err) {
      if (err instanceof ApplicationCreationError) {
        setFeedback({ kind: "error", code: err.code, message: err.message });
      } else {
        setFeedback({
          kind: "error",
          code: "server_error",
          message: t(
            "transfer.err_server_fallback",
            "An unexpected error occurred while creating your workspace. Please try again."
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
      {/* Header Banner */}
      <div className="rounded-2xl border border-indigo-100 bg-gradient-to-r from-indigo-50 via-white to-sky-50 p-6 sm:p-8">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-md bg-indigo-100/80 px-2.5 py-1 text-xs font-semibold text-indigo-800 mb-3">
              <GraduationCap className="h-4 w-4" /> {t("fy.badge", "Dedicated First-Year Admissions Suite")}
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-zinc-900 tracking-tight">
              {t("fy.title", "First-Year Application Portal")}
            </h1>
            <p className="mt-2 text-sm text-zinc-600 max-w-2xl">
              {t(
                "fy.subtitle",
                "Applying directly from high school or secondary education? One central workspace to manage your secondary transcripts, standardized tests (SAT, ACT, International Baccalaureate), essays, and counselor recommendations."
              )}
            </p>
          </div>

          <div className="flex flex-col sm:flex-row gap-3">
            <Link
              href="/profile"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-white border border-zinc-200 px-4 py-2.5 text-xs font-semibold text-zinc-800 shadow-xs hover:bg-zinc-50"
            >
              <FileText className="h-4 w-4 text-zinc-500" />
              {t("nav.profile", "Universal Profile")}
            </Link>
          </div>
        </div>
      </div>

      <div className="mt-10 grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Create New Application Workspace with Distinct Country & University Filters */}
        <div className="lg:col-span-1">
          <div className="rounded-xl border border-zinc-200 bg-white p-6 shadow-xs sticky top-24">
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
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("app.intended_major", "Intended Major")}
                </label>
                <input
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
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-zinc-900 py-2.5 text-xs font-semibold text-white shadow-xs hover:bg-zinc-800 disabled:opacity-50 transition-colors"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                <span>
                  {submitting ? t("common.creating", "Creating...") : t("app.start_workspace", "Create Application Workspace")}
                </span>
              </button>
            </form>
          </div>
        </div>

        {/* Right Column: First-Year Workspaces & Checklists */}
        <div className="lg:col-span-2 space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-zinc-900">
              {t("fy.active_workspaces", "Active First-Year Workspaces")} ({applications.length})
            </h2>
            <span className="text-xs text-zinc-500">
              {t("fy.linked_profile_note", "Linked from your Universal Student Profile")}
            </span>
          </div>

          {applications.length === 0 ? (
            <div className="rounded-xl border border-dashed border-zinc-300 bg-white p-10 text-center">
              <GraduationCap className="mx-auto h-8 w-8 text-zinc-400" />
              <p className="mt-2 text-sm font-semibold text-zinc-700">
                {t("app.empty_tracker_title", "No first-year workspaces created yet.")}
              </p>
              <p className="text-xs text-zinc-500">
                {t("app.empty_tracker_desc", "Search and select an institution on the left to start your first application.")}
              </p>
            </div>
          ) : (
            applications.map((app) => (
              <div
                key={app.id}
                className="rounded-xl border border-zinc-200 bg-white p-6 shadow-xs"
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
                      className="text-[11px] font-semibold text-indigo-600 hover:underline"
                    >
                      {t("app.university_requirements", "University Requirements")} →
                    </Link>
                  </div>
                </div>

                {/* Requirement Checklist */}
                <div className="mt-4">
                  <span className="text-xs font-bold uppercase tracking-wider text-zinc-400">
                    {t("dash.req_progress", "Application Requirement Checklist")}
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
                    href={`/applications?pathway=first_year&institution_id=${app.institution_id}`}
                    className="inline-flex items-center gap-1 font-semibold text-indigo-600 hover:text-indigo-700 shrink-0"
                  >
                    {t("portal.open_btn", "Open Official Application Portal")} <Send className="h-3 w-3" />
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
    <Suspense fallback={<div className="mx-auto max-w-7xl px-4 py-12 text-sm text-zinc-500">Loading First-Year Application Portal...</div>}>
      <FirstYearPortalContent />
    </Suspense>
  );
}
