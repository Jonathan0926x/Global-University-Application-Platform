"use client";

import React from "react";
import { ArrowLeft, ArrowRight, Loader2, Save } from "lucide-react";
import { StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

interface OnboardingStepNavigationProps {
  pathway: StudentPathway;
  currentStep: number;
  totalSteps: number;
  isSaving: boolean;
  isOptionalStep?: boolean;
  onBack: () => void;
  onSaveDraft: () => void;
  onNext: () => void;
}

export function OnboardingStepNavigation({
  pathway,
  currentStep,
  totalSteps,
  isSaving,
  isOptionalStep = false,
  onBack,
  onSaveDraft,
  onNext,
}: OnboardingStepNavigationProps) {
  const { t } = useI18n();
  const isFirst = currentStep <= 1;
  const isLast = currentStep >= totalSteps;
  const primaryBtnClass =
    pathway === "transfer"
      ? "bg-sky-600 hover:bg-sky-700 text-white"
      : "bg-indigo-600 hover:bg-indigo-700 text-white";

  return (
    <div className="flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-3 border-t border-zinc-200 pt-5 mt-6">
      <div className="flex items-center gap-2">
        {!isFirst && (
          <button
            type="button"
            data-testid="onboarding-back-btn"
            disabled={isSaving}
            onClick={onBack}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-4 py-2.5 text-xs font-bold text-zinc-800 hover:bg-zinc-50 disabled:opacity-50"
          >
            <ArrowLeft className="h-4 w-4" />
            <span>{t("onb.nav.back", "Back")}</span>
          </button>
        )}

        <button
          type="button"
          data-testid="onboarding-save-btn"
          disabled={isSaving}
          onClick={onSaveDraft}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-zinc-200 bg-zinc-50 px-4 py-2.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-100 disabled:opacity-50"
        >
          {isSaving ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Save className="h-3.5 w-3.5" />
          )}
          <span>{t("onb.nav.save_progress", "Save Progress")}</span>
        </button>
      </div>

      {!isLast && (
        <button
          type="button"
          data-testid="onboarding-next-btn"
          disabled={isSaving}
          onClick={onNext}
          className={`inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-xs sm:text-sm font-bold shadow-xs transition-colors disabled:opacity-50 ${primaryBtnClass}`}
        >
          <span>
            {isOptionalStep
              ? t("onb.nav.save_or_skip", "Save & Continue")
              : t("onb.nav.next", "Save & Continue")}
          </span>
          <ArrowRight className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}
