"use client";

import React from "react";
import { ShieldAlert } from "lucide-react";
import { GRADING_SCALE_OPTIONS } from "@/lib/onboarding-engine";
import { useI18n } from "@/lib/i18n/context";

export interface TransferAcademicPerformanceValues {
  gradingScaleType: string;
  gradingScaleLabel: string;
  reportedGpaValue: string;
  earnedCredits: string;
  creditsInProgress: string;
  creditsAttempted: string;
  creditSystem: string;
  academicStanding: string;
  academicHonors: string;
  probationDisclosed: boolean;
  probationExplanation: string;
  expectedGraduationDate: string;
  mostRecentTerm: string;
}

interface AcademicPerformanceFormProps {
  values: TransferAcademicPerformanceValues;
  fieldErrors: Record<string, string>;
  onChange: (patch: Partial<TransferAcademicPerformanceValues>) => void;
}

const CREDIT_SYSTEMS = [
  { value: "semester_hours", key: "onb.perf.cs_semester", fallback: "U.S. / Canadian Semester Credit Hours" },
  { value: "quarter_hours", key: "onb.perf.cs_quarter", fallback: "Quarter Credit Hours" },
  { value: "ects", key: "onb.perf.cs_ects", fallback: "ECTS Credits (European Higher Education Area)" },
  { value: "uk_credits", key: "onb.perf.cs_uk", fallback: "UK CATS Credits" },
  { value: "local_units", key: "onb.perf.cs_local", fallback: "National / Institutional Credit Units" },
] as const;

