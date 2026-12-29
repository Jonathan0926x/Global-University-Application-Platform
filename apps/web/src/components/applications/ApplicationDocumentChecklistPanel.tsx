"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileCheck2,
  FileText,
  Loader2,
  Lock,
  Paperclip,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  ApplicationDocumentChecklistPayload,
  attachVaultDocumentToApplication,
  detachVaultDocumentFromApplication,
  DocumentSummary,
  fetchApplicationDocumentChecklist,
  fetchPaginatedVaultDocuments,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

interface ApplicationDocumentChecklistPanelProps {
  applicationId: string;
  compact?: boolean;
  onChanged?: () => void;
}

export function ApplicationDocumentChecklistPanel({
  applicationId,
  compact = false,
  onChanged,
}: ApplicationDocumentChecklistPanelProps) {
  const { t } = useI18n();
  const [checklist, setChecklist] = useState<ApplicationDocumentChecklistPayload | null>(null);
  const [cleanVaultDocs, setCleanVaultDocs] = useState<DocumentSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(!compact);

  // Attach form state
  const [selectedDocId, setSelectedDocId] = useState("");
  const [selectedReqStatusId, setSelectedReqStatusId] = useState("");
  const [requirementLabel, setRequirementLabel] = useState("");
  const [confirmAttach, setConfirmAttach] = useState(false);
  const [attaching, setAttaching] = useState(false);
  const [detachingId, setDetachingId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const loadData = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    setError(null);
    try {
      const [chk, docsPage] = await Promise.all([
        fetchApplicationDocumentChecklist(applicationId),
        fetchPaginatedVaultDocuments({ scan_status: "scan_clean", page_size: 50 }).catch(() => ({
          items: [],
          total: 0,
          page: 1,
          page_size: 50,
          total_pages: 1,
        })),
      ]);
      setChecklist(chk);
      setCleanVaultDocs(docsPage.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load application document checklist.");
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleAttach = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDocId || !confirmAttach || attaching) return;
    setAttaching(true);
    setFeedback(null);
    try {
      await attachVaultDocumentToApplication(applicationId, {
        document_id: selectedDocId,
        requirement_status_id: selectedReqStatusId || null,
        requirement_label: requirementLabel.trim() || null,
        is_required: true,
        confirm_attachment: true,
      });
      setSelectedDocId("");
      setSelectedReqStatusId("");
      setRequirementLabel("");
      setConfirmAttach(false);
      setFeedback({
        kind: "success",
        text: t("vault.attached_success", "Verified document attached to this application."),
      });
      await loadData();
      onChanged?.();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not attach document.",
      });
    } finally {
      setAttaching(false);
    }
  };

  const handleUpdateToLatestVersion = async (documentId: string, reqStatusId?: string | null, reqLabel?: string | null) => {
    setAttaching(true);
    setFeedback(null);
    try {
      await attachVaultDocumentToApplication(applicationId, {
        document_id: documentId,
        requirement_status_id: reqStatusId || null,
        requirement_label: reqLabel || null,
        is_required: true,
        confirm_attachment: true,
      });
      setFeedback({
        kind: "success",
        text: t("vault.version_updated_notice", "Pinned attachment updated to the latest verified Vault version."),
      });
      await loadData();
      onChanged?.();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not update pinned version.",
      });
    } finally {
      setAttaching(false);
    }
  };

  const handleDetach = async (attachmentId: string) => {
    setDetachingId(attachmentId);
    setFeedback(null);
    try {
      await detachVaultDocumentFromApplication(applicationId, attachmentId);
      await loadData();
      onChanged?.();
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not detach document.",
      });
    } finally {
      setDetachingId(null);
    }
  };

  const stateBadge = (state: string) => {
    switch (state) {
      case "attached":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
            <CheckCircle2 className="h-3 w-3" />
            {t("vault.state_attached", "Attached")}
          </span>
        );
      case "awaiting_scan":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
            <Clock className="h-3 w-3" />
            {t("vault.state_awaiting_scan", "Awaiting Scan")}
          </span>
        );
      case "rejected":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-red-50 border border-red-200 px-2.5 py-0.5 text-[11px] font-bold text-red-800">
            <ShieldAlert className="h-3 w-3" />
            {t("vault.state_rejected", "Rejected")}
          </span>
        );
      case "needs_replacement":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-orange-50 border border-orange-200 px-2.5 py-0.5 text-[11px] font-bold text-orange-800">
            <RefreshCw className="h-3 w-3" />
            {t("vault.state_needs_replacement", "Newer Version Available")}
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 border border-zinc-200 px-2.5 py-0.5 text-[11px] font-bold text-zinc-700">
            {t("vault.state_missing", "Missing")}
          </span>
        );
    }
  };

  if (loading && !checklist) {
    return (
      <div className="rounded-xl border border-zinc-200 bg-zinc-50/60 p-3.5 text-xs text-zinc-500 flex items-center gap-2">
        <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
        <span>{t("vault.loading_app_checklist", "Loading Document Vault checklist...")}</span>
      </div>
    );
  }

  if (error || !checklist) {
    return null;
  }

  return (
    <div
      data-testid={`app-doc-checklist-panel-${applicationId}`}
      className="rounded-xl border border-zinc-200 bg-white p-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <FileCheck2 className="h-4 w-4 text-indigo-600" />
          <h4 className="text-xs font-extrabold uppercase tracking-wider text-zinc-800">
            {t("vault.app_checklist_heading", "Application Document Checklist & Vault Attachments")}
          </h4>
          <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[11px] font-bold text-indigo-800">
            {checklist.attached_documents.length} {t("vault.attached_short", "attached")}
          </span>
          {checklist.missing_count > 0 && (
            <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-bold text-amber-800">
              {checklist.missing_count} {t("vault.missing_short", "missing")}
            </span>
          )}
          {checklist.is_submitted_locked && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-bold text-emerald-900">
              <Lock className="h-3 w-3" />
              {t("vault.snapshot_locked_badge", "Submitted Snapshot Locked")}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/documents"
            className="text-[11px] font-bold text-indigo-700 hover:underline"
          >
            {t("vault.open_vault_link", "Open Document Vault →")}
          </Link>
          {compact && (
            <button
              type="button"
              data-testid={`toggle-doc-checklist-${applicationId}`}
              onClick={() => setExpanded((prev) => !prev)}
              className="rounded-lg border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-[11px] font-semibold text-zinc-700 hover:bg-zinc-100"
            >
              {expanded ? t("common.hide", "Hide") : t("vault.manage_attachments_btn", "Manage Documents")}
            </button>
          )}
        </div>
      </div>

      {expanded && (
        <div className="space-y-3 pt-2 border-t border-zinc-100">
          {/* Honest Coverage Notice when Institution Requirements are Unverified */}
          {checklist.coverage_notice && (
            <div
              data-testid={`doc-coverage-notice-${applicationId}`}
              className="rounded-lg border border-amber-200 bg-amber-50/70 p-2.5 text-[11px] text-amber-950 flex items-start gap-2"
            >
              <AlertTriangle className="h-3.5 w-3.5 text-amber-700 shrink-0 mt-0.5" />
              <span>{checklist.coverage_notice}</span>
            </div>
          )}

          {!checklist.uploads_enabled && checklist.upload_guard_notice && (
            <div
              data-testid={`doc-upload-guard-notice-${applicationId}`}
              className="rounded-lg border border-zinc-200 bg-zinc-50 p-2.5 text-[11px] text-zinc-700 flex items-start gap-2"
            >
              <Lock className="h-3.5 w-3.5 text-zinc-600 shrink-0 mt-0.5" />
              <span>{checklist.upload_guard_notice}</span>
            </div>
          )}

          {feedback && (
            <div
              role="status"
              className={`rounded-lg border p-2.5 text-xs font-medium ${
                feedback.kind === "error"
                  ? "border-red-200 bg-red-50 text-red-900"
                  : "border-emerald-200 bg-emerald-50 text-emerald-900"
              }`}
            >
              {feedback.text}
            </div>
          )}

          {/* Required Document Items */}
          {checklist.required_items.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-[11px] font-bold text-zinc-600">
                {t("vault.required_docs_label", "Required Documents")} ({checklist.required_items.length})
              </div>
              <div className="divide-y divide-zinc-100 rounded-xl border border-zinc-200 bg-zinc-50/50">
                {checklist.required_items.map((item, idx) => (
                  <div
                    key={item.requirement_status_id || item.requirement_id || `${item.category}-${idx}`}
                    className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-semibold text-zinc-900">{item.title}</span>
                      {item.satisfied_by_display_name && (
                        <span className="ml-2 text-[11px] text-emerald-800 font-medium">
                          • {item.satisfied_by_display_name} (v{item.approved_version_number || 1})
                        </span>
                      )}
                      {item.source_url && (
                        <a
                          href={item.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="ml-2 inline-flex items-center gap-0.5 text-[11px] text-indigo-700 hover:underline"
                        >
                          <span>{t("common.source", "Official Source")}</span>
                          <ExternalLink className="h-2.5 w-2.5" />
                        </a>
                      )}
                    </div>
                    {stateBadge(item.checklist_state)}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Optional Document Items */}
          {checklist.optional_items.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-[11px] font-bold text-zinc-600">
                {t("vault.optional_docs_label", "Optional / Supplemental Documents")} ({checklist.optional_items.length})
              </div>
              <div className="divide-y divide-zinc-100 rounded-xl border border-zinc-200 bg-white">
                {checklist.optional_items.map((item, idx) => (
                  <div
                    key={item.requirement_status_id || item.requirement_id || `opt-${idx}`}
                    className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                  >
                    <span className="text-zinc-800">{item.title}</span>
                    {stateBadge(item.checklist_state)}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Attached Vault Documents (Version-Pinned) */}
          {checklist.attached_documents.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-[11px] font-bold text-zinc-600">
                {t("vault.pinned_attachments_label", "Attached Vault Documents (Pinned Version)")}
              </div>
              <div className="space-y-2">
                {checklist.attached_documents.map((att) => (
                  <div
                    key={att.id}
                    data-testid={`attached-vault-doc-${att.document_id}`}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50/40 px-3 py-2 text-xs"
                  >
                    <div className="space-y-0.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
                        <strong className="text-zinc-900">
                          {att.approved_display_name || att.approved_filename}
                        </strong>
                        <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-mono font-bold text-emerald-900">
                          v{att.approved_version_number}
                        </span>
                        <span className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] font-semibold text-zinc-700">
                          {att.document_category.replace(/_/g, " ")}
                        </span>
                        {att.is_locked_on_submit && (
                          <span className="inline-flex items-center gap-1 rounded bg-zinc-900 px-1.5 py-0.5 text-[10px] font-bold text-white">
                            <Lock className="h-2.5 w-2.5" />
                            {t("vault.locked_version_badge", "Immutable Submitted Version")}
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] font-mono text-zinc-500">
                        SHA-256: {att.approved_file_sha256.slice(0, 16)}…
                        {att.requirement_label ? ` • ${att.requirement_label}` : ""}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {att.has_newer_master_version && !checklist.is_submitted_locked && !att.is_locked_on_submit && (
                        <button
                          type="button"
                          onClick={() =>
                            handleUpdateToLatestVersion(
                              att.document_id,
                              att.requirement_status_id,
                              att.requirement_label
                            )
                          }
                          className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-[11px] font-bold text-amber-900 hover:bg-amber-100"
                        >
                          {t("vault.upgrade_to_latest_btn", "Approve Vault v{ver}").replace(
                            "{ver}",
                            String(att.current_master_version_number)
                          )}
                        </button>
                      )}
                      {!checklist.is_submitted_locked && !att.is_locked_on_submit && (
                        <button
                          type="button"
                          disabled={detachingId === att.id}
                          onClick={() => handleDetach(att.id)}
                          aria-label={t("vault.detach_btn", "Detach from application")}
                          className="rounded-lg border border-zinc-200 bg-white p-1.5 text-zinc-500 hover:text-red-700"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Attach Reusable Clean Document Form (Explicit Confirmation Required) */}
          {!checklist.is_submitted_locked && (
            <form
              onSubmit={handleAttach}
              data-testid={`attach-vault-doc-form-${applicationId}`}
              className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 space-y-2.5"
            >
              <div className="text-[11px] font-bold text-zinc-800 flex items-center gap-1.5">
                <Paperclip className="h-3.5 w-3.5 text-indigo-600" />
                <span>{t("vault.attach_reusable_heading", "Attach Verified Document from Your Document Vault")}</span>
              </div>

              {cleanVaultDocs.length === 0 ? (
                <p className="text-xs text-zinc-600">
                  {t(
                    "vault.no_clean_docs_yet",
                    "No verified clean files in your Document Vault yet."
                  )}{" "}
                  <Link href="/documents" className="font-bold text-indigo-700 hover:underline">
                    {t("vault.go_upload_link", "Go to Document Vault →")}
                  </Link>
                </p>
              ) : (
                <>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    <select
                      data-testid={`select-vault-doc-${applicationId}`}
                      value={selectedDocId}
                      onChange={(e) => setSelectedDocId(e.target.value)}
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                    >
                      <option value="">
                        {t("vault.choose_clean_doc", "Select a verified Document Vault file...")}
                      </option>
                      {cleanVaultDocs.map((d) => (
                        <option key={d.id} value={d.id}>
                          {(d.display_name || d.original_filename)} (v{d.current_version_number || 1} •{" "}
                          {d.document_category.replace(/_/g, " ")})
                        </option>
                      ))}
                    </select>

                    <select
                      value={selectedReqStatusId}
                      onChange={(e) => {
                        setSelectedReqStatusId(e.target.value);
                        const match = [...checklist.required_items, ...checklist.optional_items].find(
                          (it) => it.requirement_status_id === e.target.value
                        );
                        if (match) setRequirementLabel(match.title);
                      }}
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                    >
                      <option value="">
                        {t("vault.match_requirement_optional", "Match to checklist item (optional)...")}
                      </option>
                      {[...checklist.required_items, ...checklist.optional_items]
                        .filter((it) => it.requirement_status_id)
                        .map((it) => (
                          <option key={it.requirement_status_id!} value={it.requirement_status_id!}>
                            {it.title}
                          </option>
                        ))}
                    </select>
                  </div>

                  <label className="flex items-start gap-2 text-xs text-zinc-700 cursor-pointer">
                    <input
                      type="checkbox"
                      data-testid={`confirm-attach-checkbox-${applicationId}`}
                      checked={confirmAttach}
                      onChange={(e) => setConfirmAttach(e.target.checked)}
                      className="mt-0.5 rounded border-zinc-300 text-indigo-600"
                    />
                    <span>
                      {t(
                        "vault.confirm_attach_label",
                        "I confirm attaching this verified document version to this university application."
                      )}
                    </span>
                  </label>

                  <div className="flex justify-end">
                    <button
                      type="submit"
                      data-testid={`attach-vault-doc-btn-${applicationId}`}
                      disabled={!selectedDocId || !confirmAttach || attaching}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {attaching ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <FileText className="h-3.5 w-3.5" />
                      )}
                      <span>{t("vault.attach_btn", "Attach to Application")}</span>
                    </button>
                  </div>
                </>
              )}
            </form>
          )}
        </div>
      )}
    </div>
  );
}
