"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Coins,
  ExternalLink,
  FileCheck2,
  FileText,
  Flag,
  Globe2,
  GraduationCap,
  HelpCircle,
  Loader2,
  Lock,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import {
  ApplicationRequirementsEvaluationPayload,
  countryCodeToFlag,
  EvaluatedRequirementItem,
  fetchApplicationRequirementsEvaluation,
  NativeBuilderApiError,
  refreshApplicationRequirementsReadiness,
  reportApplicationRequirementIssue,
} from "@/lib/api-client";
import { auth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";

function formatShortDate(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().slice(0, 10);
}

const READINESS_BADGE_STYLES: Record<string, string> = {
  ready_for_review: "bg-emerald-50 text-emerald-900 border-emerald-300",
  nearly_ready: "bg-indigo-50 text-indigo-900 border-indigo-300",
  in_progress: "bg-sky-50 text-sky-900 border-sky-300",
  needs_attention: "bg-amber-50 text-amber-950 border-amber-300",
  not_started: "bg-zinc-100 text-zinc-800 border-zinc-300",
  requirements_unavailable: "bg-stone-100 text-stone-800 border-stone-300",
};

const VERIF_BADGE_STYLES: Record<string, string> = {
  verified_official: "bg-emerald-50 text-emerald-800 border-emerald-200",
  official_source_unreviewed: "bg-amber-50 text-amber-900 border-amber-200",
  secondary_source: "bg-sky-50 text-sky-800 border-sky-200",
  unverified: "bg-zinc-100 text-zinc-700 border-zinc-200",
  conflicting_information: "bg-orange-50 text-orange-900 border-orange-300",
  expired: "bg-red-50 text-red-800 border-red-200",
  rejected: "bg-red-100 text-red-900 border-red-300",
};

export default function StudentApplicationRequirementsPage() {
  const params = useParams<{ applicationId: string }>();
  const applicationId = typeof params?.applicationId === "string" ? params.applicationId : "";
  const { t } = useI18n();

  const [mounted, setMounted] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [data, setData] = useState<ApplicationRequirementsEvaluationPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  // Student issue-reporting modal state
  const [issueModalOpen, setIssueModalOpen] = useState(false);
  const [issueReqId, setIssueReqId] = useState<string>("");
  const [issueType, setIssueType] = useState("outdated_requirement");
  const [issueDesc, setIssueDesc] = useState("");
  const [issueUrl, setIssueUrl] = useState("");
  const [submittingIssue, setSubmittingIssue] = useState(false);

  const loadEvaluation = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    setErrorMsg(null);
    setErrorStatus(null);
    try {
      const payload = await fetchApplicationRequirementsEvaluation(applicationId);
      setData(payload);
    } catch (err) {
      if (err instanceof NativeBuilderApiError) {
        setErrorStatus(err.status);
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Could not load requirements.");
      }
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    setMounted(true);
    const hasAuth = auth.getSession().isAuthenticated;
    setIsAuthenticated(hasAuth);
    if (hasAuth && applicationId) {
      void loadEvaluation();
    } else {
      setLoading(false);
    }
  }, [applicationId, loadEvaluation]);

  const handleRefreshReadiness = async () => {
    if (!applicationId || refreshing) return;
    setRefreshing(true);
    setFeedback(null);
    try {
      const updated = await refreshApplicationRequirementsReadiness(applicationId);
      setData(updated);
      setFeedback({
        kind: "success",
        text: `${t("m3.readiness.heading", "Application Readiness Assessment")}: ${updated.readiness.readiness_percentage}% (${t(`m3.status.${updated.readiness.readiness_status}`, updated.readiness.readiness_status.replace(/_/g, " "))})`,
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not recalculate readiness.",
      });
    } finally {
      setRefreshing(false);
    }
  };

  const handleSubmitIssue = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!applicationId || submittingIssue) return;
    setSubmittingIssue(true);
    setFeedback(null);
    try {
      await reportApplicationRequirementIssue(applicationId, {
        requirement_id: issueReqId || null,
        issue_type: issueType,
        description: issueDesc.trim(),
        suggested_official_url: issueUrl.trim() || null,
      });
      setIssueModalOpen(false);
      setIssueReqId("");
      setIssueDesc("");
      setIssueUrl("");
      setFeedback({
        kind: "success",
        text: t(
          "m3.issue.submitted_ok",
          "Thank you — your report has been queued for administrative source verification."
        ),
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not submit issue report.",
      });
    } finally {
      setSubmittingIssue(false);
    }
  };

  if (!mounted || loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
        <div
          role="status"
          data-testid="app-requirements-loading"
          className="rounded-2xl border border-zinc-200 bg-white p-10 text-center space-y-3"
        >
          <Loader2 className="h-7 w-7 animate-spin text-indigo-600 mx-auto" />
          <p className="text-sm font-semibold text-zinc-700">
            {t("m3.page_eyebrow", "University Requirements Intelligence")}…
          </p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-14 text-center space-y-4">
        <Lock className="h-10 w-10 text-indigo-600 mx-auto" />
        <h1 className="text-xl font-extrabold text-zinc-950">
          {t("auth.sign_in_required", "Please sign in to view your application requirements.")}
        </h1>
        <Link
          href="/login"
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-indigo-700"
        >
          {t("auth.sign_in", "Sign In")}
        </Link>
      </div>
    );
  }

  if (errorMsg || !data) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 space-y-4">
        <div
          role="alert"
          data-testid="app-requirements-error"
          className="rounded-2xl border border-red-200 bg-red-50 p-6 space-y-3"
        >
          <div className="flex items-center gap-2 text-red-900 font-extrabold text-base">
            <ShieldAlert className="h-5 w-5 text-red-700" />
            <span>
              {errorStatus === 403
                ? "Access Denied (HTTP 403)"
                : "Could Not Load Application Requirements"}
            </span>
          </div>
          <p className="text-xs text-red-900 leading-relaxed">{errorMsg}</p>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="button"
              onClick={() => void loadEvaluation()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-red-800 px-4 py-2 text-xs font-bold text-white hover:bg-red-900"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span>Retry</span>
            </button>
            <Link
              href="/applications"
              className="inline-flex items-center gap-1 text-xs font-bold text-zinc-800 hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>{t("m3.back_to_applications", "Back to Application Workspaces")}</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const { readiness, international_qualification: intlQual } = data;
  const isTransfer = readiness.applicant_pathway === "transfer";

  const outstandingMandatory = data.mandatory_requirements.filter(
    (r) =>
      r.evaluation_state !== "completed" &&
      r.evaluation_state !== "manual_review_required" &&
      r.evaluation_state !== "deferred_coursework_pending"
  );
  const manualAndDeferred = data.manual_review_requirements;
  const completedItems = data.completed_requirements;
  const optionalAndConditional = [
    ...data.optional_requirements.filter((r) => r.evaluation_state !== "completed"),
    ...data.conditional_requirements.filter(
      (r) => r.criticality === "conditional" && r.evaluation_state !== "completed"
    ),
  ];
  const unknownAndAwaiting = [
    ...data.unknown_requirements,
    ...data.awaiting_verification_requirements,
  ];

  const renderRequirementCard = (item: EvaluatedRequirementItem, tone: "mandatory" | "manual" | "completed" | "optional" | "unknown") => {
    const borderMap = {
      mandatory: "border-rose-200 bg-white",
      manual: "border-amber-200 bg-amber-50/40",
      completed: "border-emerald-200 bg-emerald-50/30",
      optional: "border-zinc-200 bg-white",
      unknown: "border-stone-200 bg-stone-50/70",
    };

    const actionLabel = t(
      `m3.action.${item.connected_feature}`,
      item.connected_feature.replace(/_/g, " ")
    );
    const verifBadge = VERIF_BADGE_STYLES[item.verification_status] || VERIF_BADGE_STYLES.unverified;

    return (
      <article
        key={item.requirement_id}
        data-testid={`req-card-${item.requirement_category}`}
        className={`rounded-2xl border p-4 space-y-2.5 shadow-2xs ${borderMap[tone]}`}
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-zinc-700">
                {item.requirement_category.replace(/_/g, " ")}
              </span>
              <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold ${verifBadge}`}>
                {t(`m3.verif.${item.verification_status}`, item.verification_status.replace(/_/g, " "))}
              </span>
              {item.counts_toward_readiness && (
                <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-bold text-indigo-900">
                  Mandatory Verified
                </span>
              )}
              {item.criticality === "optional" && (
                <span className="rounded-full bg-zinc-100 border border-zinc-200 px-2 py-0.5 text-[10px] font-semibold text-zinc-700">
                  Optional
                </span>
              )}
            </div>
            <h3 className="text-sm font-extrabold text-zinc-950">{item.title}</h3>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!readiness.is_snapshot_locked && item.evaluation_state !== "completed" && (
              <Link
                href={item.connected_feature_href}
                className="inline-flex items-center gap-1 rounded-xl bg-zinc-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
              >
                <span>{actionLabel}</span>
                <ExternalLink className="h-3 w-3" />
              </Link>
            )}
            <button
              type="button"
              onClick={() => {
                setIssueReqId(item.requirement_id);
                setIssueModalOpen(true);
              }}
              aria-label={`${t("m3.report_issue_btn", "Report Incorrect Requirement")}: ${item.title}`}
              className="inline-flex items-center gap-1 rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-zinc-700 hover:bg-zinc-50"
            >
              <Flag className="h-3 w-3 text-zinc-500" />
            </button>
          </div>
        </div>

        <p className="text-xs text-zinc-700 leading-relaxed">{item.reason}</p>

        {(item.minimum_value || item.maximum_value || item.quantity_required > 1) && (
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-zinc-600">
            {item.minimum_value && (
              <span className="rounded-lg bg-zinc-100 px-2 py-0.5 font-semibold">
                Minimum: <strong className="text-zinc-900">{item.minimum_value}</strong>
              </span>
            )}
            {item.maximum_value && (
              <span className="rounded-lg bg-zinc-100 px-2 py-0.5 font-semibold">
                Maximum: <strong className="text-zinc-900">{item.maximum_value}</strong>
              </span>
            )}
            {item.quantity_required > 1 && (
              <span className="rounded-lg bg-zinc-100 px-2 py-0.5 font-semibold">
                Progress: {item.quantity_satisfied} / {item.quantity_required}
              </span>
            )}
          </div>
        )}

        {item.matched_evidence.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-emerald-900">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
            <span className="font-semibold">{item.matched_evidence.join(" • ")}</span>
          </div>
        )}

        {item.missing_items.length > 0 && item.evaluation_state !== "completed" && (
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-rose-900">
            <AlertCircle className="h-3.5 w-3.5 text-rose-700 shrink-0" />
            <span className="font-semibold">Needed: {item.missing_items.join(" • ")}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t border-zinc-100 text-[11px] text-zinc-500">
          <span>
            Source: <strong className="text-zinc-700">{item.source_title}</strong>
            {item.verified_at ? ` • Verified ${formatShortDate(item.verified_at)}` : ""}
          </span>
          {item.official_source_url && (
            <a
              href={item.official_source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-bold text-indigo-700 hover:underline"
            >
              <span>Official Source</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>
      </article>
    );
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      {/* Header Banner */}
      <header
        data-testid="app-requirements-header"
        className={`rounded-3xl border p-6 sm:p-7 shadow-2xs ${
          isTransfer
            ? "border-sky-200 bg-gradient-to-r from-sky-50 via-white to-cyan-50/70"
            : "border-indigo-200 bg-gradient-to-r from-indigo-50 via-white to-violet-50/70"
        }`}
      >
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                href="/applications"
                className="inline-flex items-center gap-1 text-xs font-bold text-zinc-700 hover:underline mr-1"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>{t("m3.back_to_applications", "Back to Application Workspaces")}</span>
              </Link>
              <span
                data-testid="requirements-pathway-badge"
                className={`rounded-full px-3 py-0.5 text-[11px] font-bold ${
                  isTransfer ? "bg-sky-100 text-sky-900" : "bg-indigo-100 text-indigo-900"
                }`}
              >
                {isTransfer
                  ? t("common.transfer_applicant", "Transfer Applicant")
                  : t("common.first_year_applicant", "First-Year Applicant")}
              </span>
              <span className="rounded-full border border-zinc-300 bg-white px-3 py-0.5 text-[11px] font-semibold text-zinc-800">
                {readiness.applicant_classification === "domestic"
                  ? t("m3.class.domestic", "Domestic Applicant")
                  : t("m3.class.international", "International Applicant")}
              </span>
            </div>

            <h1
              data-testid="requirements-institution-heading"
              className="text-2xl sm:text-3xl font-extrabold text-zinc-950 flex items-center gap-2.5"
            >
              <span>{countryCodeToFlag(readiness.country_code)}</span>
              <span>{readiness.institution_name}</span>
            </h1>

            <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1 text-xs">
              <div className="rounded-xl border border-zinc-200/80 bg-white/90 px-3 py-2">
                <dt className="text-[10px] font-bold uppercase text-zinc-500">
                  {t("m3.meta.program", "Program / Major")}
                </dt>
                <dd className="font-bold text-zinc-900 truncate">
                  {readiness.program_name || t("common.undeclared", "Undeclared")}
                </dd>
              </div>
              <div className="rounded-xl border border-zinc-200/80 bg-white/90 px-3 py-2">
                <dt className="text-[10px] font-bold uppercase text-zinc-500">
                  {t("m3.meta.intake", "Intended Intake")}
                </dt>
                <dd className="font-bold text-zinc-900">{readiness.intake_term || "Fall 2027"}</dd>
              </div>
              <div className="rounded-xl border border-zinc-200/80 bg-white/90 px-3 py-2">
                <dt className="text-[10px] font-bold uppercase text-zinc-500">
                  {t("m3.meta.academic_year", "Academic Cycle")}
                </dt>
                <dd className="font-bold text-zinc-900">{readiness.academic_year}</dd>
              </div>
              <div className="rounded-xl border border-zinc-200/80 bg-white/90 px-3 py-2">
                <dt className="text-[10px] font-bold uppercase text-zinc-500">
                  {t("m3.meta.last_verified", "Most Recent Official Verification")}
                </dt>
                <dd data-testid="most-recent-verification-date" className="font-bold text-zinc-900">
                  {formatShortDate(readiness.most_recent_verification_at)}
                </dd>
              </div>
            </dl>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              data-testid="refresh-readiness-btn"
              disabled={refreshing || readiness.is_snapshot_locked}
              onClick={handleRefreshReadiness}
              className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
              <span>{t("m3.refresh_readiness_btn", "Recalculate Readiness")}</span>
            </button>
            <button
              type="button"
              data-testid="open-report-issue-modal-btn"
              onClick={() => {
                setIssueReqId("");
                setIssueModalOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
            >
              <Flag className="h-3.5 w-3.5 text-amber-700" />
              <span>{t("m3.report_issue_btn", "Report Incorrect Requirement")}</span>
            </button>
            <Link
              href={`/applications/${applicationId}/builder`}
              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
            >
              <ClipboardCheck className="h-3.5 w-3.5" />
              <span>{t("m3.open_builder_link", "Open Application Builder")}</span>
            </Link>
          </div>
        </div>
      </header>

      {feedback && (
        <div
          role={feedback.kind === "error" ? "alert" : "status"}
          data-testid="requirements-feedback-banner"
          className={`rounded-2xl border px-4 py-3 text-xs font-semibold flex items-center justify-between gap-3 ${
            feedback.kind === "error"
              ? "border-red-200 bg-red-50 text-red-950"
              : "border-emerald-200 bg-emerald-50 text-emerald-950"
          }`}
        >
          <span>{feedback.text}</span>
          <button type="button" onClick={() => setFeedback(null)} className="underline">
            {t("common.dismiss", "Dismiss")}
          </button>
        </div>
      )}

      {/* Section 7: Application Readiness Assessment & 6 Dimensions */}
      <section
        aria-labelledby="readiness-heading"
        data-testid="application-readiness-card"
        className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <h2 id="readiness-heading" className="text-base font-extrabold text-zinc-950">
              {t("m3.readiness.heading", "Application Readiness Assessment")}
            </h2>
            <p className="text-xs text-zinc-600">
              {t("m3.readiness.mandatory_counter", "{done} of {total} mandatory verified requirements completed")
                .replace("{done}", String(readiness.mandatory_verified_completed))
                .replace("{total}", String(readiness.mandatory_verified_total))}
            </p>
          </div>

          <div className="flex items-center gap-3">
            <span
              data-testid="readiness-status-badge"
              className={`rounded-full border px-3.5 py-1 text-xs font-extrabold ${
                READINESS_BADGE_STYLES[readiness.readiness_status] || READINESS_BADGE_STYLES.in_progress
              }`}
            >
              {t(
                `m3.status.${readiness.readiness_status}`,
                readiness.readiness_status.replace(/_/g, " ")
              )}
            </span>
            <div
              data-testid="readiness-percentage-value"
              className="text-2xl font-black text-zinc-950 tabular-nums"
            >
              {readiness.readiness_percentage}%
            </div>
          </div>
        </div>

        {/* Overall Progress Bar */}
        <div className="h-2.5 w-full rounded-full bg-zinc-100 overflow-hidden">
          <div
            className="h-full rounded-full bg-indigo-600 transition-all"
            style={{ width: `${Math.min(100, Math.max(0, readiness.readiness_percentage))}%` }}
          />
        </div>

        {/* Snapshot Immutability / Deferred Coursework / Partial Evaluation Warnings */}
        {readiness.is_snapshot_locked && (
          <div
            data-testid="snapshot-locked-banner"
            className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 text-xs text-emerald-950 flex items-start gap-2"
          >
            <Lock className="h-4 w-4 text-emerald-700 shrink-0 mt-0.5" />
            <span>
              {t(
                "m3.readiness.snapshot_locked_notice",
                "Submitted Application Snapshot Locked — requirements are evaluated against your immutable submitted snapshot and pinned document versions."
              )}
            </span>
          </div>
        )}

        {readiness.deferred_coursework_notice && (
          <div
            data-testid="deferred-coursework-banner"
            className="rounded-xl border border-sky-200 bg-sky-50/80 p-3 text-xs text-sky-950 flex items-start gap-2"
          >
            <BookOpen className="h-4 w-4 text-sky-700 shrink-0 mt-0.5" />
            <span>{readiness.deferred_coursework_notice}</span>
          </div>
        )}

        {readiness.partial_evaluation_warning && (
          <div
            data-testid="partial-evaluation-warning"
            className="rounded-xl border border-amber-200 bg-amber-50/80 p-3 text-xs text-amber-950 flex items-start gap-2"
          >
            <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
            <span>{readiness.partial_evaluation_warning}</span>
          </div>
        )}

        {/* 6 Readiness Dimensions Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {readiness.dimensions.map((dim) => (
            <div
              key={dim.dimension}
              data-testid={`readiness-dim-${dim.dimension}`}
              className="rounded-2xl border border-zinc-200 bg-zinc-50/60 p-3.5 space-y-2"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold text-zinc-900">
                  {t(`m3.dim.${dim.dimension}`, dim.dimension.replace(/_/g, " "))}
                </span>
                <span className="text-xs font-extrabold text-zinc-800 tabular-nums">
                  {dim.mandatory_verified_total > 0
                    ? `${dim.mandatory_verified_completed}/${dim.mandatory_verified_total}`
                    : "—"}
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-zinc-200 overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    dim.status === "completed"
                      ? "bg-emerald-600"
                      : dim.status === "needs_attention"
                        ? "bg-amber-500"
                        : "bg-indigo-600"
                  }`}
                  style={{ width: `${dim.progress_pct ?? 0}%` }}
                />
              </div>
              <div className="text-[11px] text-zinc-500 flex items-center justify-between">
                <span>
                  {dim.mandatory_verified_total > 0
                    ? `${dim.progress_pct ?? 0}% verified mandatory`
                    : `${dim.optional_total} optional`}
                </span>
                {dim.unknown_or_unverified_total > 0 && (
                  <span className="text-amber-800 font-semibold">
                    {dim.unknown_or_unverified_total} unreviewed
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>

        {/* Non-Admission-Probability & Non-Submission Disclaimers */}
        <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-[11px] text-zinc-600 space-y-1">
          <p className="font-semibold text-zinc-800">
            • {t("m3.readiness.disclaimer_prob", readiness.non_admission_probability_disclaimer)}
          </p>
          <p>
            • {t("m3.readiness.disclaimer_submit", readiness.non_submission_disclaimer)}
          </p>
        </div>
      </section>

      {/* Section 5: International Qualification & Native Grading Evaluation */}
      <section
        aria-labelledby="intl-qual-heading"
        data-testid="international-qualification-card"
        className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-3"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Globe2 className="h-5 w-5 text-indigo-600" />
            <h2 id="intl-qual-heading" className="text-sm font-extrabold text-zinc-950">
              {t("m3.qual.heading", "International Qualification & Native Grading Evaluation")}
            </h2>
          </div>
          <span className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-0.5 text-[11px] font-bold text-indigo-900">
            {t(`m3.qual.policy.${intlQual.policy_status}`, intlQual.policy_status.replace(/_/g, " "))}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
            <div className="text-[10px] font-bold uppercase text-zinc-500">Educational System</div>
            <div className="font-bold text-zinc-900 mt-0.5">{intlQual.system_label}</div>
            {intlQual.education_stage && (
              <div className="text-[11px] text-zinc-600 mt-0.5">Stage: {intlQual.education_stage}</div>
            )}
          </div>
          <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
            <div className="text-[10px] font-bold uppercase text-zinc-500">
              {t("m3.qual.original_grade", "Original Grade Preserved")}
            </div>
            <div data-testid="preserved-original-grade" className="font-extrabold text-zinc-950 mt-0.5">
              {intlQual.original_grade_display || t("common.not_provided", "Not provided")}
            </div>
            <div className="text-[11px] text-emerald-800 font-semibold mt-0.5">
              {t("m3.qual.no_fake_gpa", "No synthetic 4.0 GPA conversion applied")}
            </div>
          </div>
          <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
            <div className="text-[10px] font-bold uppercase text-zinc-500">Supported Stages</div>
            <div className="text-[11px] text-zinc-700 mt-0.5">
              {intlQual.supported_stages.join(" • ")}
            </div>
          </div>
        </div>

        <p className="text-xs text-zinc-700 leading-relaxed">{intlQual.explanation}</p>

        {intlQual.missing_equivalency_evidence.length > 0 && (
          <div
            data-testid="missing-equivalency-evidence"
            className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-950 space-y-1"
          >
            <div className="font-bold">Missing Equivalency / Supporting Evidence:</div>
            <ul className="list-disc pl-5 space-y-0.5">
              {intlQual.missing_equivalency_evidence.map((ev, idx) => (
                <li key={idx}>{ev}</li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {/* 1. Outstanding Mandatory Verified Requirements */}
      <section aria-labelledby="sec-mandatory" className="space-y-3">
        <h2 id="sec-mandatory" className="text-sm font-extrabold uppercase tracking-wider text-rose-900 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 text-rose-700" />
          <span>
            {t("m3.sec.outstanding_mandatory", "Outstanding Mandatory Verified Requirements")} (
            {outstandingMandatory.length})
          </span>
        </h2>
        {outstandingMandatory.length === 0 ? (
          <div className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-4 text-xs font-semibold text-emerald-900">
            {readiness.has_verified_requirements
              ? "No outstanding mandatory verified blockers remain."
              : "No officially verified mandatory requirements are currently published in UniGlobe for this institution and pathway."}
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3">
            {outstandingMandatory.map((it) => renderRequirementCard(it, "mandatory"))}
          </div>
        )}
      </section>

      {/* 2. Manual Review & Deferred Coursework */}
      {manualAndDeferred.length > 0 && (
        <section aria-labelledby="sec-manual" className="space-y-3">
          <h2 id="sec-manual" className="text-sm font-extrabold uppercase tracking-wider text-amber-900 flex items-center gap-2">
            <Clock className="h-4 w-4 text-amber-700" />
            <span>
              {t("m3.sec.manual_and_deferred", "Manual Review & Deferred Coursework Items")} (
              {manualAndDeferred.length})
            </span>
          </h2>
          <div className="grid grid-cols-1 gap-3">
            {manualAndDeferred.map((it) => renderRequirementCard(it, "manual"))}
          </div>
        </section>
      )}

      {/* 3. Completed Requirements */}
      {completedItems.length > 0 && (
        <section aria-labelledby="sec-completed" className="space-y-3">
          <h2 id="sec-completed" className="text-sm font-extrabold uppercase tracking-wider text-emerald-900 flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            <span>
              {t("m3.sec.completed", "Completed Requirements")} ({completedItems.length})
            </span>
          </h2>
          <div className="grid grid-cols-1 gap-3">
            {completedItems.map((it) => renderRequirementCard(it, "completed"))}
          </div>
        </section>
      )}

      {/* 4. Optional & Conditional Requirements */}
      {optionalAndConditional.length > 0 && (
        <section aria-labelledby="sec-optional" className="space-y-3">
          <h2 id="sec-optional" className="text-sm font-extrabold uppercase tracking-wider text-zinc-700 flex items-center gap-2">
            <FileText className="h-4 w-4 text-zinc-600" />
            <span>
              {t(
                "m3.sec.optional_conditional",
                "Optional & Conditional Requirements (Do Not Reduce Readiness)"
              )}{" "}
              ({optionalAndConditional.length})
            </span>
          </h2>
          <div className="grid grid-cols-1 gap-3">
            {optionalAndConditional.map((it) => renderRequirementCard(it, "optional"))}
          </div>
        </section>
      )}

      {/* 5. Unknown & Awaiting-Verification Items */}
      {unknownAndAwaiting.length > 0 && (
        <section aria-labelledby="sec-unknown" className="space-y-3">
          <h2 id="sec-unknown" className="text-sm font-extrabold uppercase tracking-wider text-stone-700 flex items-center gap-2">
            <HelpCircle className="h-4 w-4 text-stone-600" />
            <span>
              {t("m3.sec.unknown_unverified", "Unknown & Awaiting-Verification Items")} (
              {unknownAndAwaiting.length})
            </span>
          </h2>
          <div className="grid grid-cols-1 gap-3">
            {unknownAndAwaiting.map((it) => renderRequirementCard(it, "unknown"))}
          </div>
        </section>
      )}

      {/* Section 9: Deadlines & Native-Currency Application Costs */}
      <section
        id="deadlines-fees"
        aria-labelledby="sec-deadlines-fees"
        className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-4"
      >
        <h2 id="sec-deadlines-fees" className="text-sm font-extrabold uppercase tracking-wider text-zinc-900 flex items-center gap-2">
          <Calendar className="h-4 w-4 text-indigo-600" />
          <span>{t("m3.sec.deadlines_fees", "Official Deadlines & Application Costs")}</span>
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-2">
            <h3 className="text-xs font-bold text-zinc-700">Application Deadlines ({data.deadlines.length})</h3>
            {data.deadlines.length === 0 ? (
              <p className="text-xs text-zinc-500">
                No verified cycle-specific deadlines recorded yet — consult the official admissions portal.
              </p>
            ) : (
              data.deadlines.map((dl) => (
                <div
                  key={dl.id}
                  className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <strong className="text-zinc-900">
                      {dl.intake_term} — {dl.deadline_type.replace(/_/g, " ")}
                    </strong>
                    <span className="font-mono font-bold text-indigo-900">
                      {dl.is_rolling ? "Rolling" : dl.deadline_date || "TBD"}
                    </span>
                  </div>
                  {dl.notes && <p className="text-[11px] text-zinc-600">{dl.notes}</p>}
                  <a
                    href={dl.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-700 hover:underline"
                  >
                    <span>{dl.source_name}</span>
                    <ExternalLink className="h-2.5 w-2.5" />
                  </a>
                </div>
              ))
            )}
          </div>

          <div className="space-y-2">
            <h3 className="text-xs font-bold text-zinc-700 flex items-center gap-1.5">
              <Coins className="h-3.5 w-3.5 text-amber-600" />
              <span>Application Fees in Original Currency ({data.application_fees.length})</span>
            </h3>
            {data.application_fees.length === 0 ? (
              <p className="text-xs text-zinc-500">
                No verified application fee schedule recorded yet — never estimated or converted without official evidence.
              </p>
            ) : (
              data.application_fees.map((fee) => (
                <div
                  key={fee.id}
                  data-testid="application-fee-card"
                  className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <strong className="text-zinc-950">
                      {fee.is_free_application
                        ? "Free Application (0)"
                        : fee.fee_amount !== null && fee.fee_amount !== undefined
                          ? `${fee.fee_amount} ${fee.fee_currency || ""}`
                          : "Fee Unspecified"}
                    </strong>
                    <span className="rounded-full bg-white border border-zinc-200 px-2 py-0.5 text-[10px] font-bold text-zinc-700">
                      {fee.fee_waiver_available ? "Fee Waiver Available" : "Standard Fee Policy"}
                    </span>
                  </div>
                  {fee.fee_waiver_eligibility_notes && (
                    <p className="text-[11px] text-zinc-600">{fee.fee_waiver_eligibility_notes}</p>
                  )}
                  <a
                    href={fee.official_source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-700 hover:underline"
                  >
                    <span>{fee.source_title}</span>
                    <ExternalLink className="h-2.5 w-2.5" />
                  </a>
                </div>
              ))
            )}
          </div>
        </div>
      </section>

      {/* Section 4: Official Supporting Sources */}
      {data.sources.length > 0 && (
        <section
          aria-labelledby="sec-sources"
          className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-3"
        >
          <h2 id="sec-sources" className="text-sm font-extrabold uppercase tracking-wider text-zinc-900 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-emerald-700" />
            <span>
              {t("m3.sec.sources", "Official Supporting Sources & Provenance")} ({data.sources.length})
            </span>
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {data.sources.map((src) => (
              <div key={src.id} className="rounded-xl border border-zinc-200 bg-zinc-50/50 p-3 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <strong className="text-zinc-900">{src.source_title}</strong>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                      VERIF_BADGE_STYLES[src.verification_status] || VERIF_BADGE_STYLES.unverified
                    }`}
                  >
                    {t(`m3.verif.${src.verification_status}`, src.verification_status)}
                  </span>
                </div>
                <div className="text-[11px] text-zinc-600">
                  {src.publishing_institution}
                  {src.verified_at ? ` • Verified ${formatShortDate(src.verified_at)}` : ""}
                </div>
                <a
                  href={src.official_source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] font-bold text-indigo-700 hover:underline break-all"
                >
                  <span>{src.official_source_url}</span>
                  <ExternalLink className="h-2.5 w-2.5 shrink-0" />
                </a>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Accessible Student Issue Reporting Modal */}
      {issueModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="issue-modal-heading"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <form
            onSubmit={handleSubmitIssue}
            className="w-full max-w-lg rounded-2xl border border-zinc-200 bg-white p-6 shadow-xl space-y-4"
          >
            <div className="flex items-center justify-between gap-2">
              <h2 id="issue-modal-heading" className="text-sm font-extrabold text-zinc-950">
                {t("m3.issue.modal_title", "Report Inaccurate or Outdated University Requirement")}
              </h2>
              <button
                type="button"
                aria-label={t("common.cancel", "Cancel")}
                onClick={() => setIssueModalOpen(false)}
                className="rounded-lg p-1 text-zinc-500 hover:bg-zinc-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div>
              <label htmlFor="issue-type-select" className="block text-xs font-bold text-zinc-700 mb-1">
                {t("m3.issue.type_label", "Issue Category")}
              </label>
              <select
                id="issue-type-select"
                value={issueType}
                onChange={(e) => setIssueType(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              >
                <option value="outdated_requirement">Outdated Requirement</option>
                <option value="incorrect_threshold">Incorrect GPA / Test / Credit Threshold</option>
                <option value="wrong_deadline_or_fee">Wrong Deadline or Application Fee</option>
                <option value="broken_source_link">Broken Official Source Link</option>
                <option value="missing_requirement">Missing Requirement</option>
                <option value="other">Other</option>
              </select>
            </div>

            <div>
              <label htmlFor="issue-desc-input" className="block text-xs font-bold text-zinc-700 mb-1">
                {t("m3.issue.desc_label", "What appears inaccurate or outdated?")} *
              </label>
              <textarea
                id="issue-desc-input"
                data-testid="report-issue-description"
                required
                minLength={10}
                rows={4}
                value={issueDesc}
                onChange={(e) => setIssueDesc(e.target.value)}
                placeholder="Describe the discrepancy from the official admissions website..."
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>

            <div>
              <label htmlFor="issue-url-input" className="block text-xs font-bold text-zinc-700 mb-1">
                {t("m3.issue.url_label", "Official University URL (optional, HTTPS)")}
              </label>
              <input
                id="issue-url-input"
                data-testid="report-issue-url"
                type="url"
                value={issueUrl}
                onChange={(e) => setIssueUrl(e.target.value)}
                placeholder="https://admissions.university.edu/..."
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setIssueModalOpen(false)}
                className="rounded-xl border border-zinc-300 bg-white px-4 py-2 text-xs font-bold text-zinc-700 hover:bg-zinc-50"
              >
                {t("common.cancel", "Cancel")}
              </button>
              <button
                type="submit"
                data-testid="submit-report-issue-btn"
                disabled={submittingIssue || issueDesc.trim().length < 10}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {submittingIssue && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                <span>{t("m3.issue.submit_btn", "Submit Report for Admin Review")}</span>
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
