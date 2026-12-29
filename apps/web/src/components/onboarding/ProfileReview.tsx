"use client";

import React from "react";
import { AlertCircle, CheckCircle2, Circle, Edit2, Loader2, ShieldCheck } from "lucide-react";
import { ProfileCompletionReport, StudentProfile } from "@/lib/api-client";
import { StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

interface ProfileReviewProps {
  pathway: StudentPathway;
  profile: StudentProfile;
  report: ProfileCompletionReport;
  completing: boolean;
  completeError: string | null;
  onJumpToStep: (stepNumber: number) => void;
  onCompleteProfile: () => void;
}

export function ProfileReview({
  pathway,
  profile,
  report,
  completing,
  completeError,
  onJumpToStep,
  onCompleteProfile,
}: ProfileReviewProps) {
  const { t } = useI18n();
  const isTransfer = pathway === "transfer";
  const fy = profile.first_year_profile;
  const tp = profile.transfer_profile;
  const colEnrollments = (profile.enrollments || []).filter(
    (e) => e.enrollment_type !== "secondary"
  );
  const totalCourses = colEnrollments.reduce((acc, e) => acc + (e.courses?.length || 0), 0);

  return (
    <div className="space-y-6" data-testid="onboarding-profile-review">
      {/* Overall Completion & Missing Mandatory Alert */}
      <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4 sm:p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-xs font-bold uppercase tracking-wider text-zinc-500">
              {t("onb.profile_completion", "Profile Completion")}
            </span>
            <div className="text-2xl font-extrabold text-zinc-950">{report.overall_percentage}%</div>
          </div>
          <span
            className={`rounded-full border px-3 py-1 text-xs font-bold ${
              report.can_complete_onboarding
                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                : "border-amber-200 bg-amber-50 text-amber-900"
            }`}
          >
            {report.can_complete_onboarding
              ? t("onb.review.ready_badge", "All Mandatory Requirements Satisfied")
              : `${report.mandatory_missing_count} ${t("onb.review.missing_count", "mandatory item(s) missing")}`}
          </span>
        </div>

        {report.missing_required_fields.length > 0 && (
          <div
            role="alert"
            data-testid="review-missing-mandatory-alert"
            className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950 space-y-1.5"
          >
            <div className="font-bold flex items-center gap-1.5">
              <AlertCircle className="h-4 w-4 text-amber-700" />
              <span>{t("onb.review.missing_heading", "Complete these mandatory items before finishing:")}</span>
            </div>
            <ul className="space-y-1 pl-5 list-disc">
              {report.missing_required_fields.map((m, idx) => (
                <li key={`${m.section_key}-${m.field}-${idx}`}>
                  <span>{t(m.message_key, m.message_default)}</span>{" "}
                  <button
                    type="button"
                    onClick={() => onJumpToStep(m.step_number)}
                    className="font-bold underline"
                  >
                    ({t("common.edit", "Edit")})
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Section-by-Section Summary Grid */}
      <div className="space-y-3">
        {report.sections.map((sec) => (
          <div
            key={sec.section_key}
            data-testid={`review-section-${sec.section_key}`}
            className="flex items-center justify-between gap-3 rounded-2xl border border-zinc-200 bg-white p-4 text-xs"
          >
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                {sec.status === "complete" ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : (
                  <Circle className="h-4 w-4 text-zinc-400" />
                )}
                <span className="font-bold text-sm text-zinc-900">
                  {t(sec.title_key, sec.title_default)}
                </span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                    sec.status === "complete"
                      ? "bg-emerald-50 text-emerald-800"
                      : sec.status === "deferred"
                        ? "bg-sky-50 text-sky-800"
                        : sec.status === "optional"
                          ? "bg-zinc-100 text-zinc-600"
                          : "bg-amber-50 text-amber-900"
                  }`}
                >
                  {sec.status === "complete"
                    ? t("onb.sec_status.complete", "Complete")
                    : sec.status === "deferred"
                      ? t("onb.sec_status.deferred", "Deferred for Later")
                      : sec.status === "optional"
                        ? t("onb.sec_status.optional", "Optional")
                        : t("onb.sec_status.incomplete", "Incomplete")}
                </span>
              </div>

              {sec.section_key === "personal_info" && (
                <p className="text-zinc-600 pl-6">
                  {[profile.first_name, profile.middle_name, profile.last_name].filter(Boolean).join(" ")} •{" "}
                  {profile.country_code || "—"} → {profile.city ? `${profile.city}, ` : ""}
                  {profile.country_of_residence || "—"}
                </p>
              )}
              {sec.section_key === "education" && fy && (
                <p className="text-zinc-600 pl-6">
                  {fy.secondary_school_name || "—"} ({fy.secondary_school_country || "—"}) •{" "}
                  {fy.high_school_curriculum || "—"} • {fy.reported_grade_value || fy.secondary_gpa || "—"} (
                  {fy.grading_scale_type || "original scale"})
                </p>
              )}
              {sec.section_key === "institutions" && (
                <p className="text-zinc-600 pl-6">
                  {colEnrollments.length} {t("onb.review.institutions_recorded", "institution(s) recorded")}
                </p>
              )}
              {sec.section_key === "academic_performance" && tp && (
                <p className="text-zinc-600 pl-6">
                  GPA: {tp.reported_gpa_value || tp.cumulative_college_gpa || "—"} ({tp.grading_scale_type || "scale_4"}) •{" "}
                  {tp.earned_credits ?? 0} {tp.credit_system || "credits"}
                </p>
              )}
              {sec.section_key === "coursework" && (
                <p className="text-zinc-600 pl-6">
                  {totalCourses} {t("onb.review.courses_recorded", "course(s) entered")}
                  {report.coursework_entry_status && report.coursework_entry_status !== "completed"
                    ? ` • ${report.coursework_entry_status.replace(/_/g, " ")}`
                    : tp?.import_coursework_later
                      ? ` • ${t("onb.cw.import_later_badge", "Importing remaining later")}`
                      : ""}
                  {report.credit_evaluation_readiness_note && !report.credit_evaluation_ready
                    ? ` — ${report.credit_evaluation_readiness_note}`
                    : ""}
                </p>
              )}
              {(sec.section_key === "academic_interests" || sec.section_key === "intended_transfer") && (
                <p className="text-zinc-600 pl-6">
                  {profile.is_major_undecided
                    ? t("onb.field.undecided_major", "Undecided / Exploratory")
                    : profile.intended_major || tp?.intended_transfer_major || "—"}{" "}
                  • {profile.intended_enrollment_term || "—"} {profile.intended_enrollment_year || ""} •{" "}
                  {(profile.preferred_countries || []).join(", ") || "—"}
                </p>
              )}
              {sec.section_key === "activities" && (
                <p className="text-zinc-600 pl-6">
                  {(profile.extracurriculars || []).length} {t("onb.review.activities_recorded", "activity/experience record(s)")}
                  {(profile.extracurriculars || []).length === 0 && report.activities_status === "no_activities"
                    ? ` • ${t("onb.act.opt_none", "No extracurricular activities to report")}`
                    : (profile.extracurriculars || []).length === 0 && report.activities_status === "prefer_not_to_disclose"
                      ? ` • ${t("onb.act.opt_undisclosed", "Prefer not to disclose")}`
                      : ""}
                </p>
              )}
              {sec.section_key === "awards" && (
                <p className="text-zinc-600 pl-6">
                  {(profile.awards || []).length} {t("onb.review.awards_recorded", "award(s)")}
                </p>
              )}
            </div>

            <button
              type="button"
              data-testid={`review-edit-step-${sec.step_number}`}
              onClick={() => onJumpToStep(sec.step_number)}
              className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-1.5 font-bold text-zinc-800 hover:bg-zinc-100"
            >
              <Edit2 className="h-3 w-3" />
              <span>{t("common.edit", "Edit")}</span>
            </button>
          </div>
        ))}
      </div>

      {completeError && (
        <div
          role="alert"
          data-testid="onboarding-complete-error"
          className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs font-medium text-red-800"
        >
          {completeError}
        </div>
      )}

      <button
        type="button"
        data-testid="complete-onboarding-cta"
        disabled={completing || !report.can_complete_onboarding}
        onClick={onCompleteProfile}
        className={`flex w-full items-center justify-center gap-2 rounded-2xl px-6 py-4 text-sm font-extrabold text-white shadow-sm transition-colors disabled:opacity-50 ${
          isTransfer ? "bg-sky-600 hover:bg-sky-700" : "bg-indigo-600 hover:bg-indigo-700"
        }`}
      >
        {completing ? (
          <Loader2 className="h-4 w-4 animate-spin" />
        ) : (
          <ShieldCheck className="h-5 w-5" />
        )}
        <span>
          {isTransfer
            ? t("onb.cta.complete_transfer", "Complete My Transfer Profile")
            : t("onb.cta.complete_fy", "Complete My Student Profile")}
        </span>
      </button>
    </div>
  );
}
