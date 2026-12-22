"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  FileCheck2,
  FileText,
  Link2,
  Lock,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { useI18n } from "@/lib/i18n/context";
import {
  ApplicationWorkspace,
  createDocumentChecklistRecord,
  deleteDocumentChecklistRecord,
  DocumentChecklistRecord,
  DocumentDetail,
  DocumentSummary,
  fetchApplications,
  fetchDocumentChecklistRecords,
  fetchDocumentDetail,
  fetchDocuments,
  linkDocumentRecordToApplication,
  translateDocument,
  updateDocumentChecklistRecord,
  uploadDocument,
} from "@/lib/api-client";

const DOCUMENT_CATEGORIES = [
  { id: "transcripts", labelKey: "doc.cat_transcripts", fallback: "Academic Transcripts" },
  { id: "diplomas", labelKey: "doc.cat_diplomas", fallback: "Secondary / University Diplomas" },
  { id: "test_scores", labelKey: "doc.cat_test_scores", fallback: "Standardized Test Scores" },
  { id: "language_certificates", labelKey: "doc.cat_language", fallback: "Language Proficiency Certificates" },
  { id: "identification", labelKey: "doc.cat_identification", fallback: "Passport / Identification" },
  { id: "essays", labelKey: "doc.cat_essays", fallback: "Statements & Essays" },
  { id: "recommendation_letters", labelKey: "doc.cat_recommendations", fallback: "Recommendation Letters" },
  { id: "financial_documents", labelKey: "doc.cat_financial", fallback: "Financial Support & Bank Statements" },
] as const;

