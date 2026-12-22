"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Building2,
  ExternalLink,
  ShieldCheck,
  DollarSign,
  Users,
  GraduationCap,
  BookOpen,
  Award,
  Database,
  Clock,
  MapPin,
  Calculator,
  AlertTriangle,
} from "lucide-react";
import {
  fetchInstitutionDetail,
  fetchInstitutionProvenance,
  createApplication,
  InstitutionDetail,
  DataProvenanceItem,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";
import { AdmissionsIntelligenceSection } from "@/components/universities/AdmissionsIntelligenceSection";
import { OfficialPortalCard } from "@/components/universities/OfficialPortalCard";

export default function InstitutionDetailPage() {
  const params = useParams();
  const router = useRouter();
  const { formatNumber, t } = useI18n();
  const institutionId = params?.id as string;

  const [inst, setInst] = useState<InstitutionDetail | null>(null);
  const [provenanceHistory, setProvenanceHistory] = useState<DataProvenanceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [creatingApp, setCreatingApp] = useState(false);

  useEffect(() => {
    if (!institutionId) return;
    async function load() {
      try {
        const [detail, prov] = await Promise.all([
          fetchInstitutionDetail(institutionId),
          fetchInstitutionProvenance(institutionId),
        ]);
        setInst(detail);
        setProvenanceHistory(prov);
      } catch (err) {
        console.error(err);
        setError("load_error");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [institutionId]);

  const handleStartApp = async (pathway: "first_year" | "transfer") => {
    if (!inst) return;
    setCreatingApp(true);
    try {
      await createApplication(inst.id, pathway);
      router.push("/applications");
    } catch (err) {
      console.error(err);
      setCreatingApp(false);
    }
  };

  const renderMoney = (val?: number | null, currency: string = "USD") => {
    if (val === null || val === undefined) {
      return <span className="text-slate-500 italic font-normal">{t("common.not_reported", "Not Reported")}</span>;
    }
    return `${currency === "USD" ? "$" : `${currency} `}${formatNumber(Math.round(val))}`;
  };

  const renderPct = (val?: number | null) => {
    if (val === null || val === undefined) {
      return <span className="text-slate-500 italic font-normal">{t("common.not_reported", "Not Reported")}</span>;
    }
    return `${val}%`;
  };

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto px-4 py-12">
        <div className="h-48 rounded-2xl bg-slate-100 animate-pulse" />
      </div>
    );
  }

  if (error || !inst) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-12 text-center space-y-4">
        <Building2 className="w-12 h-12 text-slate-400 mx-auto" />
        <h1 className="text-xl font-bold text-slate-900">
          {error ? t("ud.load_error", "Unable to load institution details.") : t("ud.not_found", "Institution not found")}
        </h1>
        <Link href="/universities" className="inline-flex items-center gap-2 text-sm text-brand-600 hover:underline">
          <ArrowLeft className="w-4 h-4" /> {t("ud.back_catalog", "Back to Global University Catalog")}
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      <div>
        <Link
          href="/universities"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900 mb-4"
        >
          <ArrowLeft className="w-4 h-4" /> {t("ud.back_catalog", "Back to Global University Catalog")}
        </Link>

        {/* Top Institution Intelligence Banner */}
        <div className="bg-white border border-slate-200 rounded-2xl p-6 sm:p-8 shadow-sm">
          <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6">
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
                  {t(`univ.type_${inst.institution_type}`, inst.institution_type.replace(/_/g, " "))}
                </span>
                {inst.control_type && (
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700">
                    {t(`univ.control_${inst.control_type}`, inst.control_type.replace(/_/g, " "))}
                  </span>
                )}
                {!inst.is_main_campus && (
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-700 border border-amber-200">
                    {t("ud.branch_campus", "Branch Campus")}
                  </span>
                )}
                {inst.is_verified ? (
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5" />
                    {t("univ.badge_verified", "VERIFIED")}
                    {inst.data_reporting_year ? ` (${inst.data_reporting_year})` : ""}
                  </span>
                ) : (
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 flex items-center gap-1">
                    <AlertTriangle className="w-3.5 h-3.5" />
                    {t("ud.needs_verif_badge", "NEEDS VERIFICATION")}
                  </span>
                )}
              </div>

              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                {inst.official_name}
              </h1>

              <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
                <span className="flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5 text-slate-400" />
                  {[inst.city, inst.state_province, inst.postal_code, inst.country_code].filter(Boolean).join(", ")}
                </span>
                {inst.carnegie_classification && <span>&bull; {inst.carnegie_classification}</span>}
                {inst.accrediting_body && (
                  <span className="flex items-center gap-1">
                    &bull; <Award className="w-3.5 h-3.5 text-emerald-600" /> {t("ud.accredited_by", "Accredited by")}{" "}
                    {inst.accrediting_body}
                  </span>
                )}
              </div>

              {/* Official External Identifiers */}
              <div className="flex flex-wrap gap-2 pt-1 text-[11px] font-mono text-slate-600">
                {inst.ipeds_unit_id && (
                  <span className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200/60">
                    IPEDS: {inst.ipeds_unit_id}
                  </span>
                )}
                {inst.ope_id && (
                  <span className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200/60">
                    OPEID: {inst.ope_id}
                  </span>
                )}
                {inst.ror_id && (
                  <span className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200/60">
                    ROR: {inst.ror_id}
                  </span>
                )}
                {inst.openalex_id && (
                  <span className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200/60">
                    OpenAlex: {inst.openalex_id}
                  </span>
                )}
              </div>

              {inst.parent_institution_id && (
                <div className="text-xs text-brand-600">
                  <Link href={`/universities/${inst.parent_institution_id}`} className="hover:underline">
                    &rarr; {t("ud.parent_campus", "View Parent Main Campus Profile")}
                  </Link>
                </div>
              )}
            </div>

            {/* Action Buttons */}
            <div className="flex flex-col gap-2.5 min-w-[220px]">
              {inst.accepts_transfer && (
                <button
                  onClick={() => handleStartApp("transfer")}
                  disabled={creatingApp}
                  className="px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold transition-colors disabled:opacity-50"
                >
                  {t("ud.start_transfer_app", "Start Transfer Application")}
                </button>
              )}
              {inst.accepts_first_year && (
                <button
                  onClick={() => handleStartApp("first_year")}
                  disabled={creatingApp}
                  className="px-4 py-2.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-800 text-xs font-semibold transition-colors flex items-center justify-center gap-1.5 disabled:opacity-50"
                >
                  <GraduationCap className="w-4 h-4" /> {t("ud.start_fy_app", "Start First-Year Application")}
                </button>
              )}
              <div className="flex flex-wrap gap-2 pt-1 text-xs">
                {inst.official_website && (
                  <a
                    href={inst.official_website}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-brand-600 hover:underline"
                  >
                    {t("ud.website", "Website")} <ExternalLink className="w-3 h-3" />
                  </a>
                )}
                {(inst.application_portal_url || inst.admissions_website) && (
                  <a
                    href={inst.application_portal_url || inst.admissions_website}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-brand-600 hover:underline"
                  >
                    {t("ud.admissions_portal", "Admissions Portal")} <ExternalLink className="w-3 h-3" />
                  </a>
                )}
                {inst.net_price_calculator_url && (
                  <a
                    href={inst.net_price_calculator_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-emerald-700 hover:underline"
                  >
                    <Calculator className="w-3 h-3" /> {t("ud.net_price_calc", "Net Price Calculator")}
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Key Metrics Panels */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Panel 1: Tuition & Cost Intelligence */}
        <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600 flex items-center gap-2">
            <DollarSign className="w-4 h-4 text-emerald-600" /> {t("ud.cost_heading", "Cost & Affordability")}
          </h2>
          <dl className="space-y-2.5 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.in_state_fees", "In-State Tuition & Fees")}</dt>
              <dd className="font-semibold text-slate-900">{renderMoney(inst.tuition_in_state, inst.currency)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.out_state_fees", "Out-of-State / Intl Tuition")}</dt>
              <dd className="font-semibold text-slate-900">{renderMoney(inst.tuition_out_of_state, inst.currency)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.total_coa", "Total Cost of Attendance")}</dt>
              <dd className="font-semibold text-slate-900">{renderMoney(inst.cost_of_attendance, inst.currency)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.avg_net_price", "Avg. Net Price (Federal)")}</dt>
              <dd className="font-semibold text-emerald-700">{renderMoney(inst.avg_net_price, inst.currency)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.app_fee", "Undergrad Application Fee")}</dt>
              <dd className="font-semibold text-slate-900">{renderMoney(inst.undergrad_application_fee, inst.currency)}</dd>
            </div>
          </dl>
        </div>

        {/* Panel 2: Admissions & Benchmarks */}
        <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600 flex items-center gap-2">
            <GraduationCap className="w-4 h-4 text-indigo-600" /> {t("ud.benchmarks_heading", "Admissions Benchmarks")}
          </h2>
          <dl className="space-y-2.5 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("univ.acceptance_rate", "Acceptance Rate")}</dt>
              <dd className="font-semibold text-slate-900">{renderPct(inst.acceptance_rate)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.open_admissions", "Open Admissions")}</dt>
              <dd className="font-semibold text-slate-900">
                {inst.open_admissions === null || inst.open_admissions === undefined ? (
                  <span className="text-slate-500 italic font-normal">{t("common.not_reported", "Not Reported")}</span>
                ) : inst.open_admissions ? (
                  t("ud.open_yes", "Yes (Open Access)")
                ) : (
                  t("ud.selective", "Selective")
                )}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.academic_calendar", "Academic Calendar")}</dt>
              <dd className="font-semibold text-slate-900 capitalize">
                {inst.calendar_system ? (
                  inst.calendar_system.replace(/_/g, " ")
                ) : (
                  <span className="text-slate-500 italic font-normal">{t("common.not_reported", "Not Reported")}</span>
                )}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.sat_math", "SAT Math (25th–75th)")}</dt>
              <dd className="font-semibold text-slate-900">
                {inst.sat_math_25 && inst.sat_math_75 ? (
                  `${inst.sat_math_25}–${inst.sat_math_75}`
                ) : (
                  <span className="text-slate-500 italic font-normal">{t("common.not_reported", "Not Reported")}</span>
                )}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.act_comp", "ACT Composite (25th–75th)")}</dt>
              <dd className="font-semibold text-slate-900">
                {inst.act_composite_25 && inst.act_composite_75 ? (
                  `${inst.act_composite_25}–${inst.act_composite_75}`
                ) : (
                  <span className="text-slate-500 italic font-normal">{t("common.not_reported", "Not Reported")}</span>
                )}
              </dd>
            </div>
          </dl>
        </div>

        {/* Panel 3: Enrollment & Graduation Outcomes */}
        <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600 flex items-center gap-2">
            <Users className="w-4 h-4 text-sky-600" /> {t("ud.outcomes_heading", "Enrollment & Outcomes")}
          </h2>
          <dl className="space-y-2.5 text-sm">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.total_enrollment", "Total Enrollment")}</dt>
              <dd className="font-semibold text-slate-900">
                {inst.total_enrollment == null ? (
                  <span className="text-slate-500 italic font-normal">{t("common.not_reported", "Not Reported")}</span>
                ) : (
                  formatNumber(inst.total_enrollment)
                )}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.completion_rate", "4-Year / Less-than-4-Yr Completion")}</dt>
              <dd className="font-semibold text-slate-900">
                {renderPct(inst.completion_rate_4yr ?? inst.completion_rate_less_4yr)}
              </dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.retention_rate", "First-Year Retention Rate")}</dt>
              <dd className="font-semibold text-slate-900">{renderPct(inst.retention_rate)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.median_earnings", "10-Year Median Earnings")}</dt>
              <dd className="font-semibold text-slate-900">{renderMoney(inst.median_earnings_10yr, inst.currency)}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-600">{t("ud.intl_pct", "International Students %")}</dt>
              <dd className="font-semibold text-slate-900">{renderPct(inst.pct_international)}</dd>
            </div>
          </dl>
        </div>
      </div>

      {/* Stage 12: Official Application Portal Directory & External Handoff */}
      <OfficialPortalCard
        institutionId={inst.id}
        institutionName={inst.official_name}
        defaultPathway={inst.accepts_first_year ? "first_year" : "transfer"}
      />

      {/* Admissions Requirements, Deadlines & Dynamic Checklist */}
      <AdmissionsIntelligenceSection
        institutionId={inst.id}
        institutionName={inst.official_name}
        acceptsTransfer={inst.accepts_transfer}
        acceptsFirstYear={inst.accepts_first_year}
      />

      {/* Branch Campuses */}
      {inst.campuses && inst.campuses.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600">
            {t("ud.campuses_heading", "Associated Campuses")} ({inst.campuses.length})
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {inst.campuses.map((c) => (
              <Link
                key={c.id}
                href={`/universities/${c.id}`}
                className="p-3 rounded-xl border border-slate-200 bg-slate-50 hover:border-brand-500 hover:bg-white text-xs transition-colors"
              >
                <div className="font-bold text-slate-900">{c.official_name}</div>
                <div className="text-slate-600 mt-0.5">
                  {[c.city, c.state_province, c.country_code].filter(Boolean).join(", ")}
                </div>
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* Academic Programs & Versioned Costs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600 flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-brand-600" />{" "}
            {t("ud.programs_heading", "Academic Program Classifications")} ({inst.programs.length})
          </h2>
          {inst.programs.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {inst.programs.map((p) => (
                <span
                  key={p.id}
                  className="text-xs px-2.5 py-1 rounded-lg bg-slate-50 border border-slate-200 text-slate-800"
                >
                  {p.cip_code ? <span className="font-mono text-slate-500 mr-1.5">CIP {p.cip_code}</span> : null}
                  {p.program_name}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500 italic">
              {t("ud.programs_empty", "Program classifications not reported in current dataset.")}
            </p>
          )}
        </div>

        {/* Versioned Cost Breakdown */}
        <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600 flex items-center gap-2">
            <Database className="w-4 h-4 text-emerald-600" />{" "}
            {t("ud.costs_breakdown_heading", "Published Cost Breakdowns")} ({inst.costs.length})
          </h2>
          {inst.costs.length > 0 ? (
            <div className="space-y-3">
              {inst.costs.map((cost) => (
                <div key={cost.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-xs space-y-1">
                  <div className="flex justify-between font-bold text-slate-900">
                    <span className="capitalize">
                      {cost.student_type.replace(/_/g, " ")} ({cost.academic_year})
                    </span>
                    <span>
                      {t("ud.total_est", "Total Est")}: {renderMoney(cost.total_estimated_cost, cost.currency)}
                    </span>
                  </div>
                  <div className="text-slate-600 flex flex-wrap gap-x-4 gap-y-1">
                    <span>{t("ud.tuition_short", "Tuition")}: {renderMoney(cost.tuition, cost.currency)}</span>
                    <span>{t("ud.fees_short", "Fees")}: {renderMoney(cost.mandatory_fees, cost.currency)}</span>
                    <span>{t("ud.room_board", "Room/Board")}: {renderMoney(cost.room_board, cost.currency)}</span>
                    <span>{t("ud.books_short", "Books")}: {renderMoney(cost.books_supplies, cost.currency)}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500 italic">
              {t("ud.costs_empty", "Itemized cost tables not reported.")}
            </p>
          )}
        </div>
      </div>

      {/* Data Provenance & Verification Audit Trail */}
      <div className="bg-white border border-slate-200 rounded-2xl p-6 space-y-4 shadow-sm">
        <h2 className="text-sm font-bold uppercase tracking-wider text-slate-600 flex items-center gap-2">
          <Clock className="w-4 h-4 text-indigo-600" />{" "}
          {t("ud.prov_heading", "Data Provenance & Verification Trail")}
        </h2>
        {provenanceHistory.length > 0 ? (
          <div className="space-y-2.5">
            {provenanceHistory.map((p) => (
              <div
                key={p.id}
                className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-slate-900">{p.source_name}</span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                      {p.confidence_level}
                    </span>
                    {p.is_current && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-brand-50 text-brand-700 border border-brand-200">
                        {t("ud.current_snapshot", "Current Snapshot")}
                      </span>
                    )}
                  </div>
                  <div className="text-slate-600 mt-1 flex flex-wrap gap-3">
                    <span>{t("ud.method_label", "Method")}: {p.collection_method}</span>
                    {p.academic_year && <span>{t("ud.cycle_label", "Cycle")}: {p.academic_year}</span>}
                    <span>{t("ud.retrieved_label", "Retrieved")}: {new Date(p.retrieved_at).toLocaleDateString()}</span>
                    {p.data_hash && <span className="font-mono">SHA-256: {p.data_hash.slice(0, 12)}...</span>}
                  </div>
                </div>
                {p.source_url && (
                  <a
                    href={p.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-brand-600 hover:underline font-medium shrink-0"
                  >
                    {t("ud.source_dataset", "Source Dataset")} <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-500 italic">
            {t("ud.prov_empty", "No provenance snapshots recorded yet.")}
          </p>
        )}
      </div>
    </div>
  );
}
