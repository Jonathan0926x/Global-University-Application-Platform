"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Download,
  ExternalLink,
  FileJson,
  History,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Upload,
  XCircle,
} from "lucide-react";
import {
  AdminRequirementRow,
  AdminRequirementsDashboardPayload,
  bulkImportAdminUniversityRequirements,
  countryCodeToFlag,
  createAdminUniversityRequirement,
  decideAdminUniversityRequirement,
  exportAdminUniversityRequirements,
  fetchAdminRequirementChangeHistory,
  fetchAdminUniversityRequirementsDashboard,
  InstitutionV3,
  NativeBuilderApiError,
  RequirementChangeAuditItem,
  resolveAdminRequirementIssueReport,
  searchInstitutions,
  updateAdminUniversityRequirement,
} from "@/lib/api-client";
import { auth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";

function formatShortDate(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().slice(0, 10);
}

const VERIF_BADGES: Record<string, string> = {
  verified_official: "bg-emerald-50 text-emerald-900 border-emerald-200",
  official_source_unreviewed: "bg-amber-50 text-amber-900 border-amber-200",
  secondary_source: "bg-sky-50 text-sky-900 border-sky-200",
  unverified: "bg-zinc-100 text-zinc-800 border-zinc-200",
  conflicting_information: "bg-orange-50 text-orange-950 border-orange-300",
  expired: "bg-red-50 text-red-900 border-red-200",
  rejected: "bg-red-100 text-red-950 border-red-300",
};

export default function AdminUniversityRequirementsDashboardPage() {
  const { t } = useI18n();

  const [hasMounted, setHasMounted] = useState(false);
  useEffect(() => {
    setHasMounted(true);
  }, []);

  const realSession = hasMounted && auth.hasRealSession() ? auth.getSession() : null;
  const isRealStudentSession = Boolean(realSession && realSession.user?.role === "student");
  const isRealAdminOrVerifier = Boolean(
    realSession && (realSession.user?.role === "admin" || realSession.user?.role === "data_verifier")
  );
  const allowDevRoleSelector =
    hasMounted &&
    !isRealStudentSession &&
    !isRealAdminOrVerifier &&
    process.env.NEXT_PUBLIC_AUTH_MODE !== "clerk";

  const [devRole, setDevRole] = useState<"student" | "verifier" | "admin">("admin");
  const authHeaders: Record<string, string> | undefined =
    isRealStudentSession || isRealAdminOrVerifier
      ? { ...auth.getAuthHeader() }
      : devRole === "verifier"
        ? { Authorization: "Bearer mock_verifier_ops@uniglobe.edu" }
        : devRole === "admin"
          ? { Authorization: "Bearer mock_admin_ops@uniglobe.edu" }
          : { Authorization: "Bearer mock_student_ops@uniglobe.edu" };

  const [dashboard, setDashboard] = useState<AdminRequirementsDashboardPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [rbacForbidden, setRbacForbidden] = useState(false);
  const [rbacMessage, setRbacMessage] = useState("");
  const [banner, setBanner] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  // Filters
  const [searchQ, setSearchQ] = useState("");
  const [countryFilter, setCountryFilter] = useState("");
  const [pathwayFilter, setPathwayFilter] = useState("all");
  const [verifFilter, setVerifFilter] = useState("all");
  const [categoryFilter, setCategoryFilter] = useState("all");

  // Create Requirement Form
  const [createOpen, setCreateOpen] = useState(false);
  const [instQuery, setInstQuery] = useState("");
  const [instResults, setInstResults] = useState<InstitutionV3[]>([]);
  const [selectedInst, setSelectedInst] = useState<{ id: string; name: string; country: string } | null>(null);
  const [newCategory, setNewCategory] = useState("academic_qualifications");
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newPathway, setNewPathway] = useState("first_year");
  const [newClassification, setNewClassification] = useState("all");
  const [newImportance, setNewImportance] = useState("required");
  const [newMinVal, setNewMinVal] = useState("");
  const [newSourceTitle, setNewSourceTitle] = useState("");
  const [newSourcePub, setNewSourcePub] = useState("");
  const [newSourceUrl, setNewSourceUrl] = useState("");
  const [newEvidence, setNewEvidence] = useState("");
  const [creating, setCreating] = useState(false);

  // Reviewer notes & audit history drawer
  const [reviewNoteById, setReviewNoteById] = useState<Record<string, string>>({});
  const [editingRowId, setEditingRowId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editMinVal, setEditMinVal] = useState("");
  const [historyForId, setHistoryForId] = useState<string | null>(null);
  const [historyItems, setHistoryItems] = useState<RequirementChangeAuditItem[]>([]);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkJson, setBulkJson] = useState("");

  const loadDashboard = useCallback(async () => {
    if (!hasMounted) return;
    setLoading(true);
    setRbacForbidden(false);
    try {
      const payload = await fetchAdminUniversityRequirementsDashboard(
        {
          q: searchQ.trim() || undefined,
          country: countryFilter.trim() || undefined,
          applicant_pathway: pathwayFilter !== "all" ? pathwayFilter : undefined,
          verification_status: verifFilter !== "all" ? verifFilter : undefined,
          category: categoryFilter !== "all" ? categoryFilter : undefined,
          limit: 200,
        },
        authHeaders
      );
      setDashboard(payload);
    } catch (err) {
      if (err instanceof NativeBuilderApiError && (err.status === 401 || err.status === 403)) {
        setRbacForbidden(true);
        setRbacMessage(err.message);
      } else {
        setBanner({
          kind: "error",
          text: err instanceof Error ? err.message : "Could not load requirements dashboard.",
        });
      }
    } finally {
      setLoading(false);
    }
  }, [hasMounted, searchQ, countryFilter, pathwayFilter, verifFilter, categoryFilter, devRole, isRealStudentSession, isRealAdminOrVerifier]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleSearchInstitutions = async () => {
    if (!instQuery.trim()) return;
    try {
      const res = await searchInstitutions({ q: instQuery.trim(), limit: 8 });
      setInstResults(res.items || []);
    } catch {
      setInstResults([]);
    }
  };

  const handleCreateRequirement = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedInst || creating) return;
    setCreating(true);
    setBanner(null);
    try {
      const created = await createAdminUniversityRequirement(
        {
          institution_id: selectedInst.id,
          requirement_category: newCategory,
          title: newTitle.trim(),
          description: newDesc.trim() || null,
          applicant_pathway: newPathway,
          applicant_classification: newClassification,
          importance: newImportance,
          minimum_value: newMinVal.trim() || null,
          verification_status: "official_source_unreviewed",
          source: {
            source_title: newSourceTitle.trim(),
            publishing_institution: newSourcePub.trim() || selectedInst.name,
            official_source_url: newSourceUrl.trim(),
            evidence_summary: newEvidence.trim() || null,
          },
        },
        authHeaders
      );
      setCreateOpen(false);
      setNewTitle("");
      setNewDesc("");
      setNewMinVal("");
      setNewSourceTitle("");
      setNewSourceUrl("");
      setNewEvidence("");
      setBanner({
        kind: "success",
        text: `Created requirement '${created.title}' (${created.verification_status}) for ${created.institution_name}.`,
      });
      await loadDashboard();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not create requirement.",
      });
    } finally {
      setCreating(false);
    }
  };

  const handleDecision = async (row: AdminRequirementRow, action: "verify" | "reject" | "expire") => {
    const notes =
      (reviewNoteById[row.id] || "").trim() ||
      (action === "verify"
        ? `Verified directly against official admissions source (${row.source_url}).`
        : "");
    if (!notes) {
      setBanner({ kind: "error", text: "Reviewer notes are required when rejecting or expiring a requirement." });
      return;
    }
    try {
      const updated = await decideAdminUniversityRequirement(row.id, action, notes, authHeaders);
      setBanner({
        kind: "success",
        text: `Requirement '${updated.title}' updated to '${updated.verification_status}'.`,
      });
      await loadDashboard();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : `Failed to ${action} requirement.`,
      });
    }
  };

  const handleSaveEdit = async (rowId: string) => {
    try {
      await updateAdminUniversityRequirement(
        rowId,
        {
          title: editTitle.trim() || undefined,
          minimum_value: editMinVal.trim() || null,
          reason_or_notes: "Updated via Administrative Requirements Console.",
        },
        authHeaders
      );
      setEditingRowId(null);
      setBanner({ kind: "success", text: "Requirement updated and recorded in change audit history." });
      await loadDashboard();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not update requirement.",
      });
    }
  };

  const handleLoadHistory = async (rowId: string) => {
    if (historyForId === rowId) {
      setHistoryForId(null);
      return;
    }
    try {
      const rows = await fetchAdminRequirementChangeHistory(rowId, authHeaders);
      setHistoryItems(rows);
      setHistoryForId(rowId);
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not load audit history.",
      });
    }
  };

  const handleExport = async (fmt: "json" | "csv") => {
    try {
      const content = await exportAdminUniversityRequirements(
        fmt,
        {
          country: countryFilter || undefined,
          verification_status: verifFilter !== "all" ? verifFilter : undefined,
        },
        authHeaders
      );
      const blob = new Blob([content], {
        type: fmt === "csv" ? "text/csv;charset=utf-8" : "application/json;charset=utf-8",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `uniglobe_university_requirements.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
      setBanner({ kind: "success", text: `Exported verified requirements snapshot as ${fmt.toUpperCase()}.` });
    } catch (err) {
      setBanner({ kind: "error", text: err instanceof Error ? err.message : "Export failed." });
    }
  };

  const handleBulkImport = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const parsed = JSON.parse(bulkJson);
      const items = Array.isArray(parsed) ? parsed : parsed.items;
      const res = await bulkImportAdminUniversityRequirements(
        items,
        "Bulk JSON import via Administrative Requirements Console",
        authHeaders
      );
      setBulkOpen(false);
      setBulkJson("");
      setBanner({ kind: "success", text: `Successfully imported ${res.imported_count} requirement(s).` });
      await loadDashboard();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Invalid JSON or bulk import validation error.",
      });
    }
  };

  const handleResolveIssue = async (issueId: string, decision: "resolved" | "dismissed") => {
    try {
      await resolveAdminRequirementIssueReport(
        issueId,
        {
          status: decision,
          admin_resolution_notes: `Reviewed and marked ${decision} by admissions data verifier.`,
        },
        authHeaders
      );
      setBanner({ kind: "success", text: `Student issue report marked ${decision}.` });
      await loadDashboard();
    } catch (err) {
      setBanner({ kind: "error", text: err instanceof Error ? err.message : "Could not resolve issue." });
    }
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      {/* Header */}
      <header className="rounded-3xl border border-zinc-200 bg-white p-6 shadow-2xs flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs font-bold text-indigo-700">
            <Link href="/operations" className="inline-flex items-center gap-1 hover:underline">
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Operations Console</span>
            </Link>
            <span>•</span>
            <span>Milestone 3 Governance</span>
          </div>
          <h1 data-testid="admin-req-dashboard-heading" className="text-2xl font-extrabold text-zinc-950">
            {t("m3.admin.title", "University Requirements & Source Verification Console")}
          </h1>
          <p className="text-xs text-zinc-600">
            {t(
              "m3.admin.subtitle",
              "Independent tracking of total catalog institutions, researched requirements, and officially verified admissions rules."
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {allowDevRoleSelector && (
            <div
              data-testid="admin-req-role-selector"
              className="flex items-center gap-1 rounded-xl border border-zinc-200 bg-zinc-50 p-1"
            >
              {(["student", "verifier", "admin"] as const).map((roleOpt) => (
                <button
                  key={roleOpt}
                  type="button"
                  data-testid={`role-switch-${roleOpt}`}
                  onClick={() => setDevRole(roleOpt)}
                  className={`rounded-lg px-2.5 py-1 text-[11px] font-bold ${
                    devRole === roleOpt ? "bg-zinc-900 text-white" : "text-zinc-700 hover:bg-zinc-200/60"
                  }`}
                >
                  {roleOpt}
                </button>
              ))}
            </div>
          )}

          {!rbacForbidden && (
            <>
              <button
                type="button"
                data-testid="open-create-requirement-btn"
                onClick={() => setCreateOpen((prev) => !prev)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>New Requirement</span>
              </button>
              <button
                type="button"
                onClick={() => setBulkOpen((prev) => !prev)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
              >
                <Upload className="h-3.5 w-3.5" />
                <span>Bulk Import</span>
              </button>
              <button
                type="button"
                onClick={() => void handleExport("csv")}
                className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
              >
                <Download className="h-3.5 w-3.5" />
                <span>Export CSV</span>
              </button>
              <button
                type="button"
                onClick={() => void handleExport("json")}
                className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
              >
                <FileJson className="h-3.5 w-3.5" />
                <span>Export JSON</span>
              </button>
            </>
          )}
        </div>
      </header>

      {banner && (
        <div
          role={banner.kind === "error" ? "alert" : "status"}
          data-testid="admin-req-banner"
          className={`rounded-2xl border px-4 py-3 text-xs font-semibold flex items-center justify-between gap-3 ${
            banner.kind === "error"
              ? "border-red-200 bg-red-50 text-red-950"
              : "border-emerald-200 bg-emerald-50 text-emerald-950"
          }`}
        >
          <span>{banner.text}</span>
          <button type="button" onClick={() => setBanner(null)} className="underline">
            {t("common.dismiss", "Dismiss")}
          </button>
        </div>
      )}

      {/* Backend-Enforced HTTP 403 RBAC Gate */}
      {rbacForbidden ? (
        <div
          role="alert"
          data-testid="admin-req-forbidden-alert"
          className="rounded-3xl border border-red-200 bg-red-50/80 p-8 text-center max-w-2xl mx-auto space-y-3"
        >
          <ShieldAlert className="h-10 w-10 text-red-600 mx-auto" />
          <h2 className="text-lg font-extrabold text-red-950">
            {t("m3.admin.forbidden_title", "Administrative Privileges Required (HTTP 403 Forbidden)")}
          </h2>
          <p className="text-xs text-red-900 leading-relaxed">
            {rbacMessage}{" "}
            {t(
              "m3.admin.forbidden_body",
              "Students are strictly prohibited from creating, modifying, or approving official university admission requirements."
            )}
          </p>
        </div>
      ) : loading && !dashboard ? (
        <div className="rounded-2xl border border-zinc-200 bg-white p-10 text-center">
          <Loader2 className="h-6 w-6 animate-spin text-indigo-600 mx-auto" />
        </div>
      ) : (
        dashboard && (
          <>
            {/* Section 10 & 11: Independent Catalog vs Researched vs Verified KPI Strip */}
            <section
              aria-label="Catalog Coverage Metrics"
              className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3"
            >
              <div className="rounded-2xl border border-zinc-200 bg-white p-4">
                <div className="text-[10px] font-bold uppercase text-zinc-500">
                  {t("m3.admin.kpi_total_catalog", "Total Catalog Institutions")}
                </div>
                <div data-testid="kpi-total-catalog" className="mt-1 text-2xl font-black text-zinc-950">
                  {dashboard.total_catalog_institutions.toLocaleString()}
                </div>
                <div className="text-[11px] text-zinc-500">Published global catalog</div>
              </div>

              <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-4">
                <div className="text-[10px] font-bold uppercase text-indigo-800">
                  {t("m3.admin.kpi_researched", "Researched Institutions")}
                </div>
                <div data-testid="kpi-researched-institutions" className="mt-1 text-2xl font-black text-indigo-950">
                  {dashboard.institutions_with_researched_requirements}
                </div>
                <div className="text-[11px] text-indigo-800">
                  FY: {dashboard.first_year_researched_institutions} • TR: {dashboard.transfer_researched_institutions}
                </div>
              </div>

              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-4">
                <div className="text-[10px] font-bold uppercase text-emerald-800">
                  {t("m3.admin.kpi_verified", "Officially Verified Institutions")}
                </div>
                <div data-testid="kpi-verified-institutions" className="mt-1 text-2xl font-black text-emerald-950">
                  {dashboard.institutions_with_verified_requirements}
                </div>
                <div className="text-[11px] text-emerald-800">
                  FY: {dashboard.first_year_verified_institutions} • TR: {dashboard.transfer_verified_institutions}
                </div>
              </div>

              <div className="rounded-2xl border border-amber-200 bg-amber-50/40 p-4">
                <div className="text-[10px] font-bold uppercase text-amber-900">
                  {t("m3.admin.kpi_awaiting", "Awaiting Review")}
                </div>
                <div data-testid="kpi-awaiting-review" className="mt-1 text-2xl font-black text-amber-950">
                  {dashboard.requirements_awaiting_review}
                </div>
                <div className="text-[11px] text-amber-800">
                  {dashboard.verified_official_requirements} verified rules
                </div>
              </div>

              <div className="rounded-2xl border border-red-200 bg-red-50/30 p-4">
                <div className="text-[10px] font-bold uppercase text-red-900">
                  {t("m3.admin.kpi_expired_conflict", "Expired / Conflicting")}
                </div>
                <div className="mt-1 text-2xl font-black text-red-950">
                  {dashboard.expired_requirements + dashboard.conflicting_requirements}
                </div>
                <div className="text-[11px] text-red-800">
                  Exp: {dashboard.expired_requirements} • Conf: {dashboard.conflicting_requirements}
                </div>
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-4">
                <div className="text-[10px] font-bold uppercase text-zinc-500">
                  {t("m3.admin.kpi_missing_evidence", "Missing Evidence Summary")}
                </div>
                <div className="mt-1 text-2xl font-black text-zinc-900">
                  {dashboard.missing_source_evidence_count}
                </div>
                <div className="text-[11px] text-zinc-500">
                  Issues open: {dashboard.open_student_issue_reports}
                </div>
              </div>
            </section>

            {/* Create Requirement Drawer */}
            {createOpen && (
              <form
                onSubmit={handleCreateRequirement}
                data-testid="create-requirement-form"
                className="rounded-3xl border border-indigo-200 bg-indigo-50/30 p-6 space-y-4"
              >
                <h2 className="text-sm font-extrabold text-zinc-950">
                  Create University Requirement & Attach Official Source Evidence
                </h2>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div className="md:col-span-2">
                    <label className="block text-xs font-bold text-zinc-700 mb-1">
                      1. Search & Select Target Institution *
                    </label>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        data-testid="admin-inst-search-input"
                        value={instQuery}
                        onChange={(e) => setInstQuery(e.target.value)}
                        placeholder="Search university name or IPEDS ID..."
                        className="flex-1 rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                      />
                      <button
                        type="button"
                        data-testid="admin-inst-search-btn"
                        onClick={() => void handleSearchInstitutions()}
                        className="rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white"
                      >
                        Search
                      </button>
                    </div>
                    {selectedInst && (
                      <div className="mt-1.5 text-xs font-bold text-emerald-800">
                        Selected: {selectedInst.name} ({selectedInst.country})
                      </div>
                    )}
                    {instResults.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {instResults.map((ir) => (
                          <button
                            key={ir.id}
                            type="button"
                            data-testid={`select-inst-${ir.country_code}`}
                            onClick={() => {
                              setSelectedInst({
                                id: ir.id,
                                name: ir.official_name,
                                country: ir.country_code,
                              });
                              setNewSourcePub(ir.official_name);
                              setInstResults([]);
                            }}
                            className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1 text-[11px] font-semibold hover:bg-indigo-50"
                          >
                            {ir.official_name} ({ir.country_code})
                          </button>
                        ))}
                      </div>
                    )}
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-zinc-700 mb-1">
                      Requirement Category (26-Category Taxonomy) *
                    </label>
                    <select
                      data-testid="admin-new-req-category"
                      value={newCategory}
                      onChange={(e) => setNewCategory(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      {dashboard.supported_categories.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat.replace(/_/g, " ")}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                  <div className="md:col-span-2">
                    <label className="block text-xs font-bold text-zinc-700 mb-1">Requirement Title *</label>
                    <input
                      type="text"
                      required
                      data-testid="admin-new-req-title"
                      value={newTitle}
                      onChange={(e) => setNewTitle(e.target.value)}
                      placeholder="e.g. Official High School Transcript & Final Diploma"
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-zinc-700 mb-1">Applicant Pathway</label>
                    <select
                      data-testid="admin-new-req-pathway"
                      value={newPathway}
                      onChange={(e) => setNewPathway(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="first_year">First-Year</option>
                      <option value="transfer">Transfer</option>
                      <option value="all">All Undergraduate</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-zinc-700 mb-1">Criticality</label>
                    <select
                      value={newImportance}
                      onChange={(e) => setNewImportance(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="required">Required</option>
                      <option value="optional">Optional</option>
                      <option value="conditional">Conditional</option>
                      <option value="unknown">Unknown</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-xs font-bold text-zinc-700 mb-1">Official Source Title *</label>
                    <input
                      type="text"
                      required
                      data-testid="admin-new-source-title"
                      value={newSourceTitle}
                      onChange={(e) => setNewSourceTitle(e.target.value)}
                      placeholder="Undergraduate Admissions Requirements"
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-zinc-700 mb-1">
                      Official HTTPS Source URL *
                    </label>
                    <input
                      type="url"
                      required
                      data-testid="admin-new-source-url"
                      value={newSourceUrl}
                      onChange={(e) => setNewSourceUrl(e.target.value)}
                      placeholder="https://admissions.university.edu/requirements"
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-zinc-700 mb-1">
                      Minimum Threshold (optional)
                    </label>
                    <input
                      type="text"
                      value={newMinVal}
                      onChange={(e) => setNewMinVal(e.target.value)}
                      placeholder="e.g. TOEFL 90 / 30 credits"
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-bold text-zinc-700 mb-1">
                    Official Evidence Summary *
                  </label>
                  <textarea
                    rows={2}
                    required
                    data-testid="admin-new-source-evidence"
                    value={newEvidence}
                    onChange={(e) => setNewEvidence(e.target.value)}
                    placeholder="Quote or summarize the exact official admission policy..."
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  />
                </div>

                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setCreateOpen(false)}
                    className="rounded-xl border border-zinc-300 bg-white px-4 py-2 text-xs font-bold text-zinc-700"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    data-testid="admin-submit-new-req-btn"
                    disabled={!selectedInst || creating}
                    className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {creating ? "Creating…" : "Create Requirement (Awaiting Verification)"}
                  </button>
                </div>
              </form>
            )}

            {/* Bulk JSON Import Drawer */}
            {bulkOpen && (
              <form
                onSubmit={handleBulkImport}
                className="rounded-3xl border border-zinc-200 bg-white p-6 space-y-3"
              >
                <h2 className="text-sm font-extrabold text-zinc-950">
                  Validated Bulk JSON Requirement Import
                </h2>
                <textarea
                  rows={5}
                  value={bulkJson}
                  onChange={(e) => setBulkJson(e.target.value)}
                  placeholder='[{"institution_id":"...","requirement_category":"high_school_transcripts","title":"Official Transcript","source":{"source_title":"Official Admissions","official_source_url":"https://...","publishing_institution":"..."}}]'
                  className="w-full rounded-xl border border-zinc-300 bg-zinc-50 px-3 py-2 font-mono text-xs"
                />
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setBulkOpen(false)}
                    className="rounded-xl border border-zinc-300 px-3.5 py-1.5 text-xs font-bold"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="rounded-xl bg-zinc-900 px-4 py-1.5 text-xs font-bold text-white"
                  >
                    Validate & Import
                  </button>
                </div>
              </form>
            )}

            {/* Coverage by Country Breakdown */}
            <section className="rounded-3xl border border-zinc-200 bg-white p-5 shadow-2xs space-y-3">
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-zinc-700">
                Coverage by Country (Catalog vs. Researched vs. Officially Verified)
              </h2>
              <div className="overflow-x-auto">
                <table className="min-w-full text-xs">
                  <thead>
                    <tr className="border-b border-zinc-200 text-left text-[11px] font-bold text-zinc-500">
                      <th className="py-2 pr-4">Country</th>
                      <th className="py-2 pr-4">Catalog Total</th>
                      <th className="py-2 pr-4">Researched</th>
                      <th className="py-2 pr-4">Verified Official</th>
                      <th className="py-2 pr-4">First-Year Verified</th>
                      <th className="py-2">Transfer Verified</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100">
                    {dashboard.coverage_by_country.map((c) => (
                      <tr key={c.country_code}>
                        <td className="py-2 pr-4 font-bold text-zinc-900">
                          {countryCodeToFlag(c.country_code)} {c.country_code}
                        </td>
                        <td className="py-2 pr-4 tabular-nums">{c.total_catalog_institutions.toLocaleString()}</td>
                        <td className="py-2 pr-4 font-semibold text-indigo-800 tabular-nums">
                          {c.researched_institutions}
                        </td>
                        <td className="py-2 pr-4 font-bold text-emerald-800 tabular-nums">
                          {c.verified_institutions}
                        </td>
                        <td className="py-2 pr-4 tabular-nums">{c.first_year_verified_institutions}</td>
                        <td className="py-2 tabular-nums">{c.transfer_verified_institutions}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Filter & Search Bar */}
            <section className="rounded-2xl border border-zinc-200 bg-white p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
              <div className="relative lg:col-span-2">
                <Search className="h-3.5 w-3.5 text-zinc-400 absolute left-3 top-3" />
                <input
                  type="text"
                  data-testid="admin-filter-q"
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  placeholder="Filter by university, requirement title, or source..."
                  className="w-full rounded-xl border border-zinc-300 pl-8 pr-3 py-2 text-xs"
                />
              </div>
              <input
                type="text"
                maxLength={2}
                value={countryFilter}
                onChange={(e) => setCountryFilter(e.target.value.toUpperCase())}
                placeholder="Country ISO-2 (US, CA, HT, FR, GB...)"
                className="rounded-xl border border-zinc-300 px-3 py-2 text-xs uppercase"
              />
              <select
                value={pathwayFilter}
                onChange={(e) => setPathwayFilter(e.target.value)}
                className="rounded-xl border border-zinc-300 px-3 py-2 text-xs"
              >
                <option value="all">All Pathways</option>
                <option value="first_year">First-Year</option>
                <option value="transfer">Transfer</option>
              </select>
              <select
                data-testid="admin-filter-verif-status"
                value={verifFilter}
                onChange={(e) => setVerifFilter(e.target.value)}
                className="rounded-xl border border-zinc-300 px-3 py-2 text-xs"
              >
                <option value="all">All 7 Verification Statuses</option>
                {dashboard.supported_verification_statuses.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
            </section>

            {/* Requirements Review & Verification Queue */}
            <section className="space-y-3">
              <h2 className="text-xs font-extrabold uppercase tracking-wider text-zinc-700">
                University Requirements Registry ({dashboard.requirements.length} shown)
              </h2>

              <div className="space-y-2.5">
                {dashboard.requirements.map((row) => (
                  <div
                    key={row.id}
                    data-testid={`admin-req-row-${row.id}`}
                    className="rounded-2xl border border-zinc-200 bg-white p-4 space-y-2.5 shadow-2xs"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                          <strong className="text-zinc-950">
                            {countryCodeToFlag(row.country_code)} {row.institution_name}
                          </strong>
                          <span className="rounded bg-zinc-100 px-2 py-0.5 font-semibold text-zinc-700">
                            {row.applicant_type}
                          </span>
                          <span className="rounded bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-900">
                            {row.requirement_category}
                          </span>
                          <span
                            className={`rounded-full border px-2.5 py-0.5 font-bold ${
                              VERIF_BADGES[row.verification_status] || VERIF_BADGES.unverified
                            }`}
                          >
                            {row.verification_status}
                          </span>
                        </div>

                        {editingRowId === row.id ? (
                          <div className="flex flex-wrap items-center gap-2 pt-1">
                            <input
                              type="text"
                              value={editTitle}
                              onChange={(e) => setEditTitle(e.target.value)}
                              className="rounded-lg border border-zinc-300 px-2.5 py-1 text-xs w-72"
                            />
                            <input
                              type="text"
                              value={editMinVal}
                              onChange={(e) => setEditMinVal(e.target.value)}
                              placeholder="Minimum threshold"
                              className="rounded-lg border border-zinc-300 px-2.5 py-1 text-xs w-44"
                            />
                            <button
                              type="button"
                              onClick={() => void handleSaveEdit(row.id)}
                              className="rounded-lg bg-zinc-900 px-2.5 py-1 text-xs font-bold text-white"
                            >
                              Save
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingRowId(null)}
                              className="text-xs text-zinc-500 underline"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <div className="text-sm font-extrabold text-zinc-900">
                            {row.title}
                            {row.minimum_value ? ` (${row.minimum_value})` : ""}
                          </div>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5">
                        {row.verification_status !== "verified_official" && (
                          <button
                            type="button"
                            data-testid={`verify-req-btn-${row.id}`}
                            onClick={() => void handleDecision(row, "verify")}
                            className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            <span>Verify Official</span>
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => {
                            setEditingRowId(row.id);
                            setEditTitle(row.title);
                            setEditMinVal(row.minimum_value || "");
                          }}
                          className="rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDecision(row, "expire")}
                          className="rounded-xl border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-900 hover:bg-amber-100"
                        >
                          Expire
                        </button>
                        <button
                          type="button"
                          data-testid={`reject-req-btn-${row.id}`}
                          onClick={() => void handleDecision(row, "reject")}
                          className="rounded-xl border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-semibold text-red-900 hover:bg-red-100"
                        >
                          Reject
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleLoadHistory(row.id)}
                          className="inline-flex items-center gap-1 rounded-xl border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                        >
                          <History className="h-3.5 w-3.5" />
                          <span>History</span>
                        </button>
                      </div>
                    </div>

                    {row.evidence_summary && (
                      <p className="text-xs text-zinc-600">{row.evidence_summary}</p>
                    )}

                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-500">
                      <a
                        href={row.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 font-semibold text-indigo-700 hover:underline"
                      >
                        <span>{row.source_name}</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                      <input
                        type="text"
                        value={reviewNoteById[row.id] || ""}
                        onChange={(e) =>
                          setReviewNoteById((prev) => ({ ...prev, [row.id]: e.target.value }))
                        }
                        placeholder="Reviewer notes (required for reject/expire)..."
                        className="rounded-lg border border-zinc-200 px-2.5 py-1 text-[11px] w-72"
                      />
                    </div>

                    {historyForId === row.id && (
                      <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3 space-y-1.5 text-[11px]">
                        <div className="font-bold text-zinc-800">Change & Verification Audit Log</div>
                        {historyItems.length === 0 ? (
                          <div className="text-zinc-500">Seeded baseline record (no manual mutations yet).</div>
                        ) : (
                          historyItems.map((h) => (
                            <div key={h.id} className="flex flex-wrap items-center justify-between gap-2">
                              <span>
                                <strong>{h.action}</strong> ({h.from_verification_status || "new"} →{" "}
                                {h.to_verification_status || "—"}) — {h.reason_or_notes}
                              </span>
                              <span className="text-zinc-500">
                                {h.actor_email || h.actor_role} • {formatShortDate(h.created_at)}
                              </span>
                            </div>
                          ))
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </section>

            {/* Student Issue Reports Queue */}
            {dashboard.issue_reports.length > 0 && (
              <section className="rounded-3xl border border-zinc-200 bg-white p-5 space-y-3">
                <h2 className="text-xs font-extrabold uppercase tracking-wider text-zinc-700">
                  Student-Reported Requirement Discrepancies ({dashboard.issue_reports.length})
                </h2>
                <div className="space-y-2">
                  {dashboard.issue_reports.map((ir) => (
                    <div
                      key={ir.id}
                      className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3 text-xs flex flex-wrap items-center justify-between gap-3"
                    >
                      <div className="space-y-0.5">
                        <div className="font-bold text-zinc-900">
                          {ir.institution_name} • {ir.issue_type.replace(/_/g, " ")} ({ir.status})
                        </div>
                        <p className="text-zinc-700">{ir.description}</p>
                      </div>
                      {ir.status === "open" && (
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => void handleResolveIssue(ir.id, "resolved")}
                            className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white"
                          >
                            Resolve
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleResolveIssue(ir.id, "dismissed")}
                            className="rounded-lg border border-zinc-300 bg-white px-2.5 py-1 text-[11px] font-semibold"
                          >
                            Dismiss
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            )}
          </>
        )
      )}
    </div>
  );
}
