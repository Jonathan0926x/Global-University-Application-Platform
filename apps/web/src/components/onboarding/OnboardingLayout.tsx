"use client";

import React from "react";
import Link from "next/link";
import { ArrowRightLeft, GraduationCap, LayoutDashboard } from "lucide-react";
import { ProfileSectionCompletion } from "@/lib/api-client";
import { AutosaveSnapshotState, OnboardingStepDescriptor } from "@/lib/onboarding-engine";
import { StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";
import { AutosaveIndicator } from "./AutosaveIndicator";
import { OnboardingProgress } from "./OnboardingProgress";

interface OnboardingLayoutProps {
  pathway: StudentPathway;
  steps: OnboardingStepDescriptor[];
  currentStep: number;
  overallPercentage: number;
  sections?: ProfileSectionCompletion[];
  autosaveState: AutosaveSnapshotState;
  onSelectStep: (stepNumber: number) => void;
  onRetrySave: () => void;
  onReloadLatest: () => void;
  children: React.ReactNode;
}

export function OnboardingLayout({
  pathway,
  steps,
  currentStep,
  overallPercentage,
  sections,
  autosaveState,
  onSelectStep,
  onRetrySave,
  onReloadLatest,
  children,
}: OnboardingLayoutProps) {
  const { t } = useI18n();
  const activeStep = steps.find((s) => s.stepNumber === currentStep) || steps[0];
  const isTransfer = pathway === "transfer";
  const dashboardHref = isTransfer ? "/transfer" : "/first-year";

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-gradient-to-b from-slate-50 to-white py-6 sm:py-10 px-4 sm:px-6">
      <div className="mx-auto max-w-4xl space-y-5">
        {/* Top Pathway & Autosave Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span
                data-testid="onboarding-pathway-badge"
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-extrabold uppercase tracking-wide ${
                  isTransfer
                    ? "border-sky-200 bg-sky-50 text-sky-900"
                    : "border-indigo-200 bg-indigo-50 text-indigo-900"
                }`}
              >
                {isTransfer ? (
                  <>
                    <ArrowRightLeft className="h-3.5 w-3.5 text-sky-600" />
                    <span>{t("onb.transfer_wizard_badge", "Transfer Student Onboarding")}</span>
                  </>
                ) : (
                  <>
                    <GraduationCap className="h-3.5 w-3.5 text-indigo-600" />
                    <span>{t("onb.fy_wizard_badge", "First-Year Student Onboarding")}</span>
                  </>
                )}
              </span>

              <AutosaveIndicator
                state={autosaveState}
                onRetry={onRetrySave}
                onReloadLatest={onReloadLatest}
              />
            </div>

            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-950">
              {t(activeStep.titleKey, activeStep.titleDefault)}
            </h1>
            <p className="text-xs sm:text-sm text-zinc-600">
              {t(activeStep.subtitleKey, activeStep.subtitleDefault)}
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <Link
              href="/profile"
              data-testid="onboarding-profile-dashboard-link"
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
            >
              <span>{t("onb.view_profile_dashboard", "Profile Dashboard")}</span>
            </Link>
            <Link
              href={dashboardHref}
              data-testid="onboarding-exit-os-link"
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
            >
              <LayoutDashboard className="h-3.5 w-3.5" />
              <span>
                {isTransfer
                  ? t("header.transfer_os", "Transfer OS")
                  : t("header.fy_os", "First-Year OS")}
              </span>
            </Link>
          </div>
        </div>

        {/* Multi-Step Progress Bar & Section Pills */}
        <OnboardingProgress
          pathway={pathway}
          steps={steps}
          currentStep={currentStep}
          overallPercentage={overallPercentage}
          sections={sections}
          onSelectStep={onSelectStep}
        />

        {/* Active Step Card */}
        <div className="rounded-3xl border border-zinc-200 bg-white p-5 sm:p-8 shadow-xs">
          {children}
        </div>
      </div>
    </div>
  );
}
