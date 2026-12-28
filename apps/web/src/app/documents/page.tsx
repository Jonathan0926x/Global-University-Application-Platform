"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Download,
  Edit3,
  Eye,
  FileCheck2,
  FileText,
  History,
  Link2,
  Loader2,
  Lock,
  Paperclip,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { useI18n } from "@/lib/i18n/context";
import { auth } from "@/lib/auth";
import {
  ApplicationWorkspace,
  attachVaultDocumentToApplication,
  createDocumentChecklistRecord,
  deleteDocumentChecklistRecord,
  deleteVaultDocument,
  DocumentChecklistRecord,
  DocumentDetail,
  DocumentSummary,
  fetchApplications,
  fetchDocumentChecklistRecords,
  fetchDocumentDetail,
  fetchDocumentScanStatus,
  fetchPaginatedVaultDocuments,
  fetchVaultDocumentBlob,
  fetchVaultStatus,
  linkDocumentRecordToApplication,
  replaceVaultDocumentVersion,
  rescanVaultDocument,
  translateDocument,
  updateDocumentChecklistRecord,
  updateVaultDocumentMetadata,
  uploadVaultDocumentAuthorized,
  VaultCategoryDescriptor,
  VaultStatusResponse,
} from "@/lib/api-client";

const CHECKLIST_CATEGORIES = [
  { id: "transcripts", labelKey: "doc.cat_transcripts", fallback: "Academic Transcripts" },
  { id: "diplomas", labelKey: "doc.cat_diplomas", fallback: "Secondary / University Diplomas" },
  { id: "test_scores", labelKey: "doc.cat_test_scores", fallback: "Standardized Test Scores" },
  { id: "language_certificates", labelKey: "doc.cat_language", fallback: "Language Proficiency Certificates" },
  { id: "identification", labelKey: "doc.cat_identification", fallback: "Passport / Identification" },
  { id: "essays", labelKey: "doc.cat_essays", fallback: "Statements & Essays" },
  { id: "recommendation_letters", labelKey: "doc.cat_recommendations", fallback: "Recommendation Letters" },
  { id: "financial_documents", labelKey: "doc.cat_financial", fallback: "Financial Support & Bank Statements" },
] as const;

const FALLBACK_VAULT_CATEGORIES: VaultCategoryDescriptor[] = [
  { id: "high_school_transcript", group: "academic", label_key: "vault.cat.high_school_transcript", default_label: "High School Transcripts", pathways: ["first_year", "transfer"], is_pathway_priority: true },
  { id: "college_transcript", group: "academic", label_key: "vault.cat.college_transcript", default_label: "College Transcripts", pathways: ["transfer"], is_pathway_priority: true },
  { id: "university_transcript", group: "academic", label_key: "vault.cat.university_transcript", default_label: "University Transcripts", pathways: ["transfer"], is_pathway_priority: true },
  { id: "diploma", group: "academic", label_key: "vault.cat.diploma", default_label: "Diplomas", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "certificate", group: "academic", label_key: "vault.cat.certificate", default_label: "Certificates & Awards", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "course_description", group: "academic", label_key: "vault.cat.course_description", default_label: "Course Descriptions", pathways: ["transfer"], is_pathway_priority: true },
  { id: "course_syllabus", group: "academic", label_key: "vault.cat.course_syllabus", default_label: "Course Syllabi", pathways: ["transfer"], is_pathway_priority: true },
  { id: "academic_progress_report", group: "academic", label_key: "vault.cat.academic_progress_report", default_label: "Academic Progress Reports", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "sat_results", group: "testing", label_key: "vault.cat.sat_results", default_label: "SAT Results", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "act_results", group: "testing", label_key: "vault.cat.act_results", default_label: "ACT Results", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "toefl_results", group: "testing", label_key: "vault.cat.toefl_results", default_label: "TOEFL Results", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "ielts_results", group: "testing", label_key: "vault.cat.ielts_results", default_label: "IELTS Results", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "duolingo_results", group: "testing", label_key: "vault.cat.duolingo_results", default_label: "Duolingo English Test Results", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "other_exam_results", group: "testing", label_key: "vault.cat.other_exam_results", default_label: "Other Examination Results", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "resume", group: "application", label_key: "vault.cat.resume", default_label: "Resume", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "curriculum_vitae", group: "application", label_key: "vault.cat.curriculum_vitae", default_label: "Curriculum Vitae (CV)", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "personal_statement", group: "application", label_key: "vault.cat.personal_statement", default_label: "Personal Statements", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "essay", group: "application", label_key: "vault.cat.essay", default_label: "Application Essays", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "writing_sample", group: "application", label_key: "vault.cat.writing_sample", default_label: "Writing Samples", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "portfolio", group: "application", label_key: "vault.cat.portfolio", default_label: "Portfolios", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "financial_statement", group: "financial", label_key: "vault.cat.financial_statement", default_label: "Financial Statements", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "scholarship_supporting_document", group: "financial", label_key: "vault.cat.scholarship_supporting_document", default_label: "Scholarship Supporting Documents", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "proof_of_funding", group: "financial", label_key: "vault.cat.proof_of_funding", default_label: "Proof of Funding", pathways: ["first_year", "transfer"], is_pathway_priority: false },
  { id: "other_supporting_document", group: "financial", label_key: "vault.cat.other_supporting_document", default_label: "Other University-Requested Supporting Documents", pathways: ["first_year", "transfer"], is_pathway_priority: false },
];

function formatFileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  return `${Math.max(0.1, bytes / 1024).toFixed(1)} KB`;
}

