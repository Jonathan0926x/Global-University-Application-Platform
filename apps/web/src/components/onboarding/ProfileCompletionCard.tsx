"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, Circle, Clock, Sparkles } from "lucide-react";
import { ProfileCompletionReport } from "@/lib/api-client";
import { getOnboardingRouteForPathway } from "@/lib/onboarding-engine";
import { StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

interface ProfileCompletionCardProps {
  report: ProfileCompletionReport;
  pathway: StudentPathway;
  compact?: boolean;
}

export function ProfileCompletionCard({
  report,
  pathway,
  compact = false,
}: ProfileCompletionCardProps) {
  const { t } = useI18n();
  const wizardRoute = getOnboardingRouteForPathway(pathway);
  const isTransfer = pathway === "transfer";
  const barColor = isTransfer ? "bg-sky-600" : "bg-indigo-600";

  return (
    <section
      data-testid="profile-completion-card"
      className="rounded-2xl border border-zinc-200 bg-white p-5 sm:p-6 shadow-xs space-y-4"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-zinc-500">
              {t("onb.profile_completion", "Profile Completion")}
            </span>
            <span
              data-testid="profile-completion-status-badge"
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                report.onboarding_status === "completed"
                  ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                  : "bg-amber-50 text-amber-900 border border-amber-200"
              }`}
            >
              {report.onboarding_status === "completed"
                ? t("onb.status.completed", "Completed")
                : t("onb.status.in_progress", "In Progress")}
            </span>
          </div>
          <div className="mt-1 flex items-baseline gap-2">
            <span
              data-testid="profile-completion-pct-value"
              className="text-3xl font-extrabold tracking-tight text-zinc-950"
            >
              {report.overall_percentage}%
            </span>
            {report.last_saved_at && (
              <span className="inline-flex items-center gap-1 text-xs text-zinc-500">
                <Clock className="h-3 w-3" />
                {t("onb.last_saved", "Last saved")}:{" "}
                {new Date(report.last_saved_at).toLocaleString([], {
                  month: "short",
                  day: "numeric",
                  hour: "2-digit",
                  minute: "2-digit",
                })}
              </span>
            )}
          </div>
        </div>

        <Link
          href={`${wizardRoute}?step=${report.recommended_next_step_number}`}
          data-testid="profile-continue-onboarding-btn"
          className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold text-white shadow-xs ${
            isTransfer ? "bg-sky-600 hover:bg-sky-700" : "bg-indigo-600 hover:bg-indigo-700"
          }`}
        >
          <span>
            {report.onboarding_status === "completed"
              ? t("onb.edit_in_wizard", "Edit Profile in Guided Wizard")
              : t("onb.resume_onboarding", "Continue Guided Onboarding")}
          </span>
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>

      <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-100">
        <div
          className={`h-full rounded-full transition-all duration-300 ${barColor}`}
          style={{ width: `${Math.max(4, Math.min(100, report.overall_percentage))}%` }}
        />
      </div>

      {/* Actionable Next-Step Recommendation */}
      <div
        data-testid="profile-next-step-recommendation"
        className="flex items-start gap-2.5 rounded-xl border border-indigo-100 bg-indigo-50/50 px-3.5 py-2.5 text-xs text-zinc-800"
      >
        <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
        <span className="font-medium">
          {t(report.recommended_next_action_key, report.recommended_next_action_default)}
        </span>
      </div>

      {!compact && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-100 text-[11px] font-bold uppercase tracking-wider text-zinc-500">
                <th className="py-2 pr-3">{t("onb.table.section", "Section")}</th>
                <th className="py-2 px-3">{t("onb.table.status", "Status")}</th>
                <th className="py-2 pl-3 text-right">{t("onb.table.action", "Action")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100">
              {report.sections.map((sec) => (
                <tr key={sec.section_key}>
                  <td className="py-2.5 pr-3 font-semibold text-zinc-900">
                    {t(sec.title_key, sec.title_default)}
                  </td>
                  <td className="py-2.5 px-3">
                    {sec.status === "complete" ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-bold text-emerald-800">
                        <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                        {t("onb.sec_status.complete", "Complete")}
                      </span>
                    ) : sec.status === "optional" ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] font-semibold text-zinc-600">
                        <Circle className="h-3 w-3 text-zinc-400" />
                        {t("onb.sec_status.optional", "Optional")}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-bold text-amber-900">
                        <Circle className="h-3 w-3 text-amber-500" />
                        {t("onb.sec_status.incomplete", "Incomplete")}
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 pl-3 text-right">
                    <Link
                      href={`${wizardRoute}?step=${sec.step_number}`}
                      data-testid={`edit-section-link-${sec.section_key}`}
                      className="font-bold text-indigo-600 hover:underline"
                    >
                      {t("common.edit", "Edit")}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
