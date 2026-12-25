"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  ArrowRightLeft,
  CheckCircle2,
  Building2,
  Plus,
  BookOpen,
  Send,
  Sparkles,
} from "lucide-react";
import {
  fetchApplications,
  createApplication,
  refreshApplicationChecklist,
  searchInstitutions,
  ApplicationWorkspace,
  Institution,
  InstitutionAutocompleteItem,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";
import { TransferCreditIntelligencePanel } from "@/components/transfer/TransferCreditIntelligencePanel";
import { CountryUniversityFilterBar } from "@/components/universities/CountryUniversityFilterBar";
import {
  detectCountryUniversityConflict,
  normalizeCountryTokenClient,
  serializeFilterQueryParams,
  splitCsvUnique,
} from "@/lib/filter-state";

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
  const hasUrlFilter = initialCountries.length > 0 || initialInstIds.length > 0;

  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
  const [selectedCountries, setSelectedCountries] = useState<string[]>(initialCountries);
  const [selectedInstId, setSelectedInstId] = useState<string>(initialInstIds[0] || "");
  const [selectedInstItem, setSelectedInstItem] = useState<InstitutionAutocompleteItem | null>(null);
  const [selectedInstSummary, setSelectedInstSummary] = useState<Institution[]>([]);
  const [major, setMajor] = useState("Computer Science");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    async function loadData() {
      try {
        const [appList, ucbSearch] = await Promise.all([
          fetchApplications("transfer"),
          hasUrlFilter
            ? Promise.resolve(null)
            : searchInstitutions({
                q: "University of California, Berkeley",
                accepts_transfer: true,
                page_size: 1,
              }),
        ]);
        setApplications(appList);
        if (!hasUrlFilter && ucbSearch && ucbSearch.items[0]) {
          const ucb = ucbSearch.items[0];
          setSelectedInstId(ucb.id);
          setSelectedInstSummary([ucb]);
        }
      } catch (err) {
        console.error("Error loading transfer data:", err);
      }
    }
    loadData();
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
    if (!selectedInstId || conflictState.conflict) return;
    setSubmitting(true);
    try {
      const newApp = await createApplication(selectedInstId, "transfer", major);
      setApplications((prev) => [newApp, ...prev.filter((a) => a.id !== newApp.id)]);
    } catch (err) {
      console.error("Failed to create workspace:", err);
    } finally {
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

            <form onSubmit={handleCreateWorkspace} className="mt-5 space-y-4">
              <CountryUniversityFilterBar
                countryCodes={selectedCountries}
                onCountryCodesChange={(codes) => setSelectedCountries(codes)}
                institutionIds={selectedInstId ? [selectedInstId] : []}
                onInstitutionIdsChange={(ids, items) => {
                  const nextId = ids[0] || "";
                  const item = items[0] || null;
                  setSelectedInstId(nextId);
                  setSelectedInstItem(item);
                  if (item) {
                    setSelectedInstSummary([
                      {
                        id: item.id,
                        official_name: item.official_name,
                        country_code: item.country_code,
                        state_province: item.state_province || undefined,
                        city: item.city || undefined,
                        institution_type: item.institution_type,
                      },
                    ]);
                  } else if (!nextId) {
                    setSelectedInstSummary([]);
                  }
                }}
                multipleCountries={true}
                multipleUniversities={false}
                acceptsTransfer={true}
                layout="stacked"
                onClearAll={() => {
                  setSelectedCountries([]);
                  setSelectedInstId("");
                  setSelectedInstItem(null);
                  setSelectedInstSummary([]);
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
                  placeholder={t("prof.intended_major_placeholder", "e.g. Computer Science")}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-800 focus:border-sky-600 focus:outline-hidden"
                />
              </div>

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
                disabled={submitting || !selectedInstId || conflictState.conflict}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-zinc-900 py-2.5 text-xs font-semibold text-white shadow-xs hover:bg-zinc-800 disabled:opacity-50 transition-colors"
              >
                {submitting ? t("common.creating", "Creating...") : t("transfer.create_btn", "Create Transfer Workspace")}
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