export default function DocumentVaultPage() {
  const { t } = useI18n();
  const [activeTab, setActiveTab] = useState<"vault" | "checklist">("vault");
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [studentPathway, setStudentPathway] = useState<"first_year" | "transfer">("first_year");

  // Vault status & categories
  const [vaultStatus, setVaultStatus] = useState<VaultStatusResponse | null>(null);
  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
  const [banner, setBanner] = useState<{ type: "info" | "warning" | "error"; text: string } | null>(null);

  // Paginated Vault Library state
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [totalDocs, setTotalDocs] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [searchQuery, setSearchQuery] = useState("");
  const [groupFilter, setGroupFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [scanFilter, setScanFilter] = useState("all");
  const [sortBy, setSortBy] = useState<"newest" | "oldest" | "name">("newest");
  const [loadingVault, setLoadingVault] = useState(true);

  // Upload form state
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadDisplayName, setUploadDisplayName] = useState("");
  const [uploadCategory, setUploadCategory] = useState("high_school_transcript");
  const [uploadInstitutionId, setUploadInstitutionId] = useState("");
  const [uploadExpiresAt, setUploadExpiresAt] = useState("");
  const [preventDuplicate, setPreventDuplicate] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  // Preview / Inspection / Version History Modal state
  const [selectedDoc, setSelectedDoc] = useState<DocumentDetail | null>(null);
  const [inspectModalOpen, setInspectModalOpen] = useState(false);
  const [inspectTab, setInspectTab] = useState<"preview" | "versions" | "translation">("preview");
  const [previewObjectUrl, setPreviewObjectUrl] = useState<string | null>(null);
  const [previewTextContent, setPreviewTextContent] = useState<string | null>(null);
  const [previewContentType, setPreviewContentType] = useState<string>("");
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [targetLang, setTargetLang] = useState("en-US");

  // Rename Modal state
  const [renameTarget, setRenameTarget] = useState<DocumentSummary | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [renameCategory, setRenameCategory] = useState("");
  const [renameExpiresAt, setRenameExpiresAt] = useState("");
  const [savingRename, setSavingRename] = useState(false);

  // Replace Version Modal state
  const [replaceTarget, setReplaceTarget] = useState<DocumentSummary | null>(null);
  const [replaceFile, setReplaceFile] = useState<File | null>(null);
  const [replaceNotes, setReplaceNotes] = useState("");
  const [savingReplace, setSavingReplace] = useState(false);

  // Attach to Application Modal state
  const [attachTarget, setAttachTarget] = useState<DocumentSummary | null>(null);
  const [attachAppId, setAttachAppId] = useState("");
  const [attachLabel, setAttachLabel] = useState("");
  const [attachConfirmed, setAttachConfirmed] = useState(false);
  const [savingAttach, setSavingAttach] = useState(false);

  // Stage 9 Planning Metadata Checklist state
  const [records, setRecords] = useState<DocumentChecklistRecord[]>([]);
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

  useEffect(() => {
    const sess = auth.getSession();
    setIsAuthenticated(Boolean(sess.isAuthenticated && auth.getAuthHeader().Authorization));
    if (sess.user?.applicantType === "transfer") {
      setStudentPathway("transfer");
      setUploadCategory("college_transcript");
    } else {
      setStudentPathway("first_year");
      setUploadCategory("high_school_transcript");
    }
  }, []);

  const vaultCategories = useMemo(
    () => (vaultStatus?.categories && vaultStatus.categories.length > 0 ? vaultStatus.categories : FALLBACK_VAULT_CATEGORIES),
    [vaultStatus]
  );

  const loadVaultLibrary = useCallback(async () => {
    setLoadingVault(true);
    try {
      const [statusRes, libRes, appList] = await Promise.all([
        fetchVaultStatus().catch(() => null),
        fetchPaginatedVaultDocuments({
          q: searchQuery.trim() || undefined,
          category: categoryFilter !== "all" ? categoryFilter : undefined,
          category_group: groupFilter !== "all" ? groupFilter : undefined,
          scan_status: scanFilter !== "all" ? scanFilter : undefined,
          sort: sortBy,
          page,
          page_size: 12,
        }).catch(() => ({ items: [], total: 0, page: 1, page_size: 12, total_pages: 1 })),
        fetchApplications().catch(() => []),
      ]);
      if (statusRes) {
        setVaultStatus(statusRes);
        if (statusRes.applicant_pathway === "transfer" || statusRes.applicant_pathway === "first_year") {
          setStudentPathway(statusRes.applicant_pathway);
        }
      }
      setDocuments(libRes.items || []);
      setTotalDocs(libRes.total || 0);
      setTotalPages(libRes.total_pages || 1);
      setApplications(appList);
    } finally {
      setLoadingVault(false);
    }
  }, [categoryFilter, groupFilter, page, scanFilter, searchQuery, sortBy]);

  const loadChecklistRecords = useCallback(async () => {
    setLoadingChecklist(true);
    try {
      const recRes = await fetchDocumentChecklistRecords().catch(() => ({
        items: [],
        uploads_enabled: false,
        upload_guard_notice: null,
      }));
      setRecords(recRes.items || []);
    } finally {
      setLoadingChecklist(false);
    }
  }, []);

  useEffect(() => {
    loadVaultLibrary();
    loadChecklistRecords();
  }, [loadVaultLibrary, loadChecklistRecords]);

  // Cleanup any blob object URL on modal close / unmount
  useEffect(() => {
    return () => {
      if (previewObjectUrl) {
        URL.revokeObjectURL(previewObjectUrl);
      }
    };
  }, [previewObjectUrl]);

  // Auto-poll any `pending_scan` documents while visible
  useEffect(() => {
    const pendingDocs = documents.filter((d) => d.scan_status === "pending_scan");
    if (pendingDocs.length === 0) return;
    const timer = setTimeout(async () => {
      await Promise.allSettled(pendingDocs.map((d) => fetchDocumentScanStatus(d.id)));
      loadVaultLibrary();
    }, 4000);
    return () => clearTimeout(timer);
  }, [documents, loadVaultLibrary]);

  const uploadsEnabled = Boolean(vaultStatus?.uploads_enabled);
  const maxUploadMb = Math.round(((vaultStatus?.max_upload_size_bytes || 10 * 1024 * 1024) / (1024 * 1024)) * 10) / 10;

  const vaultCategoryLabel = useCallback(
    (catId: string) => {
      const found = vaultCategories.find((c) => c.id === catId);
      if (found) return t(found.label_key, found.default_label);
      return catId.replace(/_/g, " ");
    },
    [t, vaultCategories]
  );

  const handleAuthorizedUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile || uploading) return;
    setBanner(null);

    const maxBytes = vaultStatus?.max_upload_size_bytes || 10 * 1024 * 1024;
    if (uploadFile.size > maxBytes) {
      setBanner({
        type: "error",
        text: t("vault.err_file_too_large", "File exceeds the maximum allowed size ({max} MB).").replace(
          "{max}",
          String(maxUploadMb)
        ),
      });
      return;
    }

    setUploading(true);
    setUploadProgress(5);
    try {
      const detail = await uploadVaultDocumentAuthorized({
        file: uploadFile,
        document_category: uploadCategory,
        display_name: uploadDisplayName.trim() || uploadFile.name,
        institution_id: uploadInstitutionId || null,
        expires_at: uploadExpiresAt || null,
        prevent_duplicate: preventDuplicate,
        onProgress: (pct) => setUploadProgress(pct),
      });
      setUploadFile(null);
      setUploadDisplayName("");
      setUploadInstitutionId("");
      setUploadExpiresAt("");
      if (detail.scan_status === "quarantined" || detail.scan_status === "scan_infected") {
        setBanner({
          type: "error",
          text: t(
            "vault.quarantined_notice",
            "Security alert: this file failed malware inspection and was quarantined. It cannot be previewed, downloaded, or attached to applications."
          ),
        });
      } else if (detail.scan_status === "scan_failed") {
        setBanner({
          type: "warning",
          text: t(
            "vault.scan_failed_notice",
            "Upload stored privately, but the malware scanner did not complete. Retry the security scan before attaching to applications."
          ),
        });
      } else {
        setBanner({
          type: "info",
          text: t(
            "vault.upload_clean_success",
            "Document uploaded, verified clean by security scan, and ready to reuse across your applications."
          ),
        });
      }
      await loadVaultLibrary();
    } catch (err) {
      setBanner({
        type: "error",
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
      setUploadProgress(0);
    }
  };

  const openInspectModal = async (docId: string, initialTab: "preview" | "versions" | "translation" = "preview") => {
    setBanner(null);
    if (previewObjectUrl) {
      URL.revokeObjectURL(previewObjectUrl);
      setPreviewObjectUrl(null);
    }
    setPreviewTextContent(null);
    setInspectTab(initialTab);
    try {
      const detail = await fetchDocumentDetail(docId);
      setSelectedDoc(detail);
      setInspectModalOpen(true);

      if (detail.scan_status === "scan_clean") {
        setLoadingPreview(true);
        try {
          const { blob, contentType } = await fetchVaultDocumentBlob(docId, { disposition: "inline" });
          setPreviewContentType(contentType);
          if (contentType.startsWith("text/") || detail.file_type === "txt" || detail.file_type === "md" || detail.file_type === "csv") {
            const txt = await blob.text();
            setPreviewTextContent(txt);
          } else {
            const objUrl = URL.createObjectURL(blob);
            setPreviewObjectUrl(objUrl);
          }
        } catch {
          // Non-previewable file types still show metadata, versions, and download action
        } finally {
          setLoadingPreview(false);
        }
      }
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Could not load document details.",
      });
    }
  };

  const handleDownloadPrivateFile = async (doc: DocumentSummary, versionNumber?: number) => {
    setBanner(null);
    try {
      const { blob } = await fetchVaultDocumentBlob(doc.id, {
        version_number: versionNumber,
        disposition: "attachment",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = doc.original_filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Private download failed.",
      });
    }
  };

  const handleRescan = async (docId: string) => {
    setBanner(null);
    try {
      const refreshed = await rescanVaultDocument(docId);
      setBanner({
        type: refreshed.scan_status === "scan_clean" ? "info" : "warning",
        text:
          refreshed.scan_status === "scan_clean"
            ? t("vault.rescan_clean_notice", "Security scan completed cleanly. Document is now usable in applications.")
            : `${t("vault.scan_status_prefix", "Scan status")}: ${refreshed.scan_status}`,
      });
      await loadVaultLibrary();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Could not retry security scan.",
      });
    }
  };

  const handleSaveRename = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!renameTarget || !renameValue.trim() || savingRename) return;
    setSavingRename(true);
    try {
      await updateVaultDocumentMetadata(renameTarget.id, {
        display_name: renameValue.trim(),
        document_category: renameCategory || undefined,
        expires_at: renameExpiresAt || null,
      });
      setRenameTarget(null);
      setBanner({ type: "info", text: t("vault.renamed_notice", "Document metadata updated.") });
      await loadVaultLibrary();
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Could not rename document." });
    } finally {
      setSavingRename(false);
    }
  };

  const handleSaveReplace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replaceTarget || !replaceFile || savingReplace) return;
    setSavingReplace(true);
    try {
      const updated = await replaceVaultDocumentVersion(replaceTarget.id, replaceFile, replaceNotes);
      setReplaceTarget(null);
      setReplaceFile(null);
      setReplaceNotes("");
      setBanner({
        type: "info",
        text: t(
          "vault.replaced_notice",
          "Uploaded version v{ver}. Previously submitted applications remain locked to their original approved version."
        ).replace("{ver}", String(updated.current_version_number || 2)),
      });
      await loadVaultLibrary();
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Could not replace document." });
    } finally {
      setSavingReplace(false);
    }
  };

  const handleSaveAttach = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!attachTarget || !attachAppId || !attachConfirmed || savingAttach) return;
    setSavingAttach(true);
    try {
      await attachVaultDocumentToApplication(attachAppId, {
        document_id: attachTarget.id,
        requirement_label: attachLabel.trim() || null,
        is_required: true,
        confirm_attachment: true,
      });
      setAttachTarget(null);
      setAttachAppId("");
      setAttachLabel("");
      setAttachConfirmed(false);
      setBanner({
        type: "info",
        text: t("vault.attached_success", "Verified document attached to your selected university application."),
      });
      await loadVaultLibrary();
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Could not attach document." });
    } finally {
      setSavingAttach(false);
    }
  };

  const handleDeleteVaultDoc = async (doc: DocumentSummary) => {
    setBanner(null);
    try {
      const res = await deleteVaultDocument(doc.id);
      setBanner({ type: "info", text: res.message });
      await loadVaultLibrary();
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Could not delete document." });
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
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Translation failed." });
    } finally {
      setTranslating(false);
    }
  };

  // Stage 9 checklist handlers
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
      await loadChecklistRecords();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to link document to application",
      });
    }
  };

  const scanStatusBadge = (doc: DocumentSummary) => {
    const st = doc.scan_status || "uploaded";
    if (st === "scan_clean") {
      return (
        <span
          data-testid={`doc-scan-badge-${doc.id}`}
          className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold text-emerald-800"
        >
          <ShieldCheck className="w-3 h-3" />
          {t("vault.scan_clean", "Verified Clean")}
        </span>
      );
    }
    if (st === "quarantined" || st === "scan_infected") {
      return (
        <span
          data-testid={`doc-scan-badge-${doc.id}`}
          className="inline-flex items-center gap-1 rounded-full bg-red-50 border border-red-200 px-2.5 py-0.5 text-[10px] font-bold text-red-800"
        >
          <ShieldAlert className="w-3 h-3" />
          {t("vault.scan_quarantined", "Quarantined / Rejected")}
        </span>
      );
    }
    if (st === "scan_failed") {
      return (
        <span
          data-testid={`doc-scan-badge-${doc.id}`}
          className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[10px] font-bold text-amber-900"
        >
          <AlertTriangle className="w-3 h-3" />
          {t("vault.scan_failed", "Scan Failed — Retry Needed")}
        </span>
      );
    }
    return (
      <span
        data-testid={`doc-scan-badge-${doc.id}`}
        className="inline-flex items-center gap-1 rounded-full bg-sky-50 border border-sky-200 px-2.5 py-0.5 text-[10px] font-bold text-sky-800"
      >
        <Clock className="w-3 h-3" />
        {t("vault.scan_pending", "Pending Security Scan")}
      </span>
    );
  };

  const dashboardHref = studentPathway === "transfer" ? "/transfer" : "/first-year";

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-zinc-200 pb-6">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-[11px] font-bold text-indigo-800">
            <Lock className="w-3.5 h-3.5" />
            {studentPathway === "transfer"
              ? t("vault.eyebrow_transfer", "Transfer Student OS — Secure Document Vault & Syllabi Library")
              : t("vault.eyebrow_fy", "First-Year Student OS — Secure Document Vault & Transcript Library")}
          </div>
          <h1
            data-testid="document-vault-heading"
            className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900 mt-2"
          >
            {t("vault.title", "UniGlobe Document Vault")}
          </h1>
          <p className="text-sm text-zinc-600 mt-1 max-w-3xl">
            {studentPathway === "transfer"
              ? t(
                  "vault.subtitle_transfer",
                  "Upload, version, preview, and reuse college transcripts, course syllabi, course descriptions, resumes, and financial proofs across your Transfer university applications."
                )
              : t(
                  "vault.subtitle_fy",
                  "Upload, version, preview, and reuse secondary school transcripts, diplomas, SAT/TOEFL/IELTS scores, essays, and financial proofs across your First-Year university applications."
                )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {isAuthenticated && (
            <Link
              href={dashboardHref}
              className="rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
            >
              {studentPathway === "transfer"
                ? t("nav.tr_dashboard", "Transfer Dashboard")
                : t("nav.fy_dashboard", "First-Year Dashboard")}
            </Link>
          )}
          <Link
            href="/recommendations"
            data-testid="vault-to-recommendations-link"
            className="rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-bold text-indigo-800 hover:bg-indigo-100"
          >
            {t("rec.nav_title", "Recommendations")}
          </Link>
          <Link
            href="/applications"
            className="rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
          >
            {t("nav.applications", "Applications Workspace")}
          </Link>
        </div>
      </div>

      {/* Pathway Priority Guidance Strip */}
      <div
        data-testid="vault-pathway-priority-strip"
        className={`rounded-2xl border p-4 text-xs flex flex-wrap items-center justify-between gap-3 ${
          studentPathway === "transfer"
            ? "border-sky-200 bg-sky-50/70 text-sky-950"
            : "border-indigo-200 bg-indigo-50/60 text-indigo-950"
        }`}
      >
        <div>
          <span className="font-extrabold">
            {studentPathway === "transfer"
              ? t("vault.priority_heading_tr", "Transfer Pathway Priority Documents:")
              : t("vault.priority_heading_fy", "First-Year Pathway Priority Documents:")}
          </span>{" "}
          <span>
            {studentPathway === "transfer"
              ? t(
                  "vault.priority_list_tr",
                  "College & University Transcripts, Course Syllabi, Course Descriptions, Resume/CV, Transfer Statements, and Proof of Funding."
                )
              : t(
                  "vault.priority_list_fy",
                  "High School Transcripts, National Exam Diplomas/Certificates, Standardized & English Test Results, Personal Statements, and Proof of Funding."
                )}
          </span>
        </div>
        <span className="rounded-full bg-white/90 border border-zinc-200 px-3 py-1 text-[11px] font-bold text-zinc-800">
          {t("vault.immutable_pin_note", "Submitted applications lock exact approved file versions")}
        </span>
      </div>

      {/* Fail-Closed Upload Security Notice when Private Storage / ClamAV Disabled */}
      {vaultStatus && !vaultStatus.uploads_enabled && (
        <div
          data-testid="upload-guard-banner"
          className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 flex items-start gap-3"
        >
          <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
          <div className="space-y-1.5">
            <p className="font-extrabold">
              {t("doc.fail_closed_title", "Fail-Closed Document Upload Protection Active")}
            </p>
            <p className="text-amber-900 leading-relaxed">{vaultStatus.reason}</p>
            {vaultStatus.missing_configuration.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <span className="font-bold text-[11px]">
                  {t("vault.missing_env_label", "Required configuration:")}
                </span>
                {vaultStatus.missing_configuration.map((cfg) => (
                  <code
                    key={cfg}
                    className="rounded bg-amber-100/90 border border-amber-300 px-2 py-0.5 text-[10px] font-mono text-amber-950"
                  >
                    {cfg}
                  </code>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {banner && (
        <div
          role="status"
          data-testid="vault-status-banner"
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
          data-testid="tab-vault-btn"
          onClick={() => setActiveTab("vault")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            activeTab === "vault" ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"
          }`}
        >
          <Lock className="w-3.5 h-3.5" />
          {t("doc.tab_vault", "Encrypted Document Vault")} ({totalDocs})
        </button>
        <button
          type="button"
          data-testid="tab-checklist-btn"
          onClick={() => setActiveTab("checklist")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold ${
            activeTab === "checklist" ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"
          }`}
        >
          <FileCheck2 className="w-3.5 h-3.5" />
          {t("doc.tab_checklist", "Multi-Application Planning Checklist")} ({records.length})
        </button>
      </div>

      {/* ===================================================================== */}
      {/* TAB 1: SECURE DOCUMENT VAULT                                          */}
      {/* ===================================================================== */}
      {activeTab === "vault" && (
        <div className="space-y-6">
          {/* Authorized Upload Panel */}
          <form
            onSubmit={handleAuthorizedUpload}
            data-testid="vault-upload-form"
            className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-4"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-zinc-100 pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                  <Upload className="w-4 h-4" />
                </div>
                <div>
                  <h2 className="text-sm font-extrabold text-zinc-900">
                    {t("vault.upload_heading", "Upload & Malware-Scan New Document")}
                  </h2>
                  <p className="text-[11px] text-zinc-500">
                    {t(
                      "vault.upload_subheading",
                      "Accepted formats: PDF, DOCX, PNG, JPG, TXT, CSV, XLSX (up to {max} MB). Private storage only — never publicly exposed."
                    ).replace("{max}", String(maxUploadMb))}
                  </p>
                </div>
              </div>
              {!uploadsEnabled && (
                <span
                  data-testid="uploads-disabled-pill"
                  className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-100 px-3 py-1 text-[11px] font-bold text-amber-950"
                >
                  <Lock className="w-3 h-3" />
                  {t("doc.uploads_locked_badge", "Uploads Disabled (Fail-Closed)")}
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div>
                <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                  {t("vault.select_file_label", "Select File")} *
                </label>
                <input
                  type="file"
                  data-testid="vault-file-input"
                  disabled={!uploadsEnabled || uploading}
                  accept=".pdf,.docx,.txt,.md,.jpg,.jpeg,.png,.csv,.xlsx"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    setUploadFile(f);
                    if (f && !uploadDisplayName.trim()) {
                      setUploadDisplayName(f.name.replace(/\.[^.]+$/, ""));
                    }
                  }}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs text-zinc-900 file:mr-2 file:rounded-md file:border-0 file:bg-indigo-50 file:px-2.5 file:py-1 file:text-xs file:font-bold file:text-indigo-800 disabled:opacity-50"
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                  {t("vault.display_name_label", "Display Name")}
                </label>
                <input
                  type="text"
                  data-testid="vault-display-name-input"
                  disabled={!uploadsEnabled || uploading}
                  value={uploadDisplayName}
                  onChange={(e) => setUploadDisplayName(e.target.value)}
                  placeholder={
                    studentPathway === "transfer"
                      ? "e.g. Official College Transcript — Spring 2026"
                      : "e.g. High School Transcript — Grade 12 / NS4"
                  }
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900 disabled:opacity-50"
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                  {t("doc.category_label", "Document Category")} *
                </label>
                <select
                  data-testid="vault-category-select"
                  disabled={!uploadsEnabled || uploading}
                  value={uploadCategory}
                  onChange={(e) => setUploadCategory(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900 disabled:opacity-50"
                >
                  {(["academic", "testing", "application", "financial"] as const).map((grp) => (
                    <optgroup
                      key={grp}
                      label={t(`vault.group_${grp}`, grp.charAt(0).toUpperCase() + grp.slice(1))}
                    >
                      {vaultCategories
                        .filter((c) => c.group === grp)
                        .map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.is_pathway_priority ? "★ " : ""}
                            {t(c.label_key, c.default_label)}
                          </option>
                        ))}
                    </optgroup>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("vault.assoc_univ_label", "University (Optional)")}
                  </label>
                  <select
                    disabled={!uploadsEnabled || uploading}
                    value={uploadInstitutionId}
                    onChange={(e) => setUploadInstitutionId(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-2 py-2 text-xs text-zinc-900 disabled:opacity-50"
                  >
                    <option value="">{t("vault.reusable_any_app", "All Applications")}</option>
                    {applications.map((app) => (
                      <option key={app.id} value={app.institution_id}>
                        {app.institution?.official_name || app.institution_id}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("vault.expires_label", "Expires (Opt.)")}
                  </label>
                  <input
                    type="date"
                    disabled={!uploadsEnabled || uploading}
                    value={uploadExpiresAt}
                    onChange={(e) => setUploadExpiresAt(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-2 py-2 text-xs text-zinc-900 disabled:opacity-50"
                  />
                </div>
              </div>
            </div>

            {uploading && (
              <div className="space-y-1">
                <div className="flex justify-between text-[11px] font-bold text-indigo-800">
                  <span>{t("vault.uploading_scanning", "Authorizing, encrypting & running malware scan...")}</span>
                  <span>{uploadProgress}%</span>
                </div>
                <div className="h-2 w-full rounded-full bg-indigo-100 overflow-hidden">
                  <div
                    className="h-full bg-indigo-600 transition-all duration-200"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <label className="inline-flex items-center gap-2 text-xs text-zinc-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={preventDuplicate}
                  disabled={!uploadsEnabled || uploading}
                  onChange={(e) => setPreventDuplicate(e.target.checked)}
                />
                <span>{t("vault.prevent_duplicate_label", "Prevent accidental duplicate file uploads")}</span>
              </label>

              <button
                type="submit"
                data-testid="vault-upload-submit-btn"
                disabled={!uploadsEnabled || !uploadFile || uploading}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
                <span>{uploading ? t("common.saving", "Uploading...") : t("doc.upload_btn", "Upload to Document Vault")}</span>
              </button>
            </div>
          </form>

          {/* Search, Category Filter, Scan Filter & Sort Toolbar */}
          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-xs grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="relative lg:col-span-2">
              <Search className="w-4 h-4 text-zinc-400 absolute left-3 top-2.5" />
              <input
                type="text"
                data-testid="vault-search-input"
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setPage(1);
                }}
                placeholder={t("vault.search_placeholder", "Search documents by display name, filename, or category...")}
                className="w-full rounded-xl border border-zinc-300 bg-white pl-9 pr-3 py-2 text-xs text-zinc-900"
              />
            </div>

            <select
              data-testid="vault-group-filter"
              value={groupFilter}
              onChange={(e) => {
                setGroupFilter(e.target.value);
                setCategoryFilter("all");
                setPage(1);
              }}
              className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            >
              <option value="all">{t("vault.all_groups", "All Category Groups")}</option>
              <option value="academic">{t("vault.group_academic", "Academic Documents")}</option>
              <option value="testing">{t("vault.group_testing", "Testing Documents")}</option>
              <option value="application">{t("vault.group_application", "Application Documents")}</option>
              <option value="financial">{t("vault.group_financial", "Financial & Supporting")}</option>
            </select>

            <select
              data-testid="vault-scan-filter"
              value={scanFilter}
              onChange={(e) => {
                setScanFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            >
              <option value="all">{t("vault.all_scan_states", "All Scan States")}</option>
              <option value="scan_clean">{t("vault.scan_clean", "Verified Clean")}</option>
              <option value="pending_scan">{t("vault.scan_pending", "Pending Security Scan")}</option>
              <option value="scan_failed">{t("vault.scan_failed", "Scan Failed")}</option>
              <option value="quarantined">{t("vault.scan_quarantined", "Quarantined")}</option>
            </select>

            <select
              data-testid="vault-sort-select"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "newest" | "oldest" | "name")}
              className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            >
              <option value="newest">{t("vault.sort_newest", "Newest Uploaded")}</option>
              <option value="oldest">{t("vault.sort_oldest", "Oldest Uploaded")}</option>
              <option value="name">{t("vault.sort_name", "Name (A–Z)")}</option>
            </select>
          </div>

          {/* Document Cards Grid */}
          {loadingVault ? (
            <div className="rounded-2xl border border-zinc-200 bg-white p-12 text-center text-xs text-zinc-500 flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-indigo-600" />
              <span>{t("vault.loading_library", "Loading your private Document Vault...")}</span>
            </div>
          ) : documents.length === 0 ? (
            <div
              data-testid="vault-empty-state"
              className="p-10 text-center bg-white border border-dashed border-zinc-300 rounded-2xl"
            >
              <FileText className="w-10 h-10 text-zinc-300 mx-auto mb-2" />
              <h3 className="text-sm font-bold text-zinc-900">
                {t("doc.empty_vault_title", "No documents match this view in your Vault")}
              </h3>
              <p className="text-xs text-zinc-500 mt-1 max-w-md mx-auto">
                {uploadsEnabled
                  ? t(
                      "vault.empty_upload_prompt",
                      "Upload your transcripts, test scores, syllabi, or financial proofs above once and attach them across multiple university applications."
                    )
                  : t(
                      "doc.empty_vault_desc",
                      "Use the Multi-Application Planning Checklist tab to prepare and link your transcripts, diplomas, and certificates across applications."
                    )}
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {documents.map((doc) => {
                const isClean = doc.scan_status === "scan_clean";
                const canRetry = doc.scan_status === "scan_failed" || doc.scan_status === "pending_scan";
                const usages = doc.attached_applications || [];

                return (
                  <div
                    key={doc.id}
                    data-testid={`vault-doc-card-${doc.id}`}
                    className="bg-white border border-zinc-200 rounded-2xl p-5 shadow-xs flex flex-col justify-between gap-4"
                  >
                    <div className="space-y-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <div className="w-9 h-9 rounded-xl bg-zinc-100 flex items-center justify-center text-zinc-800 font-extrabold uppercase text-[11px] shrink-0">
                            {doc.file_type}
                          </div>
                          <span className="rounded-md bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-bold text-indigo-900">
                            v{doc.current_version_number || 1}
                          </span>
                        </div>
                        {scanStatusBadge(doc)}
                      </div>

                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wide text-indigo-700">
                          {vaultCategoryLabel(doc.document_category)}
                        </span>
                        <h3
                          className="text-sm font-extrabold text-zinc-900 truncate mt-0.5"
                          title={doc.display_name || doc.original_filename}
                        >
                          {doc.display_name || doc.original_filename}
                        </h3>
                        <p className="text-[11px] text-zinc-500 truncate">
                          {doc.original_filename} • {formatFileSize(doc.file_size_bytes)}
                        </p>
                        {doc.institution_name && (
                          <p className="text-[11px] text-indigo-700 font-medium mt-0.5">
                            {doc.institution_name}
                          </p>
                        )}
                        {doc.expires_at && (
                          <p className="text-[11px] text-amber-800 mt-0.5">
                            {t("vault.expires_on", "Expires")}: {doc.expires_at}
                          </p>
                        )}
                      </div>

                      {/* Reusable Application Usage Chips */}
                      <div className="rounded-xl bg-zinc-50 border border-zinc-100 p-2.5 space-y-1.5">
                        <div className="flex items-center justify-between text-[10px] font-bold uppercase text-zinc-500">
                          <span>
                            {t("vault.used_in_apps", "Used in Applications")} ({usages.length})
                          </span>
                          <span className="font-mono">{doc.file_sha256.slice(0, 10)}…</span>
                        </div>
                        {usages.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {usages.map((u) => (
                              <span
                                key={u.attachment_id}
                                className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-semibold text-emerald-900"
                              >
                                <CheckCircle2 className="w-2.5 h-2.5" />
                                <span className="truncate max-w-[140px]">{u.institution_name}</span>
                                <span className="font-mono">(v{u.approved_version_number})</span>
                                {u.is_locked_on_submit && <Lock className="w-2.5 h-2.5" />}
                              </span>
                            ))}
                          </div>
                        ) : (
                          <p className="text-[11px] text-zinc-400">
                            {t("vault.not_attached_yet", "Not attached to an application yet")}
                          </p>
                        )}
                      </div>
                    </div>

                    {/* Card Action Bar */}
                    <div className="pt-3 border-t border-zinc-100 space-y-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          data-testid={`vault-preview-btn-${doc.id}`}
                          onClick={() => openInspectModal(doc.id, "preview")}
                          className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-bold text-zinc-800 hover:bg-zinc-50"
                        >
                          <Eye className="w-3.5 h-3.5 text-indigo-600" />
                          <span>{t("vault.preview_btn", "Preview")}</span>
                        </button>

                        {isClean && (
                          <button
                            type="button"
                            data-testid={`vault-download-btn-${doc.id}`}
                            onClick={() => handleDownloadPrivateFile(doc)}
                            className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-bold text-zinc-800 hover:bg-zinc-50"
                          >
                            <Download className="w-3.5 h-3.5 text-zinc-600" />
                            <span>{t("vault.download_btn", "Download")}</span>
                          </button>
                        )}

                        {isClean && applications.length > 0 && (
                          <button
                            type="button"
                            data-testid={`vault-attach-open-btn-${doc.id}`}
                            onClick={() => {
                              setAttachTarget(doc);
                              setAttachAppId(applications[0]?.id || "");
                              setAttachLabel("");
                              setAttachConfirmed(false);
                            }}
                            className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 border border-indigo-200 px-2.5 py-1.5 text-[11px] font-bold text-indigo-800 hover:bg-indigo-100"
                          >
                            <Paperclip className="w-3.5 h-3.5" />
                            <span>{t("vault.attach_short_btn", "Attach")}</span>
                          </button>
                        )}

                        {canRetry && (
                          <button
                            type="button"
                            data-testid={`vault-rescan-btn-${doc.id}`}
                            onClick={() => handleRescan(doc.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-[11px] font-bold text-amber-900 hover:bg-amber-100"
                          >
                            <RefreshCw className="w-3.5 h-3.5" />
                            <span>{t("vault.retry_scan_btn", "Retry Scan")}</span>
                          </button>
                        )}
                      </div>

                      <div className="flex items-center justify-between text-[11px] pt-1">
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            data-testid={`vault-rename-open-btn-${doc.id}`}
                            onClick={() => {
                              setRenameTarget(doc);
                              setRenameValue(doc.display_name || doc.original_filename);
                              setRenameCategory(doc.document_category);
                              setRenameExpiresAt(doc.expires_at || "");
                            }}
                            className="inline-flex items-center gap-1 font-semibold text-zinc-600 hover:text-zinc-900"
                          >
                            <Edit3 className="w-3 h-3" />
                            <span>{t("vault.rename_btn", "Rename")}</span>
                          </button>

                          {uploadsEnabled && (
                            <button
                              type="button"
                              data-testid={`vault-replace-open-btn-${doc.id}`}
                              onClick={() => {
                                setReplaceTarget(doc);
                                setReplaceFile(null);
                                setReplaceNotes("");
                              }}
                              className="inline-flex items-center gap-1 font-semibold text-indigo-700 hover:underline"
                            >
                              <History className="w-3 h-3" />
                              <span>{t("vault.replace_btn", "Replace")}</span>
                            </button>
                          )}
                        </div>

                        <button
                          type="button"
                          data-testid={`vault-delete-btn-${doc.id}`}
                          onClick={() => handleDeleteVaultDoc(doc)}
                          aria-label={t("common.delete", "Delete")}
                          className="text-zinc-400 hover:text-red-700 p-1"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Server-Side Pagination Controls */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between rounded-xl border border-zinc-200 bg-white px-4 py-3 text-xs">
              <span className="text-zinc-600">
                {t("vault.page_indicator", "Page {page} of {total}").replace("{page}", String(page)).replace("{total}", String(totalPages))}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="rounded-lg border border-zinc-300 px-3 py-1 font-semibold disabled:opacity-40"
                >
                  {t("common.previous", "Previous")}
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="rounded-lg border border-zinc-300 px-3 py-1 font-semibold disabled:opacity-40"
                >
                  {t("common.next", "Next")}
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ===================================================================== */}
      {/* TAB 2: STAGE 9 PLANNING METADATA CHECKLIST                            */}
      {/* ===================================================================== */}
      {activeTab === "checklist" && (
        <div className="space-y-6">
          <form
            onSubmit={handleCreateRecord}
            className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-4"
          >
            <h2 className="text-sm font-extrabold text-zinc-900">
              {t("doc.add_heading", "Add Reusable Document Planning Record")}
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
                  {CHECKLIST_CATEGORIES.map((c) => (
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
                          {rec.document_category}
                        </span>
                        <h3 className="text-sm font-extrabold text-zinc-900 mt-1.5">{rec.title}</h3>
                        {rec.issuing_institution && <p className="text-xs text-zinc-500">{rec.issuing_institution}</p>}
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

                    <div className="pt-2 border-t border-zinc-100 space-y-2">
                      <div className="text-[11px] font-bold text-zinc-500">
                        {t("doc.satisfying_apps", "Linked University Applications")} ({rec.linked_applications.length})
                      </div>
                      {rec.linked_applications.length > 0 && (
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

      {/* ===================================================================== */}
      {/* MODAL A: RENAME / UPDATE DOCUMENT METADATA                            */}
      {/* ===================================================================== */}
      {renameTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <form
            onSubmit={handleSaveRename}
            data-testid="vault-rename-modal"
            className="bg-white border border-zinc-200 rounded-2xl w-full max-w-md p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-zinc-900">
                {t("vault.rename_modal_title", "Rename Document & Edit Metadata")}
              </h3>
              <button type="button" onClick={() => setRenameTarget(null)} className="text-zinc-400 hover:text-zinc-700">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("vault.display_name_label", "Display Name")} *
              </label>
              <input
                type="text"
                required
                data-testid="vault-rename-input"
                value={renameValue}
                onChange={(e) => setRenameValue(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("doc.category_label", "Document Category")}
              </label>
              <select
                value={renameCategory}
                onChange={(e) => setRenameCategory(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
              >
                {vaultCategories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {t(c.label_key, c.default_label)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("vault.expires_label", "Expiration Date (Optional)")}
              </label>
              <input
                type="date"
                value={renameExpiresAt}
                onChange={(e) => setRenameExpiresAt(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setRenameTarget(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-xs font-bold text-zinc-700"
              >
                {t("common.cancel", "Cancel")}
              </button>
              <button
                type="submit"
                data-testid="vault-rename-save-btn"
                disabled={savingRename || !renameValue.trim()}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50"
              >
                {savingRename ? t("common.saving", "Saving...") : t("common.save", "Save Changes")}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ===================================================================== */}
      {/* MODAL B: REPLACE DOCUMENT (IMMUTABLE VERSIONING)                      */}
      {/* ===================================================================== */}
      {replaceTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <form
            onSubmit={handleSaveReplace}
            data-testid="vault-replace-modal"
            className="bg-white border border-zinc-200 rounded-2xl w-full max-w-md p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-zinc-900">
                {t("vault.replace_modal_title", "Upload New Document Version")}
              </h3>
              <button type="button" onClick={() => setReplaceTarget(null)} className="text-zinc-400 hover:text-zinc-700">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-3 text-xs text-indigo-950">
              {t(
                "vault.replace_immutability_notice",
                "Uploading a new version creates v{next} in your Document Vault. Any applications you have already submitted remain permanently locked to their original approved version."
              ).replace("{next}", String((replaceTarget.current_version_number || 1) + 1))}
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("vault.new_version_file_label", "Replacement File")} *
              </label>
              <input
                type="file"
                required
                data-testid="vault-replace-file-input"
                accept=".pdf,.docx,.txt,.md,.jpg,.jpeg,.png,.csv,.xlsx"
                onChange={(e) => setReplaceFile(e.target.files?.[0] || null)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("vault.change_notes_label", "Version Notes (Optional)")}
              </label>
              <input
                type="text"
                data-testid="vault-replace-notes-input"
                value={replaceNotes}
                onChange={(e) => setReplaceNotes(e.target.value)}
                placeholder="e.g. Updated transcript including Fall semester grades"
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setReplaceTarget(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-xs font-bold text-zinc-700"
              >
                {t("common.cancel", "Cancel")}
              </button>
              <button
                type="submit"
                data-testid="vault-replace-save-btn"
                disabled={savingReplace || !replaceFile}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50"
              >
                {savingReplace ? t("common.saving", "Uploading...") : t("vault.upload_new_ver_btn", "Save New Version")}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ===================================================================== */}
      {/* MODAL C: ATTACH REUSABLE DOCUMENT TO APPLICATION                      */}
      {/* ===================================================================== */}
      {attachTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <form
            onSubmit={handleSaveAttach}
            data-testid="vault-attach-modal"
            className="bg-white border border-zinc-200 rounded-2xl w-full max-w-md p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-zinc-900">
                {t("vault.attach_modal_title", "Attach Verified Document to Application")}
              </h3>
              <button type="button" onClick={() => setAttachTarget(null)} className="text-zinc-400 hover:text-zinc-700">
                <X className="w-5 h-5" />
              </button>
            </div>
            <p className="text-xs text-zinc-600">
              <strong>{attachTarget.display_name || attachTarget.original_filename}</strong> (v
              {attachTarget.current_version_number || 1})
            </p>
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("vault.target_application_label", "University Application")} *
              </label>
              <select
                required
                data-testid="vault-attach-app-select"
                value={attachAppId}
                onChange={(e) => setAttachAppId(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
              >
                {applications.map((app) => (
                  <option key={app.id} value={app.id}>
                    {app.institution?.official_name || app.institution_id} ({app.applicant_type})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("vault.requirement_note_label", "Requirement Label (Optional)")}
              </label>
              <input
                type="text"
                value={attachLabel}
                onChange={(e) => setAttachLabel(e.target.value)}
                placeholder="e.g. Official Transcript / Course Syllabus"
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
              />
            </div>
            <label className="flex items-start gap-2 rounded-xl border border-zinc-200 bg-zinc-50 p-3 text-xs text-zinc-800 cursor-pointer">
              <input
                type="checkbox"
                data-testid="vault-attach-confirm-checkbox"
                checked={attachConfirmed}
                onChange={(e) => setAttachConfirmed(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                {t(
                  "vault.confirm_attach_label",
                  "I confirm attaching this verified document version to this university application."
                )}
              </span>
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setAttachTarget(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-xs font-bold text-zinc-700"
              >
                {t("common.cancel", "Cancel")}
              </button>
              <button
                type="submit"
                data-testid="vault-attach-save-btn"
                disabled={savingAttach || !attachAppId || !attachConfirmed}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50"
              >
                {savingAttach ? t("common.saving", "Attaching...") : t("vault.attach_btn", "Attach to Application")}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ===================================================================== */}
      {/* MODAL D: PRIVATE PREVIEW, VERSION HISTORY & PLANNING TRANSLATION      */}
      {/* ===================================================================== */}
      {inspectModalOpen && selectedDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <div
            data-testid="vault-inspect-modal"
            className="bg-white border border-zinc-200 rounded-2xl w-full max-w-5xl max-h-[90vh] flex flex-col shadow-2xl overflow-hidden"
          >
            <div className="p-5 border-b border-zinc-200 flex items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-extrabold text-zinc-900">
                    {selectedDoc.display_name || selectedDoc.original_filename}
                  </h3>
                  <span className="rounded bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[11px] font-bold text-indigo-800">
                    v{selectedDoc.current_version_number || 1}
                  </span>
                </div>
                <p className="text-xs text-zinc-500 font-mono">
                  {selectedDoc.original_filename} • SHA-256: {selectedDoc.file_sha256}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setInspectModalOpen(false);
                  if (previewObjectUrl) {
                    URL.revokeObjectURL(previewObjectUrl);
                    setPreviewObjectUrl(null);
                  }
                }}
                className="p-2 rounded-lg text-zinc-500 hover:bg-zinc-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="px-5 py-2.5 border-b border-zinc-200 bg-zinc-50 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setInspectTab("preview")}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                  inspectTab === "preview" ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"
                }`}
              >
                {t("vault.tab_preview", "Private Preview")}
              </button>
              <button
                type="button"
                data-testid="vault-versions-tab-btn"
                onClick={() => setInspectTab("versions")}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                  inspectTab === "versions" ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"
                }`}
              >
                {t("vault.tab_versions", "Version History")} ({selectedDoc.versions?.length || 1})
              </button>
              <button
                type="button"
                onClick={() => setInspectTab("translation")}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                  inspectTab === "translation" ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900"
                }`}
              >
                {t("vault.tab_translation", "Extracted Text & Planning Translation")}
              </button>
            </div>

            {inspectTab === "preview" && (
              <div className="flex-1 overflow-y-auto p-6">
                {selectedDoc.scan_status !== "scan_clean" ? (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-center text-xs text-amber-950">
                    {t(
                      "vault.preview_blocked_unscanned",
                      "Inline preview is blocked until this file completes a clean security scan."
                    )}
                  </div>
                ) : loadingPreview ? (
                  <div className="p-12 text-center text-xs text-zinc-500 flex items-center justify-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>{t("vault.loading_preview", "Decrypting private preview...")}</span>
                  </div>
                ) : previewTextContent !== null ? (
                  <pre
                    data-testid="vault-text-preview"
                    className="rounded-xl bg-zinc-900 text-zinc-100 p-4 text-xs font-mono whitespace-pre-wrap max-h-96 overflow-y-auto"
                  >
                    {previewTextContent}
                  </pre>
                ) : previewObjectUrl && previewContentType.startsWith("image/") ? (
                  <div className="flex justify-center">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={previewObjectUrl}
                      alt={selectedDoc.display_name || selectedDoc.original_filename}
                      className="max-h-[60vh] rounded-xl border border-zinc-200"
                    />
                  </div>
                ) : previewObjectUrl && previewContentType === "application/pdf" ? (
                  <iframe
                    title={selectedDoc.display_name || selectedDoc.original_filename}
                    src={previewObjectUrl}
                    sandbox=""
                    className="w-full h-[60vh] rounded-xl border border-zinc-200"
                  />
                ) : (
                  <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-8 text-center space-y-3">
                    <p className="text-xs text-zinc-600">
                      {t(
                        "vault.preview_download_fallback",
                        "This file format cannot be rendered inline in the browser. Download it securely using a short-lived private pre-signed link."
                      )}
                    </p>
                    <button
                      type="button"
                      onClick={() => handleDownloadPrivateFile(selectedDoc)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white"
                    >
                      <Download className="w-4 h-4" />
                      <span>{t("vault.download_btn", "Download")}</span>
                    </button>
                  </div>
                )}
              </div>
            )}

            {inspectTab === "versions" && (
              <div className="flex-1 overflow-y-auto p-6 space-y-3">
                {(selectedDoc.versions || []).map((v) => (
                  <div
                    key={v.id}
                    data-testid={`doc-version-row-${v.version_number}`}
                    className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-4 flex flex-wrap items-center justify-between gap-3 text-xs"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-indigo-600 px-2 py-0.5 text-[11px] font-bold text-white">
                          v{v.version_number}
                        </span>
                        <strong className="text-zinc-900">{v.original_filename}</strong>
                        <span className="text-zinc-500">({formatFileSize(v.file_size_bytes)})</span>
                      </div>
                      <p className="text-[11px] text-zinc-600">
                        {v.change_notes || "Uploaded version"} • {new Date(v.created_at).toISOString().slice(0, 16).replace("T", " ")}
                      </p>
                      <p className="text-[10px] font-mono text-zinc-500">SHA-256: {v.file_sha256}</p>
                    </div>
                    {v.scan_status === "scan_clean" && (
                      <button
                        type="button"
                        onClick={() => handleDownloadPrivateFile(selectedDoc, v.version_number)}
                        className="inline-flex items-center gap-1 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-bold text-zinc-800 hover:bg-zinc-100"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>
                          {t("vault.download_ver_btn", "Download v{ver}").replace("{ver}", String(v.version_number))}
                        </span>
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}

            {inspectTab === "translation" && (
              <div className="flex-1 overflow-y-auto flex flex-col">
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
                <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-zinc-200 p-6 gap-6">
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold uppercase text-zinc-500">Original Extracted Text</h4>
                    <pre className="p-3 rounded-xl bg-zinc-900 text-zinc-100 text-xs font-mono overflow-x-auto whitespace-pre-wrap max-h-80">
                      {selectedDoc.extraction?.extracted_text || "—"}
                    </pre>
                  </div>
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold uppercase text-indigo-700 flex items-center gap-1.5">
                      <Sparkles className="w-4 h-4" /> Planning Translation
                    </h4>
                    <pre className="p-3 rounded-xl bg-zinc-50 border border-zinc-200 text-zinc-800 text-xs font-mono overflow-x-auto whitespace-pre-wrap max-h-80">
                      {selectedDoc.translations?.[0]?.translated_text || "—"}
                    </pre>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