export function AcademicPerformanceForm({
  values,
  fieldErrors,
  onChange,
}: AcademicPerformanceFormProps) {
  const { t } = useI18n();

  return (
    <div className="space-y-5" data-testid="transfer-academic-performance-form">
      <div className="rounded-xl border border-sky-200 bg-sky-50/60 px-4 py-3 text-xs text-sky-950 flex items-start gap-2.5">
        <ShieldAlert className="h-4 w-4 text-sky-700 shrink-0 mt-0.5" />
        <span>
          {t(
            "onb.perf.integrity_notice",
            "UniGlobe stores your college GPA and credits in your institution's original grading scale and credit system. We never silently convert ECTS, semester hours, or 20-point grades without a documented institutional methodology."
          )}
        </span>
      </div>

      {/* Original GPA & Scale */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label htmlFor="tr-scale-type" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.scale_label", "Original College Grading Scale")} *
          </label>
          <select
            id="tr-scale-type"
            data-testid="tr-grading-scale-select"
            value={values.gradingScaleType}
            onChange={(e) => onChange({ gradingScaleType: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-sm text-zinc-900"
          >
            {GRADING_SCALE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {t(opt.labelKey, opt.fallback)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="tr-reported-gpa" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.gpa_label", "Cumulative College GPA / Average (Original Scale)")} *
          </label>
          <input
            id="tr-reported-gpa"
            data-testid="tr-reported-gpa-input"
            type="text"
            value={values.reportedGpaValue}
            onChange={(e) => onChange({ reportedGpaValue: e.target.value })}
            placeholder="e.g. 3.65, 15.8/20, 84%, First Class"
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
          {fieldErrors.reportedGpaValue && (
            <p className="mt-1 text-xs font-medium text-red-600">
              {t(
                fieldErrors.reportedGpaValue,
                "Please enter a valid GPA or average matching your selected original scale."
              )}
            </p>
          )}
        </div>
      </div>

      {values.gradingScaleType === "other" && (
        <div>
          <label htmlFor="tr-scale-label" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.field.custom_scale_label", "Describe Your Institution's Grading Scale")} *
          </label>
          <input
            id="tr-scale-label"
            data-testid="tr-scale-label-input"
            type="text"
            value={values.gradingScaleLabel}
            onChange={(e) => onChange({ gradingScaleLabel: e.target.value })}
            placeholder="e.g. 4.30 Canadian CGPA scale or 1–6 Swiss scale"
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
          {fieldErrors.gradingScaleLabel && (
            <p className="mt-1 text-xs font-medium text-red-600" data-testid="tr-scale-label-error">
              {t(
                fieldErrors.gradingScaleLabel,
                "Describe your institution's grading scale so your grade can be interpreted accurately."
              )}
            </p>
          )}
        </div>
      )}

      {/* Credit Totals & Credit System */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label htmlFor="tr-credits-earned" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.credits_completed", "Total Credits Completed")} *
          </label>
          <input
            id="tr-credits-earned"
            data-testid="tr-earned-credits-input"
            type="number"
            min="0"
            step="0.5"
            value={values.earnedCredits}
            onChange={(e) => onChange({ earnedCredits: e.target.value })}
            placeholder="e.g. 45"
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
          {fieldErrors.earnedCredits && (
            <p className="mt-1 text-xs font-medium text-red-600">
              {t(fieldErrors.earnedCredits, "Enter your completed credits (0 or higher).")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="tr-credits-progress" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.credits_in_progress", "Credits In Progress")}
          </label>
          <input
            id="tr-credits-progress"
            data-testid="tr-inprogress-credits-input"
            type="number"
            min="0"
            step="0.5"
            value={values.creditsInProgress}
            onChange={(e) => onChange({ creditsInProgress: e.target.value })}
            placeholder="e.g. 15"
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
        </div>

        <div>
          <label htmlFor="tr-credits-attempted" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.credits_attempted", "Total Credits Attempted")}
          </label>
          <input
            id="tr-credits-attempted"
            type="number"
            min="0"
            step="0.5"
            value={values.creditsAttempted}
            onChange={(e) => onChange({ creditsAttempted: e.target.value })}
            placeholder="e.g. 60"
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label htmlFor="tr-credit-system" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.credit_system", "Credit System")} *
          </label>
          <select
            id="tr-credit-system"
            data-testid="tr-credit-system-select"
            value={values.creditSystem}
            onChange={(e) => onChange({ creditSystem: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-sm text-zinc-900"
          >
            {CREDIT_SYSTEMS.map((cs) => (
              <option key={cs.value} value={cs.value}>
                {t(cs.key, cs.fallback)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="tr-academic-standing" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.academic_standing", "Current Academic Standing")} *
          </label>
          <select
            id="tr-academic-standing"
            data-testid="tr-academic-standing-select"
            value={values.academicStanding}
            onChange={(e) => onChange({ academicStanding: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-sm text-zinc-900"
          >
            <option value="good_standing">{t("onb.perf.standing_good", "Good Academic Standing")}</option>
            <option value="deans_list">{t("onb.perf.standing_honors", "Good Standing — Dean's List / Honors")}</option>
            <option value="academic_warning">{t("onb.perf.standing_warning", "Academic Warning / Probation")}</option>
            <option value="reinstated">{t("onb.perf.standing_reinstated", "Returned to Good Standing")}</option>
          </select>
        </div>
      </div>

      {/* Term, Expected Associate/Current Degree Completion, and Honors */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label htmlFor="tr-recent-term" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.most_recent_term", "Most Recent Completed Term")}
          </label>
          <input
            id="tr-recent-term"
            data-testid="tr-recent-term-input"
            type="text"
            value={values.mostRecentTerm}
            onChange={(e) => onChange({ mostRecentTerm: e.target.value })}
            placeholder="e.g. Fall 2026"
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
        </div>

        <div>
          <label htmlFor="tr-exp-grad" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.expected_grad", "Expected Current Program Completion (Optional)")}
          </label>
          <input
            id="tr-exp-grad"
            type="date"
            value={values.expectedGraduationDate}
            onChange={(e) => onChange({ expectedGraduationDate: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
        </div>

        <div>
          <label htmlFor="tr-honors" className="block text-xs font-bold text-zinc-800 mb-1">
            {t("onb.perf.honors", "Academic Honors (Optional)")}
          </label>
          <input
            id="tr-honors"
            type="text"
            value={values.academicHonors}
            onChange={(e) => onChange({ academicHonors: e.target.value })}
            placeholder="e.g. Phi Theta Kappa, Dean's List"
            className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
        </div>
      </div>

      {/* Voluntary Probation / Academic Standing Context Disclosure */}
      <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4 space-y-3">
        <label className="flex items-start gap-2.5 text-xs text-zinc-800 cursor-pointer">
          <input
            type="checkbox"
            checked={values.probationDisclosed}
            onChange={(e) => onChange({ probationDisclosed: e.target.checked })}
            className="mt-0.5 h-4 w-4 rounded border-zinc-300 text-sky-600"
          />
          <span>
            <strong className="font-bold">
              {t("onb.perf.probation_toggle", "Optional Academic Standing Context")}
            </strong>{" "}
            —{" "}
            {t(
              "onb.perf.probation_helper",
              "Check only if you voluntarily wish to explain a prior academic probation, withdrawal, or term interruption."
            )}
          </span>
        </label>

        {values.probationDisclosed && (
          <textarea
            rows={3}
            value={values.probationExplanation}
            onChange={(e) => onChange({ probationExplanation: e.target.value })}
            placeholder={t(
              "onb.perf.probation_placeholder",
              "Briefly share factual context and how your academic performance recovered..."
            )}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-xs text-zinc-900"
          />
        )}
      </div>
    </div>
  );
}
