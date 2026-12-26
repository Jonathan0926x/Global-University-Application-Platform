"use client";

import React, { useState } from "react";
import { ApplicationDestinationAction } from "@/components/applications/ApplicationDestinationAction";
import { ApplicationRouteItem } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export interface OfficialPortalCardProps {
  institutionId: string;
  institutionName: string;
  defaultPathway?: "first_year" | "transfer" | "graduate" | "international_first_year";
  onLaunchRecorded?: (
    route: ApplicationRouteItem | null,
    targetUrl: string,
    acknowledgeUnverified: boolean
  ) => Promise<void> | void;
  compact?: boolean;
}

/**
 * Clean University Application Action Card (Sections 2 & 5).
 * Replaces legacy verification badges, domain tags, yellow warnings, and unverified URL checkboxes
 * with a clean pathway selector and single trustworthy application action.
 */
export function OfficialPortalCard({
  institutionId,
  institutionName,
  defaultPathway = "first_year",
  onLaunchRecorded,
  compact = false,
}: OfficialPortalCardProps) {
  const { t } = useI18n();
  const [pathway, setPathway] = useState<string>(defaultPathway);

  return (
    <div
      data-testid="official-portal-card"
      className={`rounded-2xl border border-zinc-200 bg-white ${
        compact ? "p-4" : "p-5"
      } shadow-2xs flex flex-col sm:flex-row sm:items-center justify-between gap-4`}
    >
      <div>
        <h3 className="text-sm font-bold text-zinc-900">{institutionName}</h3>
        <div className="mt-1.5 flex items-center gap-2">
          <label className="text-xs font-medium text-zinc-500">
            {t("portal.pathway_label", "Pathway:")}
          </label>
          <select
            aria-label={t("portal.pathway_label", "Application Pathway")}
            value={pathway}
            onChange={(e) => setPathway(e.target.value)}
            className="rounded-lg border border-zinc-300 bg-zinc-50 px-2.5 py-1 text-xs font-semibold text-zinc-900"
          >
            <option value="first_year">{t("portal.pw_first_year", "First-Year")}</option>
            <option value="transfer">{t("portal.pw_transfer", "Transfer")}</option>
          </select>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <ApplicationDestinationAction
          institutionId={institutionId}
          pathway={pathway}
          onExternalPortalOpened={async (act) => {
            if (!act.target_url) return;
            if (onLaunchRecorded) {
              await onLaunchRecorded(null, act.target_url, false);
            } else {
              window.open(act.target_url, "_blank", "noopener,noreferrer");
            }
          }}
        />
      </div>
    </div>
  );
}
