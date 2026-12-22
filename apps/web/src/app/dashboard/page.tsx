"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRightLeft,
  Bookmark,
  Calendar,
  CheckCircle2,
  Clock,
  Compass,
  ExternalLink,
  FileCheck2,
  FileText,
  GraduationCap,
  PenLine,
  PlusCircle,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  countryCodeToFlag,
  createApplication,
  fetchProfile,
  fetchSavedInstitutions,
  fetchUnifiedDashboardSummary,
  removeSavedInstitution,
  SavedInstitutionItem,
  StudentProfile,
  UnifiedDashboardSummary,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export default function DashboardPage() {
  const router = useRouter();
  const { t, formatNumber, language } = useI18n();

  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [summary, setSummary] = useState<UnifiedDashboardSummary | null>(null);
  const [savedSchools, setSavedSchools] = useState<SavedInstitutionItem[]>([]);
  const [pathwayFilter, setPathwayFilter] = useState<"all" | "first_year" | "transfer" | "graduate">("all");
  const [loading, setLoading] = useState(true);
  const [launchingId, setLaunchingId] = useState<string | null>(null);

  const displayCountryName = useCallback(
    (code: string) => {
      try {
        return new Intl.DisplayNames([language.tag], { type: "region" }).of(code.toUpperCase()) || code;
      } catch {
        return code;
      }
    },
    [language.tag]
  );

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [profData, dashSummary, shortlist] = await Promise.all([
        fetchProfile(),
        fetchUnifiedDashboardSummary(),
        fetchSavedInstitutions(),
      ]);
      setProfile(profData);
      setSummary(dashSummary);
      setSavedSchools(shortlist);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const apps = summary?.applications || [];
  const filteredApps = apps.filter((app) => {
    if (pathwayFilter === "all") return true;
    return app.applicant_type === pathwayFilter;
  });

  const counters = summary?.counters || {
    total_selected: 0,
    saved_shortlist: savedSchools.length,
    in_progress: 0,
    awaiting_documents: 0,
    ready_for_submission: 0,
    upcoming_deadlines: 0,
    reported_submitted: 0,
    requiring_attention: 0,
  };

  const portalStatusLabel = (st: string) => {
    if (st === "verified") return t("portal.badge_verified_short", "Verified");
    if (st === "admissions_page_only") return t("portal.badge_admissions_short", "Official Admissions Page");
    if (st === "needs_verification") return t("ud.needs_verif_badge", "Needs Verification");
    return t("common.not_verified", "Not verified");
  };

  const degreeLabel = (deg: string) => {
    if (deg === "masters" || deg === "graduate") return t("fin.degree_masters", "Master's / Graduate");
    if (deg === "doctoral") return t("fin.degree_doctoral", "Doctoral");
    if (deg === "associate") return t("univ.deg_associate", "Associate");
    return t("univ.deg_bachelors_short", "Bachelor's");
  };

  const applicantTypeLabel = (pw: string, targetCountry: string) => {
    const isIntl = Boolean(profile?.country_code && profile.country_code.toUpperCase() !== targetCountry.toUpperCase());
    const base =
      pw === "transfer"
        ? t("common.transfer", "Transfer")
        : pw === "graduate"
          ? t("common.graduate", "Graduate")
          : t("common.first_year", "First-Year");
    return isIntl ? `${t("univ.intl_prefix", "International")} ${base}` : base;
  };

  const handleLaunchFromShortlist = async (item: SavedInstitutionItem) => {
    setLaunchingId(item.institution_id);
    try {
      const pw =
        profile?.applicant_type === "transfer"
          ? "transfer"
          : profile?.applicant_type === "graduate"
            ? "graduate"
            : "first_year";
      const created = await createApplication(
        item.institution_id,
        pw,
        profile?.intended_major || undefined,
        profile?.intended_enrollment_term || "Fall 2027"
      );
      router.push(`/applications?app_id=${created.id}`);
    } catch {
      router.push(`/applications?institution_id=${item.institution_id}`);
    } finally {
      setLaunchingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-zinc-200 pb-6">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-500 mb-1">
            <span>{t("nav.student_os", "Student OS")}</span>
            <span>•</span>
            <span className="text-indigo-600 font-bold">
              {t("dash.profile_pct_badge", "Universal Profile")}: {profile?.profile_completion_pct ?? 0}%
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900">
            {t("dash.title", "Unified Application Dashboard")}
          </h1>
          <p className="mt-1 text-sm text-zinc-600">
            {t(
              "dash.subtitle",
              "Manage all your international university applications, requirements, essays, deadlines, and official portals in one place."
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            href="/universities"
            className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
          >
            <Compass className="h-4 w-4 text-indigo-600" />
            <span>{t("univ.title", "Global University Directory")}</span>
          </Link>
          <Link
            href="/applications"
            className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-zinc-800"
          >
            <PlusCircle className="h-4 w-4" />
            <span>{t("dash.btn_new_app", "New Application")}</span>
          </Link>
          <Link
            href="/profile"
            className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-zinc-700 hover:bg-zinc-50"
          >
            <span>{t("nav.profile", "Universal Profile")}</span>
          </Link>
        </div>
      </div>

      {/* Section 7 Required 7 Summary Counters */}
      <section aria-label={t("dash.summary_aria", "Application Summary Metrics")}>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          {[
            {
              key: "total",
              label: t("dash.cnt_total_selected", "Universities Selected"),
              value: counters.total_selected,
              accent: "text-zinc-900",
              bg: "bg-white border-zinc-200",
            },
            {
              key: "in_progress",
              label: t("dash.cnt_in_progress", "In Progress"),
              value: counters.in_progress,
              accent: "text-indigo-700",
              bg: "bg-white border-zinc-200",
            },
            {
              key: "awaiting_docs",
              label: t("dash.cnt_awaiting_docs", "Awaiting Documents"),
              value: counters.awaiting_documents,
              accent: "text-sky-700",
              bg: "bg-white border-zinc-200",
            },
            {
              key: "ready",
              label: t("dash.cnt_ready", "Ready for Portal"),
              value: counters.ready_for_submission,
              accent: "text-emerald-700",
              bg: "bg-emerald-50/40 border-emerald-200",
            },
            {
              key: "deadlines",
              label: t("dash.cnt_upcoming_deadlines", "Upcoming Deadlines"),
              value: counters.upcoming_deadlines,
              accent: "text-amber-800",
              bg: "bg-white border-zinc-200",
            },
            {
              key: "submitted",
              label: t("dash.cnt_reported_submitted", "Reported Submitted"),
              value: counters.reported_submitted,
              accent: "text-violet-700",
              bg: "bg-white border-zinc-200",
            },
            {
              key: "attention",
              label: t("dash.cnt_attention", "Requiring Attention"),
              value: counters.requiring_attention,
              accent: counters.requiring_attention > 0 ? "text-rose-700" : "text-zinc-700",
              bg: counters.requiring_attention > 0 ? "bg-rose-50/50 border-rose-200" : "bg-white border-zinc-200",
            },
          ].map((stat) => (
            <div
              key={stat.key}
              data-testid={`dashboard-counter-${stat.key}`}
              className={`rounded-2xl border p-4 shadow-xs flex flex-col justify-between ${stat.bg}`}
            >
              <span className="text-[11px] font-bold uppercase tracking-wide text-zinc-500 leading-snug">
                {stat.label}
              </span>
              <span className={`mt-2 text-2xl font-extrabold ${stat.accent}`}>{formatNumber(stat.value)}</span>
            </div>
          ))}
        </div>
      </section>

      {/* Saved Shortlist Strip (Stage 3 → Stage 4 Bridge) */}
      {savedSchools.length > 0 && (
        <section className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-indigo-900">
              <Bookmark className="h-4 w-4 text-indigo-600" />
              {t("dash.saved_shortlist_heading", "Saved Universities Shortlist")} ({savedSchools.length})
            </div>
            <Link href="/universities" className="text-xs font-bold text-indigo-700 hover:underline">
              {t("dash.browse_more_univs", "Discover More Universities →")}
            </Link>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {savedSchools.map((s) => (
              <div
                key={s.id}
                className="rounded-xl border border-zinc-200 bg-white p-3.5 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <Link
                    href={`/universities/${s.institution_id}`}
                    className="text-xs font-bold text-zinc-900 hover:text-indigo-700 truncate block"
                  >
                    {countryCodeToFlag(s.country_code)} {s.official_name}
                  </Link>
                  <p className="text-[11px] text-zinc-500 truncate">
                    {[s.city, displayCountryName(s.country_code)].filter(Boolean).join(", ")}
                  </p>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <button
                    type="button"
                    disabled={launchingId === s.institution_id}
                    onClick={() => handleLaunchFromShortlist(s)}
                    className="rounded-lg bg-zinc-900 px-2.5 py-1.5 text-[11px] font-bold text-white hover:bg-zinc-800"
                  >
                    {launchingId === s.institution_id ? "..." : t("univ.add_to_apps", "+ Apply")}
                  </button>
                  <button
                    type="button"
                    aria-label={`Remove ${s.official_name}`}
                    onClick={async () => {
                      await removeSavedInstitution(s.institution_id);
                      setSavedSchools((prev) => prev.filter((item) => item.id !== s.id));
                    }}
                    className="rounded-lg border border-zinc-200 p-1.5 text-zinc-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Pathway Filter Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="inline-flex flex-wrap rounded-xl border border-zinc-200 bg-zinc-100 p-1 text-xs font-bold text-zinc-600">
          {(
            [
              { id: "all", label: `${t("dash.filter_all", "All Workspaces")} (${formatNumber(apps.length)})` },
              { id: "first_year", label: t("dash.filter_fy", "First-Year") },
              { id: "transfer", label: t("dash.filter_transfer", "Transfer") },
              { id: "graduate", label: t("common.graduate", "Graduate") },
            ] as const
          ).map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setPathwayFilter(tab.id)}
              className={`rounded-lg px-3.5 py-1.5 transition-all ${
                pathwayFilter === tab.id ? "bg-white text-zinc-900 shadow-xs" : "hover:text-zinc-900"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Link
            href="/applications?tab=deadlines"
            className="inline-flex items-center gap-1 font-bold text-zinc-700 hover:text-indigo-700"
          >
            <Calendar className="h-3.5 w-3.5 text-indigo-600" />
            {t("app.tab_deadlines", "Deadlines Calendar")}
          </Link>
          <span className="text-zinc-300">•</span>
          <Link
            href="/applications?tab=essays"
            className="inline-flex items-center gap-1 font-bold text-zinc-700 hover:text-indigo-700"
          >
            <PenLine className="h-3.5 w-3.5 text-indigo-600" />
            {t("app.tab_essays", "Essay Workspace")}
          </Link>
          <span className="text-zinc-300">•</span>
          <Link
            href="/documents"
            className="inline-flex items-center gap-1 font-bold text-zinc-700 hover:text-indigo-700"
          >
            <FileText className="h-3.5 w-3.5 text-emerald-600" />
            {t("doc.tab_checklist", "Document Checklist")}
          </Link>
        </div>
      </div>

      {/* University Application Cards */}
      <div className="space-y-4">
        {loading ? (
          <div className="rounded-2xl border border-zinc-200 bg-white p-12 text-center text-sm text-zinc-500">
            {t("dash.loading", "Loading your application workspaces...")}
          </div>
        ) : filteredApps.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-12 text-center">
            <GraduationCap className="mx-auto h-9 w-9 text-zinc-400" />
            <h3 className="mt-3 text-sm font-bold text-zinc-900">
              {t("dash.empty_title", "No university applications in this view yet")}
            </h3>
            <p className="mt-1 text-xs text-zinc-500 max-w-md mx-auto">
              {t(
                "dash.empty_desc",
                "Search 7,400+ global universities, add institutions to your application dashboard, reuse your universal profile, and launch official portals."
              )}
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-3">
              <Link
                href="/universities"
                className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white"
              >
                <Compass className="h-3.5 w-3.5" /> {t("univ.title", "Explore Global Universities")}
              </Link>
              <Link
                href="/applications"
                className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-4 py-2 text-xs font-bold text-zinc-800"
              >
                <PlusCircle className="h-3.5 w-3.5" /> {t("app.start_workspace", "Start Application Workspace")}
              </Link>
            </div>
          </div>
        ) : (
          filteredApps.map((app) => (
            <article
              key={app.application_id}
              data-testid={`dashboard-app-card-${app.application_id}`}
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-xs hover:border-zinc-300 transition-all space-y-4"
            >
              <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-lg" aria-hidden="true">
                      {countryCodeToFlag(app.country_code)}
                    </span>
                    <h2 className="text-lg font-extrabold text-zinc-900 uppercase tracking-tight">
                      {app.institution_name}
                    </h2>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                        app.portal_status === "verified"
                          ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                          : "bg-amber-50 text-amber-800 border-amber-200"
                      }`}
                    >
                      {app.portal_status === "verified" ? (
                        <ShieldCheck className="h-3 w-3" />
                      ) : (
                        <AlertTriangle className="h-3 w-3" />
                      )}
                      {t("dash.portal_label", "Portal")}: {portalStatusLabel(app.portal_status)}
                    </span>
                  </div>

                  {/* Structured Section 7 Metadata Grid */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-x-6 gap-y-1.5 text-xs text-zinc-600 pt-1">
                    <div>
                      <span className="text-zinc-400">{t("app.country_label", "Country")}:</span>{" "}
                      <strong className="text-zinc-800">{displayCountryName(app.country_code)}</strong>
                    </div>
                    <div>
                      <span className="text-zinc-400">{t("fin.degree_level", "Degree")}:</span>{" "}
                      <strong className="text-zinc-800">{degreeLabel(app.degree_level)}</strong>
                    </div>
                    <div>
                      <span className="text-zinc-400">{t("app.applicant_pathway", "Applicant type")}:</span>{" "}
                      <strong className="text-zinc-800">
                        {applicantTypeLabel(app.applicant_type, app.country_code)}
                      </strong>
                    </div>
                    <div>
                      <span className="text-zinc-400">{t("dash.deadline_field", "Application deadline")}:</span>{" "}
                      <strong className="text-zinc-800">
                        {app.deadline_verified && app.next_deadline_date
                          ? `${app.next_deadline_date}${
                              app.next_deadline_days !== null && app.next_deadline_days !== undefined
                                ? ` (${app.next_deadline_days}d)`
                                : ""
                            }`
                          : t("common.not_verified", "Not verified")}
                      </strong>
                    </div>
                    <div>
                      <span className="text-zinc-400">{t("dash.requirements_field", "Requirements")}:</span>{" "}
                      <strong className="text-zinc-800">
                        {app.requirements_completed}/{app.requirements_total}{" "}
                        {t("app.req_completed", "completed").toLowerCase()}
                      </strong>
                    </div>
                    <div>
                      <span className="text-zinc-400">{t("dash.readiness", "Application readiness")}:</span>{" "}
                      <strong className="text-indigo-700">{app.readiness_pct}%</strong>
                    </div>
                    <div>
                      <span className="text-zinc-400">{t("dash.status_label", "Status")}:</span>{" "}
                      <strong className="text-zinc-900">{t(`app.status.${app.status}`, app.status)}</strong>
                    </div>
                    <div>
                      <span className="text-zinc-400">{t("dash.intended_major", "Program")}:</span>{" "}
                      <strong className="text-zinc-800">
                        {app.intended_major || t("common.undeclared", "Undeclared")}
                      </strong>
                    </div>
                  </div>
                </div>

                {/* Readiness Progress Pill */}
                <div className="w-full lg:w-52 bg-zinc-50 border border-zinc-200/80 rounded-xl p-3 shrink-0">
                  <div className="flex items-center justify-between text-xs font-bold text-zinc-800 mb-1.5">
                    <span>{t("app.readiness_label", "Readiness")}</span>
                    <span>{app.readiness_pct}%</span>
                  </div>
                  <div className="w-full bg-zinc-200 h-2 rounded-full overflow-hidden">
                    <div
                      className="bg-indigo-600 h-2 rounded-full transition-all"
                      style={{ width: `${app.readiness_pct}%` }}
                    />
                  </div>
                  {app.missing_documents_count > 0 && (
                    <p className="mt-1.5 text-[11px] text-amber-800 font-medium flex items-center gap-1">
                      <Clock className="h-3 w-3 shrink-0" />
                      {app.missing_documents_count} {t("dash.docs_pending", "document items pending")}
                    </p>
                  )}
                </div>
              </div>

              {/* Section 7 Direct Navigation Actions (All 7 Required Destinations) */}
              <div className="pt-3 border-t border-zinc-100 flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Link
                    href={`/applications?tab=tracker&app_id=${app.application_id}`}
                    className="inline-flex items-center gap-1 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {t("dash.link_workspace", "Application Workspace")}
                  </Link>
                  <Link
                    href={`/universities/${app.institution_id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
                  >
                    {t("dash.link_univ_profile", "University Profile")}
                  </Link>
                  <Link
                    href={`/applications?tab=review&app_id=${app.application_id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
                  >
                    <FileCheck2 className="h-3.5 w-3.5 text-indigo-600" />
                    {t("dash.link_checklist", "Requirements Checklist")}
                  </Link>
                  <Link
                    href={`/applications?tab=essays&app_id=${app.application_id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
                  >
                    <PenLine className="h-3.5 w-3.5 text-violet-600" />
                    {t("dash.link_essays", "Essays")}
                  </Link>
                  <Link
                    href="/documents"
                    className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
                  >
                    <FileText className="h-3.5 w-3.5 text-emerald-600" />
                    {t("dash.link_documents", "Documents")}
                  </Link>
                  <Link
                    href={`/applications?tab=deadlines&app_id=${app.application_id}`}
                    className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
                  >
                    <Calendar className="h-3.5 w-3.5 text-amber-600" />
                    {t("dash.link_deadlines", "Deadlines")}
                  </Link>
                </div>

                {app.portal_status === "verified" && app.portal_url ? (
                  <Link
                    href={`/applications?tab=tracker&app_id=${app.application_id}`}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-700"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    {t("portal.open_btn", "Open Official Application Portal")}
                  </Link>
                ) : (
                  <Link
                    href={`/universities/${app.institution_id}`}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-bold text-amber-900 hover:bg-amber-100"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    {t("portal.visit_admissions", "Official Admissions Website")}
                  </Link>
                )}
              </div>
            </article>
          ))
        )}
      </div>
    </div>
  );
}
