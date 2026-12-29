"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Eye, Loader2, Lock, RefreshCw, ShieldCheck } from "lucide-react";
import {
  ApplicationProfileSnapshotPayload,
  approveApplicationProfileSnapshot,
  fetchApplicationProfileSnapshot,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

interface ApplicationProfileSnapshotPanelProps {
  applicationId: string;
  applicationStatus?: string;
  onApproved?: () => void;
}

export function ApplicationProfileSnapshotPanel({
  applicationId,
  applicationStatus,
  onApproved,
}: ApplicationProfileSnapshotPanelProps) {
  const { t } = useI18n();
  const [data, setData] = useState<ApplicationProfileSnapshotPayload | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [approving, setApproving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    const res = await fetchApplicationProfileSnapshot(applicationId);
    if (res) setData(res);
  }, [applicationId]);

  useEffect(() => {
    void load();
  }, [load, applicationStatus]);

  if (!data) return null;

  const handleApprove = async () => {
    setApproving(true);
    setNotice(null);
    try {
      const updated = await approveApplicationProfileSnapshot(applicationId);
      setData(updated);
      setShowPreview(false);
      setNotice(
        t(
          "snap.approved_notice",
          "Approved! Your master profile details have been copied into this application's snapshot."
        )
      );
      onApproved?.();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not approve profile snapshot.");
    } finally {
      setApproving(false);
    }
  };

  if (data.is_locked) {
    return (
      <div
        data-testid={`app-snapshot-locked-${applicationId}`}
        className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-3.5 py-2.5 text-xs text-emerald-950 flex flex-wrap items-center justify-between gap-2"
      >
        <div className="flex items-center gap-2">
          <Lock className="h-3.5 w-3.5 text-emerald-700 shrink-0" />
          <span className="font-bold">
            {t("snap.locked_title", "Protected Submitted Profile Snapshot")}
            {data.profile_snapshot_version ? ` (v${data.profile_snapshot_version})` : ""}
          </span>
          <span className="text-emerald-800">
            —{" "}
            {t(
              "snap.locked_desc",
              "Editing your master Student Profile will never overwrite this submitted application."
            )}
          </span>
        </div>
      </div>
    );
  }

  const masterPersonal = (data.master_preview?.personal_info || {}) as Record<string, unknown>;
  const masterAc = (data.master_preview?.academic_interests || {}) as Record<string, unknown>;

  return (
    <div
      data-testid={`app-snapshot-panel-${applicationId}`}
      className="rounded-xl border border-indigo-200/80 bg-indigo-50/40 px-3.5 py-3 text-xs space-y-2.5"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-zinc-800">
          <ShieldCheck className="h-4 w-4 text-indigo-600 shrink-0" />
          <span>
            <strong className="font-bold text-zinc-950">
              {t("snap.reusable_title", "Reusable Master Profile Sync")}
            </strong>{" "}
            —{" "}
            {data.has_unapproved_master_changes
              ? t(
                  "snap.unapproved_changes",
                  "Your master Student Profile has newer details ready to review and apply to this application."
                )
              : t(
                  "snap.up_to_date",
                  "Synced with your approved master Student Profile snapshot."
                )}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            type="button"
            data-testid={`review-snapshot-btn-${applicationId}`}
            onClick={() => setShowPreview((p) => !p)}
            className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-bold text-zinc-800 hover:bg-zinc-50"
          >
            <Eye className="h-3 w-3" />
            <span>{t("snap.review_btn", "Review Profile Data")}</span>
          </button>

          {data.has_unapproved_master_changes && (
            <button
              type="button"
              disabled={approving}
              data-testid={`approve-snapshot-btn-${applicationId}`}
              onClick={handleApprove}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {approving ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <RefreshCw className="h-3 w-3" />
              )}
              <span>{t("snap.approve_btn", "Approve & Apply to Application")}</span>
            </button>
          )}
        </div>
      </div>

      {showPreview && (
        <div
          data-testid={`snapshot-preview-box-${applicationId}`}
          className="rounded-xl border border-zinc-200 bg-white p-3 text-[11px] text-zinc-700 space-y-1.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 font-bold text-zinc-900">
            <span>
              {t("snap.preview_heading", "Master Profile Preview (v")}{data.current_master_profile_version})
            </span>
            {typeof data.snapshot_history_count === "number" && data.snapshot_history_count > 0 && (
              <span className="text-[10px] font-semibold text-zinc-500">
                {data.snapshot_history_count} prior draft revision(s) archived
              </span>
            )}
          </div>
          <p>
            <strong>{t("onb.sec.personal_info", "Personal Information")}:</strong>{" "}
            {[masterPersonal.first_name, masterPersonal.last_name].filter(Boolean).join(" ") || "—"} •{" "}
            {String(masterPersonal.country_code || "—")} → {String(masterPersonal.city || "—")},{" "}
            {String(masterPersonal.country_of_residence || "—")}
          </p>
          <p>
            <strong>{t("onb.sec.academic_interests", "Academic Interests")}:</strong>{" "}
            {String(masterAc.intended_major || "Undecided")} •{" "}
            {String(masterAc.intended_enrollment_term || "—")}
          </p>
          <div className="pt-1">
            <button
              type="button"
              disabled={approving}
              onClick={handleApprove}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <CheckCircle2 className="h-3 w-3" />
              <span>{t("snap.confirm_copy_btn", "Confirm & Copy Master Profile Snapshot")}</span>
            </button>
          </div>
        </div>
      )}

      {notice && (
        <p className="text-[11px] font-semibold text-emerald-800" role="status">
          {notice}
        </p>
      )}
    </div>
  );
}
