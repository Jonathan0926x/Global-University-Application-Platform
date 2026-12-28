"use client";

import React from "react";
import { AlertCircle, CheckCircle2, Cloud, Loader2, RefreshCw, RotateCcw } from "lucide-react";
import { AutosaveSnapshotState } from "@/lib/onboarding-engine";
import { useI18n } from "@/lib/i18n/context";

interface AutosaveIndicatorProps {
  state: AutosaveSnapshotState;
  onRetry: () => void;
  onReloadLatest?: () => void;
}

export function AutosaveIndicator({
  state,
  onRetry,
  onReloadLatest,
}: AutosaveIndicatorProps) {
  const { t } = useI18n();

  if (state.status === "saving") {
    return (
      <div
        role="status"
        aria-live="polite"
        data-testid="autosave-indicator-saving"
        className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-800"
      >
        <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
        <span>{t("onb.autosave.saving", "Saving...")}</span>
      </div>
    );
  }

  if (state.status === "error") {
    return (
      <div
        role="alert"
        data-testid="autosave-indicator-error"
        className="inline-flex flex-wrap items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-800"
      >
        <AlertCircle className="h-3.5 w-3.5 shrink-0 text-red-600" />
        <span>{state.errorMessage || t("onb.autosave.failed", "Save failed. Check connection.")}</span>
        <button
          type="button"
          data-testid="autosave-retry-btn"
          onClick={onRetry}
          className="inline-flex items-center gap-1 rounded-md border border-red-300 bg-white px-2 py-0.5 text-[11px] font-bold text-red-800 hover:bg-red-100"
        >
          <RotateCcw className="h-3 w-3" />
          <span>{t("onb.autosave.retry", "Retry")}</span>
        </button>
      </div>
    );
  }

  if (state.status === "conflict") {
    return (
      <div
        role="alert"
        data-testid="autosave-indicator-conflict"
        className="inline-flex flex-wrap items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900"
      >
        <AlertCircle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
        <span>
          {t(
            "onb.autosave.conflict",
            "Newer changes were saved in another tab. Reload to sync latest data."
          )}
        </span>
        {onReloadLatest && (
          <button
            type="button"
            data-testid="autosave-reload-btn"
            onClick={onReloadLatest}
            className="inline-flex items-center gap-1 rounded-md border border-amber-300 bg-white px-2 py-0.5 text-[11px] font-bold text-amber-900 hover:bg-amber-100"
          >
            <RefreshCw className="h-3 w-3" />
            <span>{t("onb.autosave.reload", "Sync Latest")}</span>
          </button>
        )}
      </div>
    );
  }

  if (state.status === "saved") {
    const timeStr = state.lastSavedAt
      ? new Date(state.lastSavedAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      : null;
    return (
      <div
        role="status"
        aria-live="polite"
        data-testid="autosave-indicator-saved"
        className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800"
      >
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
        <span>
          {t("onb.autosave.saved", "Saved")}
          {timeStr ? ` • ${timeStr}` : ""}
        </span>
      </div>
    );
  }

  return (
    <div
      data-testid="autosave-indicator-idle"
      className="inline-flex items-center gap-1.5 rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1 text-xs font-medium text-zinc-600"
    >
      <Cloud className="h-3.5 w-3.5 text-zinc-400" />
      <span>{t("onb.autosave.ready", "Autosave active")}</span>
    </div>
  );
}
