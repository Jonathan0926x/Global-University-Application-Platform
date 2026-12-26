"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ExternalLink, Send } from "lucide-react";
import {
  fetchStudentDestinationAction,
  StudentDestinationAction,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export interface ApplicationDestinationActionProps {
  institutionId: string;
  pathway: string;
  applicationId?: string;
  initialAction?: StudentDestinationAction | null;
  onExternalPortalOpened?: (action: StudentDestinationAction) => Promise<void> | void;
  size?: "sm" | "md";
}

/**
 * Clean Single Application Destination Action (Sections 2 & 5).
 *
 * Displays ONE clear student action with zero internal verification badges,
 * domain debug tags, verification timestamps, yellow warning boxes, or checkboxes:
 * - Authorized direct UniGlobe integration -> `Submit Application`
 * - Verified external application destination -> `Open University Application Portal`
 * - Unverified portal with verified admissions page -> neutral `Official Admissions Website`
 * - Neither verified -> renders nothing (no fabricated links or alarming warnings)
 */
export function ApplicationDestinationAction({
  institutionId,
  pathway,
  applicationId,
  initialAction = null,
  onExternalPortalOpened,
  size = "md",
}: ApplicationDestinationActionProps) {
  const { t } = useI18n();
  const [action, setAction] = useState<StudentDestinationAction | null>(initialAction);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (
      initialAction &&
      initialAction.institution_id === institutionId &&
      initialAction.applicant_type === pathway
    ) {
      setAction(initialAction);
      return;
    }
    let active = true;
    fetchStudentDestinationAction(institutionId, pathway).then((res) => {
      if (active) setAction(res);
    });
    return () => {
      active = false;
    };
  }, [institutionId, pathway, initialAction]);

  if (!action || action.action_kind === "none") {
    return null;
  }

  const padCls = size === "sm" ? "px-3 py-1.5 text-xs" : "px-4 py-2.5 text-xs";

  if (action.action_kind === "direct_uniglobe") {
    const href = applicationId
      ? `/applications/${applicationId}/builder`
      : `/applications?institution_id=${institutionId}&pathway=${encodeURIComponent(pathway)}`;
    return (
      <Link
        href={href}
        data-testid="destination-action-submit-direct"
        className={`inline-flex items-center gap-2 rounded-xl bg-emerald-600 ${padCls} font-bold text-white shadow-2xs hover:bg-emerald-700 transition-colors`}
      >
        <Send className="h-3.5 w-3.5" />
        <span>{t("dest.submit_direct_btn", "Submit Application")}</span>
      </Link>
    );
  }

  if (action.action_kind === "verified_external_portal" && action.target_url) {
    const targetUrl = action.target_url;
    const handlePortalClick = async () => {
      if (busy) return;
      setBusy(true);
      try {
        if (onExternalPortalOpened) {
          await onExternalPortalOpened(action);
        } else {
          window.open(targetUrl, "_blank", "noopener,noreferrer");
        }
      } finally {
        setBusy(false);
      }
    };

    return (
      <button
        type="button"
        data-testid="destination-action-open-portal"
        disabled={busy}
        onClick={handlePortalClick}
        className={`inline-flex items-center gap-2 rounded-xl bg-zinc-900 ${padCls} font-bold text-white shadow-2xs hover:bg-zinc-800 disabled:opacity-60 transition-colors`}
      >
        <ExternalLink className="h-3.5 w-3.5" />
        <span>{t("dest.open_portal_btn", "Open University Application Portal")}</span>
      </button>
    );
  }

  if (action.action_kind === "official_admissions_website" && action.target_url) {
    return (
      <a
        href={action.target_url}
        target="_blank"
        rel="noopener noreferrer"
        data-testid="destination-action-admissions-website"
        className={`inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white ${padCls} font-semibold text-zinc-800 hover:bg-zinc-50 transition-colors`}
      >
        <span>{t("dest.visit_admissions_btn", "Official Admissions Website")}</span>
        <ExternalLink className="h-3.5 w-3.5 text-zinc-500" />
      </a>
    );
  }

  return null;
}
