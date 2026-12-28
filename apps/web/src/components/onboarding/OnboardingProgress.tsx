"use client";

import React from "react";
import { CheckCircle2, Circle } from "lucide-react";
import { ProfileSectionCompletion } from "@/lib/api-client";
import { OnboardingStepDescriptor } from "@/lib/onboarding-engine";
import { StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

interface OnboardingProgressProps {
  pathway: StudentPathway;
  steps: OnboardingStepDescriptor[];
  currentStep: number;
  overallPercentage: number;
  sections?: ProfileSectionCompletion[];
  onSelectStep: (stepNumber: number) => void;
}

export function OnboardingProgress({
  pathway,
  steps,
  currentStep,
  overallPercentage,
  sections = [],
  onSelectStep,
}: OnboardingProgressProps) {
  const { t } = useI18n();
  const secByKey = new Map(sections.map((s) => [s.section_key, s]));
  const accentBg = pathway === "transfer" ? "bg-sky-600" : "bg-indigo-600";
  const accentText = pathway === "transfer" ? "text-sky-700" : "text-indigo-700";

  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-4 sm:p-5 shadow-2xs space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-bold uppercase tracking-wider text-zinc-500">
          {t("onb.step_counter", "Step")} {currentStep} {t("onb.of", "of")} {steps.length}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-zinc-600">
            {t("onb.profile_completion", "Profile Completion")}:
          </span>
          <span
            data-testid="onboarding-overall-pct"
            className={`text-sm font-extrabold ${accentText}`}
          >
            {overallPercentage}%
          </span>
        </div>
      </div>

      <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-100">
        <div
          className={`h-full rounded-full transition-all duration-300 ${accentBg}`}
          style={{ width: `${Math.max(4, Math.min(100, overallPercentage))}%` }}
        />
      </div>

      <nav
        aria-label={t("onb.progress_nav_aria", "Onboarding Steps")}
        className="flex items-center gap-1.5 overflow-x-auto pb-1"
      >
        {steps.map((step) => {
          const sec = secByKey.get(step.sectionKey);
          const isCurrent = step.stepNumber === currentStep;
          const isComplete = sec?.status === "complete";
          return (
            <button
              key={step.stepNumber}
              type="button"
              data-testid={`onboarding-step-pill-${step.stepNumber}`}
              aria-current={isCurrent ? "step" : undefined}
              onClick={() => onSelectStep(step.stepNumber)}
              className={`flex shrink-0 items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                isCurrent
                  ? pathway === "transfer"
                    ? "border-sky-600 bg-sky-50 text-sky-950"
                    : "border-indigo-600 bg-indigo-50 text-indigo-950"
                  : isComplete
                    ? "border-emerald-200 bg-emerald-50/60 text-emerald-900 hover:bg-emerald-50"
                    : "border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50"
              }`}
            >
              {isComplete ? (
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
              ) : (
                <Circle className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
              )}
              <span>
                {step.stepNumber}. {t(step.titleKey, step.titleDefault)}
              </span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