export default function DocumentVaultPage() {
  const { t } = useI18n();
  const [activeTab, setActiveTab] = useState<"checklist" | "vault">("checklist");

  // Stage 9 Document Metadata Checklist state
  const [records, setRecords] = useState<DocumentChecklistRecord[]>([]);
  const [uploadsEnabled, setUploadsEnabled] = useState(false);
  const [uploadGuardNotice, setUploadGuardNotice] = useState<string | null>(null);
  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
  const [loadingChecklist, setLoadingChecklist] = useState(true);

  const [newCategory, setNewCategory] = useState<string>("transcripts");
  const [newTitle, setNewTitle] = useState("");
  const [newIssuer, setNewIssuer] = useState("");
  const [newLanguage, setNewLanguage] = useState("fr");
  const [needsTranslation, setNeedsTranslation] = useState(false);
  const [needsEvaluation, setNeedsEvaluation] = useState(false);
  const [newStatus, setNewStatus] = useState("in_progress");
  const [selectedAppIds, setSelectedAppIds] = useState<string[]>([]);
  const [savingRecord, setSavingRecord] = useState(false);
  const [linkTargetByDoc, setLinkTargetByDoc] = useState<Record<string, string>>({});

  // Vault state
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [uploading, setUploading] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState<DocumentDetail | null>(null);
  const [compareModalOpen, setCompareModalOpen] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [targetLang, setTargetLang] = useState("en-US");
  const [banner, setBanner] = useState<{ type: "info" | "warning" | "error"; text: string } | null>(null);

  const loadAll = useCallback(async () => {
    setLoadingChecklist(true);
    try {
      const [recRes, appList, vaultDocs] = await Promise.all([
        fetchDocumentChecklistRecords(),
        fetchApplications().catch(() => []),
        fetchDocuments().catch(() => []),
      ]);
      setRecords(recRes.items || []);
      setUploadsEnabled(Boolean(recRes.uploads_enabled));
      setUploadGuardNotice(recRes.upload_guard_notice || null);
      setApplications(appList);
      setDocuments(vaultDocs);
    } finally {
      setLoadingChecklist(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateRecord = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setSavingRecord(true);
    setBanner(null);
    try {
      const created = await createDocumentChecklistRecord({
        document_category: newCategory,
        title: newTitle.trim(),
        issuing_institution: newIssuer.trim() || undefined,
        document_language: newLanguage || undefined,
        needs_certified_translation: needsTranslation,
        needs_credential_evaluation: needsEvaluation,
        readiness_status: newStatus,
        link_application_ids: selectedAppIds,
      });
      setRecords((prev) => [created, ...prev]);
      setNewTitle("");
      setNewIssuer("");
      setNeedsTranslation(false);
      setNeedsEvaluation(false);
      setSelectedAppIds([]);
      setBanner({
        type: "info",
        text: t("doc.saved_notice", "Document checklist item saved and linked to your selected applications."),
      });
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : t("auth.sign_in_required", "Please sign in to save documents."),
      });
    } finally {
      setSavingRecord(false);
    }
  };

  const handleLinkApplication = async (docId: string) => {
    const appId = linkTargetByDoc[docId];
    if (!appId) return;
    try {
      await linkDocumentRecordToApplication({
        document_record_id: docId,
        application_id: appId,
        portal_submission_status: "planned",
      });
      await loadAll();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to link document to application",
      });
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setBanner(null);
    try {
      const newDoc = await uploadDocument(file, "transcript");
      setSelectedDoc(newDoc);
      setCompareModalOpen(true);
      await loadAll();
    } catch (err) {
      setBanner({
        type: "warning",
        text:
          err instanceof Error
            ? err.message
            : t(
                "doc.upload_disabled_banner",
                "Binary file uploads are currently disabled until private encrypted storage and malware scanning are active."
              ),
      });
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleViewComparison = async (docId: string) => {
    try {
      const detail = await fetchDocumentDetail(docId);
      setSelectedDoc(detail);
      setCompareModalOpen(true);
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to load document details",
      });
    }
  };

  const handleRetranslate = async () => {
    if (!selectedDoc) return;
    setTranslating(true);
    try {
      await translateDocument(selectedDoc.id, targetLang);
      const updated = await fetchDocumentDetail(selectedDoc.id);
      setSelectedDoc(updated);
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Translation failed",
      });
    } finally {
      setTranslating(false);
    }
  };

  const categoryLabel = (cat: string) => {
    const found = DOCUMENT_CATEGORIES.find((c) => c.id === cat);
    return found ? t(found.labelKey, found.fallback) : cat.replace(/_/g, " ");
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-zinc-200 pb-6">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-[11px] font-bold text-indigo-800">
            <Lock className="w-3.5 h-3.5" />
            {t("doc.eyebrow", "Stage 9 — Application Document Checklist & Secure Vault")}
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900 mt-2">
            {t("doc.title", "Application Documents & Credential Readiness")}
          </h1>
          <p className="text-sm text-zinc-600 mt-1 max-w-3xl">
            {t(
              "doc.subtitle",
              "Track transcripts, diplomas, language certificates, passports, and financial proofs across multiple university applications from one checklist."
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Link
            href="/applications"
            className="rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
          >
            {t("nav.applications", "Applications Workspace")}
          </Link>
          <Link
            href="/credentials"
            className="rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-50"
          >
            {t("nav.credentials", "Credential Equivalency")}
          </Link>
        </div>
      </div>

      {/* Fail-Closed Upload Security Notice */}
      {!uploadsEnabled && (
        <div
          data-testid="upload-guard-banner"
          className="rounded-2xl border border-amber-200 bg-amber-50/80 p-4 text-xs text-amber-950 flex items-start gap-3"
        >
          <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-bold">
              {t("doc.fail_closed_title", "Fail-Closed Document Upload Protection Active")}
            </p>
            <p className="text-amber-900 leading-relaxed">
              {uploadGuardNotice ||
                t(
                  "doc.fail_closed_body",
                  "Direct binary file uploads remain disabled until private encrypted object storage and ClamAV malware scanning are active in production. Use the Application Document Checklist below to organize your documents, translation needs, and multi-university requirements safely."
                )}
            </p>
          </div>
        </div>
      )}

      {banner && (
        <div
          role="status"
          className={`rounded-xl border p-3.5 text-xs font-medium flex items-center justify-between gap-3 ${
            banner.type === "error"
              ? "bg-red-50 border-red-200 text-red-900"
              : banner.type === "warning"
                ? "bg-amber-50 border-amber-200 text-amber-900"
                : "bg-emerald-50 border-emerald-200 text-emerald-900"
          }`}
        >
          <span>{banner.text}</span>
          <button type="button" onClick={() => setBanner(null)} className="text-[11px] font-bold underline">
            {t("common.dismiss", "Dismiss")}
          </button>
        </div>
      )}

      {/* Tabs */}
      <div className="inline-flex rounded-xl border border-zinc-200 bg-white p-1 shadow-xs">
        <button
          type="button"
          onClick={() => setActiveTab("checklist")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            activeTab === "checklist" ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"
          }`}
        >
          <FileCheck2 className="w-3.5 h-3.5" />
          {t("doc.tab_checklist", "Multi-Application Document Checklist")} ({records.length})
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("vault")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            activeTab === "vault" ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"
          }`}
        >
          <Lock className="w-3.5 h-3.5" />
          {t("doc.tab_vault", "Encrypted Document Vault")} ({documents.length})
        </button>
      </div>

      {/* TAB 1: STAGE 9 DOCUMENT METADATA CHECKLIST */}
      {activeTab === "checklist" && (
        <div className="space-y-6">
          <form
            onSubmit={handleCreateRecord}
            className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-4"
          >
            <h2 className="text-sm font-extrabold text-zinc-900">
              {t("doc.add_heading", "Add Reusable Document Record")}
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                  {t("doc.category_label", "Document Category")}
                </label>
                <select
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                >
                  {DOCUMENT_CATEGORIES.map((c) => (
                    <option key={c.id} value={c.id}>
                      {t(c.labelKey, c.fallback)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                  {t("doc.title_label", "Document Title")} *
                </label>
                <input
                  type="text"
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder={t("doc.title_placeholder", "e.g. Relevé de notes Baccalauréat NS4, IELTS Academic...")}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                  {t("doc.issuer_label", "Issuing School / Ministry / Agency")}
                </label>
                <input
                  type="text"
                  value={newIssuer}
                  onChange={(e) => setNewIssuer(e.target.value)}
                  placeholder="MENFP, Collège Canado-Haïtien, ETS..."
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("doc.language_label", "Doc Language")}
                  </label>
                  <select
                    value={newLanguage}
                    onChange={(e) => setNewLanguage(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-2 text-xs text-zinc-900"
                  >
                    <option value="fr">Français</option>
                    <option value="ht">Kreyòl</option>
                    <option value="en">English</option>
                    <option value="es">Español</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("dash.status_label", "Status")}
                  </label>
                  <select
                    value={newStatus}
                    onChange={(e) => setNewStatus(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-2 text-xs text-zinc-900"
                  >
                    <option value="not_started">{t("doc.status_not_started", "Not Started")}</option>
                    <option value="in_progress">{t("doc.status_in_progress", "Requesting / In Progress")}</option>
                    <option value="ready_for_portal">{t("doc.status_ready", "Ready for Official Portal")}</option>
                  </select>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-zinc-700">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={needsTranslation}
                  onChange={(e) => setNeedsTranslation(e.target.checked)}
                />
                {t("doc.needs_translation", "Requires certified translation for target university")}
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={needsEvaluation}
                  onChange={(e) => setNeedsEvaluation(e.target.checked)}
                />
                {t("doc.needs_evaluation", "Requires credential evaluation (WES / NACES / ENIC-NARIC)")}
              </label>
            </div>

            {applications.length > 0 && (
              <div className="border-t border-zinc-100 pt-3">
                <div className="text-[11px] font-bold text-zinc-600 mb-2">
                  {t("doc.link_apps_label", "Reuse Across Selected University Applications:")}
                </div>
                <div className="flex flex-wrap gap-2">
                  {applications.map((app) => {
                    const checked = selectedAppIds.includes(app.id);
                    return (
                      <label
                        key={app.id}
                        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium cursor-pointer ${
                          checked
                            ? "border-indigo-600 bg-indigo-50 text-indigo-900"
                            : "border-zinc-200 bg-zinc-50 text-zinc-700"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) =>
                            setSelectedAppIds((prev) =>
                              e.target.checked ? [...prev, app.id] : prev.filter((id) => id !== app.id)
                            )
                          }
                          className="sr-only"
                        />
                        <span>{app.institution?.official_name || "University"}</span>
                      </label>
                    );
                  })}
                </div>
              </div>
            )}

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={savingRecord || !newTitle.trim()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
              >
                <Plus className="w-4 h-4" />
                {savingRecord ? t("common.saving", "Saving...") : t("doc.save_btn", "Add to Document Checklist")}
              </button>
            </div>
          </form>

          {/* Checklist Records */}
          {loadingChecklist ? (
            <div className="rounded-2xl border border-zinc-200 bg-white p-10 text-center text-sm text-zinc-500">
              {t("dash.loading", "Loading your document checklist...")}
            </div>
          ) : records.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center">
              <FileText className="w-8 h-8 text-zinc-400 mx-auto mb-2" />
              <p className="text-sm font-bold text-zinc-900">
                {t("doc.empty_checklist_title", "No document checklist items recorded yet")}
              </p>
              <p className="text-xs text-zinc-500 mt-1 max-w-lg mx-auto">
                {t(
                  "doc.empty_checklist_desc",
                  "Add your transcripts, diplomas, language test results, passport, and financial certificates once and link them across every university application."
                )}
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {records.map((rec) => (
                <div
                  key={rec.id}
                  className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs flex flex-col justify-between gap-4"
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="inline-flex items-center rounded-md bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-bold uppercase text-indigo-800">
                          {categoryLabel(rec.document_category)}
                        </span>
                        <h3 className="text-sm font-extrabold text-zinc-900 mt-1.5">{rec.title}</h3>
                        {rec.issuing_institution && (
                          <p className="text-xs text-zinc-500">{rec.issuing_institution}</p>
                        )}
                      </div>

                      <div className="flex items-center gap-1.5">
                        <select
                          aria-label={rec.title}
                          value={rec.readiness_status}
                          onChange={async (e) => {
                            const updated = await updateDocumentChecklistRecord(rec.id, {
                              readiness_status: e.target.value,
                            });
                            setRecords((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
                          }}
                          className="rounded-lg border border-zinc-300 bg-white px-2 py-1 text-[11px] font-semibold text-zinc-800"
                        >
                          <option value="not_started">{t("doc.status_not_started", "Not Started")}</option>
                          <option value="in_progress">{t("doc.status_in_progress", "In Progress")}</option>
                          <option value="ready_for_portal">{t("doc.status_ready", "Ready for Portal")}</option>
                        </select>
                        <button
                          type="button"
                          onClick={async () => {
                            await deleteDocumentChecklistRecord(rec.id);
                            setRecords((prev) => prev.filter((r) => r.id !== rec.id));
                          }}
                          className="rounded-lg border border-zinc-200 p-1.5 text-zinc-500 hover:text-red-700"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-1.5 text-[11px]">
                      {rec.document_language && (
                        <span className="rounded-full bg-zinc-100 px-2 py-0.5 font-medium text-zinc-700">
                          {t("doc.language_label", "Lang")}: {rec.document_language.toUpperCase()}
                        </span>
                      )}
                      {rec.needs_certified_translation && (
                        <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 font-semibold text-amber-800">
                          {t("doc.badge_translation", "Certified Translation Needed")}
                        </span>
                      )}
                      {rec.needs_credential_evaluation && (
                        <span className="rounded-full bg-sky-50 border border-sky-200 px-2 py-0.5 font-semibold text-sky-800">
                          {t("doc.badge_eval", "Credential Evaluation Needed")}
                        </span>
                      )}
                    </div>

                    {/* Linked Applications */}
                    <div className="pt-2 border-t border-zinc-100 space-y-2">
                      <div className="text-[11px] font-bold text-zinc-500">
                        {t("doc.satisfying_apps", "Linked University Applications")} ({rec.linked_applications.length})
                      </div>
                      {rec.linked_applications.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {rec.linked_applications.map((lnk) => (
                            <span
                              key={lnk.link_id}
                              className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800"
                            >
                              <CheckCircle2 className="w-3 h-3" />
                              {lnk.institution_name}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <p className="text-[11px] text-zinc-400">
                          {t("doc.no_linked_apps", "Not linked to a specific university workspace yet.")}
                        </p>
                      )}

                      {applications.length > 0 && (
                        <div className="flex items-center gap-2 pt-1">
                          <select
                            value={linkTargetByDoc[rec.id] || ""}
                            onChange={(e) =>
                              setLinkTargetByDoc((prev) => ({ ...prev, [rec.id]: e.target.value }))
                            }
                            className="flex-1 rounded-lg border border-zinc-300 bg-white px-2.5 py-1 text-xs text-zinc-800"
                          >
                            <option value="">{t("doc.select_app_to_link", "Link to another application...")}</option>
                            {applications.map((app) => (
                              <option key={app.id} value={app.id}>
                                {app.institution?.official_name || app.institution_id}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            disabled={!linkTargetByDoc[rec.id]}
                            onClick={() => handleLinkApplication(rec.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-zinc-300 bg-zinc-50 px-2.5 py-1 text-xs font-bold text-zinc-800 hover:bg-zinc-100 disabled:opacity-40"
                          >
                            <Link2 className="w-3 h-3" />
                            {t("doc.link_btn", "Link")}
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: ENCRYPTED DOCUMENT VAULT */}
      {activeTab === "vault" && (
        <div className="space-y-6">
          <div className="rounded-2xl border border-blue-200 bg-blue-50/50 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div className="space-y-1 text-xs">
                <h3 className="font-bold text-zinc-900">
                  {t("doc.vault_standard_title", "Original Document Preservation & Private Isolation Standard")}
                </h3>
                <p className="text-zinc-600 leading-relaxed max-w-3xl">
                  {t(
                    "doc.vault_standard_body",
                    "Every uploaded file is isolated strictly to your student profile, hashed with SHA-256, scanned fail-closed for malware, and never altered by planning translations."
                  )}
                </p>
              </div>
            </div>

            {uploadsEnabled ? (
              <label className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold flex items-center gap-2 cursor-pointer shrink-0">
                <Upload className="w-4 h-4" />
                <span>{uploading ? t("common.saving", "Uploading...") : t("doc.upload_btn", "Upload Document")}</span>
                <input
                  type="file"
                  onChange={handleFileUpload}
                  disabled={uploading}
                  className="sr-only"
                  accept=".pdf,.docx,.txt,.jpg,.jpeg,.png,.csv,.xlsx"
                />
              </label>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-100/70 px-3.5 py-2 text-xs font-bold text-amber-950 shrink-0">
                <Lock className="w-3.5 h-3.5" />
                {t("doc.uploads_locked_badge", "Uploads Disabled (Fail-Closed)")}
              </span>
            )}
          </div>

          {documents.length > 0 ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  className="bg-white border border-zinc-200 rounded-2xl p-5 shadow-xs flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-start justify-between gap-3">
                      <div className="w-10 h-10 rounded-xl bg-zinc-100 flex items-center justify-center text-zinc-700 font-bold uppercase text-xs shrink-0">
                        {doc.file_type}
                      </div>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1">
                        <ShieldCheck className="w-3 h-3" /> SHA-256
                      </span>
                    </div>

                    <div className="mt-3">
                      <h3 className="text-sm font-bold text-zinc-900 truncate" title={doc.original_filename}>
                        {doc.original_filename}
                      </h3>
                      <p className="text-xs text-zinc-500 mt-0.5">
                        {(doc.file_size_bytes / 1024).toFixed(1)} KB • {doc.detected_language}
                      </p>
                    </div>

                    <div className="mt-3 p-2 rounded-lg bg-zinc-50 border border-zinc-100">
                      <div className="text-[10px] text-zinc-400 uppercase font-semibold">SHA-256</div>
                      <div className="text-[10px] font-mono text-zinc-600 truncate mt-0.5">{doc.file_sha256}</div>
                    </div>
                  </div>

                  <div className="mt-4 pt-3 border-t border-zinc-100 flex items-center justify-between">
                    <span className="text-[11px] text-zinc-400">
                      {new Date(doc.uploaded_at).toISOString().slice(0, 10)}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleViewComparison(doc.id)}
                      className="text-xs font-bold text-indigo-600 hover:underline flex items-center gap-1"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      {t("doc.compare_btn", "Inspect & Translate")}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="p-10 text-center bg-white border border-zinc-200 rounded-2xl">
              <FileText className="w-10 h-10 text-zinc-300 mx-auto mb-2" />
              <h3 className="text-sm font-bold text-zinc-900">
                {t("doc.empty_vault_title", "No binary files stored in your vault")}
              </h3>
              <p className="text-xs text-zinc-500 mt-1 max-w-md mx-auto">
                {t(
                  "doc.empty_vault_desc",
                  "Use the Multi-Application Document Checklist tab to prepare and link all required transcripts, diplomas, and certificates across your applications."
                )}
              </p>
            </div>
          )}
        </div>
      )}

      {/* Side-by-Side Translation Modal */}
      {compareModalOpen && selectedDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <div className="bg-white border border-zinc-200 rounded-2xl w-full max-w-5xl max-h-[90vh] flex flex-col shadow-2xl overflow-hidden">
            <div className="p-5 border-b border-zinc-200 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-zinc-900">{selectedDoc.original_filename}</h3>
                <p className="text-xs text-zinc-500 font-mono">SHA-256: {selectedDoc.file_sha256}</p>
              </div>
              <button
                type="button"
                onClick={() => setCompareModalOpen(false)}
                className="p-2 rounded-lg text-zinc-500 hover:bg-zinc-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-3 bg-amber-50 border-b border-amber-200 text-xs text-amber-900 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" />
                <span>
                  {t(
                    "doc.non_certified_disclaimer",
                    "Planning translation only — official enrollment may require a certified translation or credential evaluation."
                  )}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <select
                  value={targetLang}
                  onChange={(e) => setTargetLang(e.target.value)}
                  className="text-xs px-2 py-1 rounded border border-amber-300 bg-white"
                >
                  <option value="en-US">English</option>
                  <option value="fr-FR">Français</option>
                  <option value="ht-HT">Kreyòl Ayisyen</option>
                </select>
                <button
                  type="button"
                  onClick={handleRetranslate}
                  disabled={translating}
                  className="px-2.5 py-1 rounded bg-indigo-600 text-white text-xs font-semibold flex items-center gap-1"
                >
                  <RefreshCw className={`w-3 h-3 ${translating ? "animate-spin" : ""}`} />
                  {t("doc.translate_btn", "Translate")}
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-zinc-200 p-6 gap-6">
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase text-zinc-500">Original Extracted Text</h4>
                <pre className="p-3 rounded-xl bg-zinc-900 text-zinc-100 text-xs font-mono overflow-x-auto whitespace-pre-wrap max-h-80">
                  {selectedDoc.extraction?.extracted_text || "—"}
                </pre>
              </div>
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase text-indigo-700 flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4" /> Planning Translation
                </h4>
                <pre className="p-3 rounded-xl bg-zinc-50 border border-zinc-200 text-zinc-800 text-xs font-mono overflow-x-auto whitespace-pre-wrap max-h-80">
                  {selectedDoc.translations[0]?.translated_text || "—"}
                </pre>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
