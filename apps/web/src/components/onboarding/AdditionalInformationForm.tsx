"use client";

import React from "react";
import { useI18n } from "@/lib/i18n/context";

export interface AdditionalInfoValues {
  personalCircumstances: string;
  educationalInterruptions: string;
  academicContext: string;
  relevantAchievements: string;
  applicationNotes: string;
}

interface AdditionalInformationFormProps {
  values: AdditionalInfoValues;
  onChange: (patch: Partial<AdditionalInfoValues>) => void;
}

export function AdditionalInformationForm({
  values,
  onChange,
}: AdditionalInformationFormProps) {
  const { t } = useI18n();

  return (
    <div className="space-y-4" data-testid="onboarding-additional-info-form">
      <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 text-xs text-zinc-700">
        {t(
          "onb.add_info.privacy_notice",
          "All fields below are optional. Only include academic context or background details that you voluntarily wish to reuse in university applications."
        )}
      </div>

      <div>
        <label className="mb-1 block text-xs font-bold text-zinc-700">
          {t("onb.add_info.academic_context", "Additional Academic Context (Optional)")}
        </label>
        <textarea
          rows={2}
          value={values.academicContext}
          onChange={(e) => onChange({ academicContext: e.target.value })}
          className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
        />
      </div>

      <div>
        <label className="mb-1 block text-xs font-bold text-zinc-700">
          {t("onb.add_info.interruptions", "Educational Interruptions or School Changes (Optional)")}
        </label>
        <textarea
          rows={2}
          value={values.educationalInterruptions}
          onChange={(e) => onChange({ educationalInterruptions: e.target.value })}
          className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
        />
      </div>

      <div>
        <label className="mb-1 block text-xs font-bold text-zinc-700">
          {t("onb.add_info.circumstances", "Personal Circumstances (Optional)")}
        </label>
        <textarea
          rows={2}
          value={values.personalCircumstances}
          onChange={(e) => onChange({ personalCircumstances: e.target.value })}
          className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
        />
      </div>

      <div>
        <label className="mb-1 block text-xs font-bold text-zinc-700">
          {t("onb.add_info.notes", "Additional Information for University Applications (Optional)")}
        </label>
        <textarea
          rows={2}
          value={values.applicationNotes}
          onChange={(e) => onChange({ applicationNotes: e.target.value })}
          className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
        />
      </div>
    </div>
  );
}
