"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  Clock,
  FileCheck2,
  History,
  Link2,
  Loader2,
  Lock,
  Mail,
  MailWarning,
  Plus,
  RefreshCw,
  Send,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UserPlus,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { auth } from "@/lib/auth";
import {
  ApplicationWorkspace,
  assignRecommendationToApplication,
  cancelRecommendationInvitation,
  createRecommenderDirectoryEntry,
  deleteRecommendationInvitation,
  fetchApplications,
  fetchRecommendationsOverview,
  RecommendationDashboardOverview,
  RecommendationInvitationRecord,
  RecommenderDirectoryEntry,
  resendRecommendationInvitation,
  sendRecommendationInvitation,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export default function RecommendationManagementPage() {
  const { t } = useI18n();
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [overview, setOverview] = useState<RecommendationDashboardOverview | null>(null);
  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
  const [loading, setLoading] = useState(true);
  const [banner, setBanner] = useState<{ kind: "success" | "warning" | "error"; text: string } | null>(null);

  // Add Recommender form state
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [organization, setOrganization] = useState("");
  const [titleOrSubject, setTitleOrSubject] = useState("");
  const [recType, setRecType] = useState("academic_teacher");
  const [relationshipDesc, setRelationshipDesc] = useState("");
  const [savingRecommender, setSavingRecommender] = useState(false);

  // Send Invitation Modal state
  const [inviteRecommenderTarget, setInviteRecommenderTarget] = useState<RecommenderDirectoryEntry | null>(null);
  const [inviteType, setInviteType] = useState("academic_teacher");
  const [inviteAppId, setInviteAppId] = useState("");
  const [invitePurposeNote, setInvitePurposeNote] = useState("");
  const [inviteDeadline, setInviteDeadline] = useState("");
  const [inviteAllowReuse, setInviteAllowReuse] = useState(true);
  const [inviteConfidential, setInviteConfidential] = useState(true);
  const [sendingInvite, setSendingInvite] = useState(false);

  // Assign to Application Modal state
  const [assignInviteTarget, setAssignInviteTarget] = useState<RecommendationInvitationRecord | null>(null);
  const [assignAppId, setAssignAppId] = useState("");
  const [assignRole, setAssignRole] = useState("academic_teacher");
  const [assignDeadline, setAssignDeadline] = useState("");
  const [assignRequireConfidential, setAssignRequireConfidential] = useState(true);
  const [savingAssign, setSavingAssign] = useState(false);

  // Expandable status history per invitation
  const [expandedHistory, setExpandedHistory] = useState<Record<string, boolean>>({});
  const [busyInviteId, setBusyInviteId] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [ov, apps] = await Promise.all([
        fetchRecommendationsOverview(),
        fetchApplications().catch(() => []),
      ]);
      setOverview(ov);
      setApplications(apps.filter((a) => a.applicant_type === ov.applicant_pathway));
      if (ov.recommendation_types.length > 0) {
        const firstPriority =
          ov.recommendation_types.find((rt) => rt.is_pathway_priority) || ov.recommendation_types[0];
        if (firstPriority) {
          setRecType((prev) =>
            ov.recommendation_types.some((rt) => rt.id === prev) ? prev : firstPriority.id
          );
        }
      }
    } catch (err) {
      setBanner({
        kind: "error",
        text:
          err instanceof Error
            ? err.message
            : t("auth.sign_in_required", "Please sign in to manage recommendations."),
      });
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    const sess = auth.getSession();
    const authed = Boolean(sess.isAuthenticated && auth.getAuthHeader().Authorization);
    setIsAuthenticated(authed);
    if (authed) {
      loadAll();
    } else {
      setLoading(false);
    }
  }, [loadAll]);

  const pathway = overview?.applicant_pathway === "transfer" ? "transfer" : "first_year";
  const dashboardHref = pathway === "transfer" ? "/transfer" : "/first-year";

  const handleAddRecommender = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim() || !email.trim() || savingRecommender) return;
    setSavingRecommender(true);
    setBanner(null);
    try {
      const created = await createRecommenderDirectoryEntry({
        full_name: fullName.trim(),
        email: email.trim(),
        institution_or_organization: organization.trim() || undefined,
        title_or_subject: titleOrSubject.trim() || undefined,
        recommender_type: recType,
        relationship_description: relationshipDesc.trim() || undefined,
      });
      setFullName("");
      setEmail("");
      setOrganization("");
      setTitleOrSubject("");
      setRelationshipDesc("");
      await loadAll();
      // Offer immediate invitation setup for the newly added recommender
      setInviteRecommenderTarget(created);
      setInviteType(created.recommender_type || recType);
      setInviteAppId("");
      setInvitePurposeNote("");
      setInviteDeadline("");
      setInviteAllowReuse(true);
      setInviteConfidential(true);
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not add recommender.",
      });
    } finally {
      setSavingRecommender(false);
    }
  };

  const handleSendInvitation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteRecommenderTarget || sendingInvite) return;
    setSendingInvite(true);
    setBanner(null);
    try {
      const result = await sendRecommendationInvitation({
        recommender_id: inviteRecommenderTarget.id,
        application_id: inviteAppId || null,
        recommendation_type: inviteType,
        purpose_note: invitePurposeNote.trim() || undefined,
        allow_reuse: inviteAllowReuse,
        is_confidential: inviteConfidential,
        student_waived_right_of_access: inviteConfidential,
        deadline_date: inviteDeadline || null,
      });
      setInviteRecommenderTarget(null);
      if (result.dispatched) {
        setBanner({
          kind: "success",
          text: t(
            "rec.invite_dispatched_success",
            "Invitation email sent to {email}. Status is now Invitation Pending."
          ).replace("{email}", inviteRecommenderTarget.email || inviteRecommenderTarget.full_name),
        });
      } else {
        setBanner({
          kind: "error",
          text:
            result.errorDetail ||
            t(
              "rec.invite_delivery_failed_honest",
              "Invitation email was NOT sent because transactional email delivery is unavailable. Status recorded as Delivery Failed."
            ),
        });
      }
      await loadAll();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not create recommendation invitation.",
      });
    } finally {
      setSendingInvite(false);
    }
  };

  const handleResend = async (inv: RecommendationInvitationRecord) => {
    setBusyInviteId(inv.id);
    setBanner(null);
    try {
      const res = await resendRecommendationInvitation(inv.id);
      if (res.dispatched) {
        setBanner({
          kind: "success",
          text: t("rec.resend_success", "Fresh invitation link sent to {name}.").replace(
            "{name}",
            inv.recommender_name
          ),
        });
      } else {
        setBanner({
          kind: "error",
          text:
            res.errorDetail ||
            t(
              "rec.invite_delivery_failed_honest",
              "Invitation email was NOT sent because transactional email delivery is unavailable. Status recorded as Delivery Failed."
            ),
        });
      }
      await loadAll();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not resend invitation.",
      });
    } finally {
      setBusyInviteId(null);
    }
  };

  const handleCancel = async (inv: RecommendationInvitationRecord) => {
    setBusyInviteId(inv.id);
    setBanner(null);
    try {
      await cancelRecommendationInvitation(inv.id);
      setBanner({
        kind: "warning",
        text: t("rec.cancelled_notice", "Invitation revoked. The previous link can no longer be used."),
      });
      await loadAll();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not cancel invitation.",
      });
    } finally {
      setBusyInviteId(null);
    }
  };

  const handleRemoveUnused = async (inv: RecommendationInvitationRecord) => {
    setBusyInviteId(inv.id);
    setBanner(null);
    try {
      await deleteRecommendationInvitation(inv.id);
      setBanner({
        kind: "success",
        text: t("rec.removed_notice", "Unused invitation removed."),
      });
      await loadAll();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not remove invitation.",
      });
    } finally {
      setBusyInviteId(null);
    }
  };

  const handleSaveAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignInviteTarget || !assignAppId || savingAssign) return;
    setSavingAssign(true);
    setBanner(null);
    try {
      await assignRecommendationToApplication({
        invitation_id: assignInviteTarget.id,
        application_id: assignAppId,
        requirement_role: assignRole,
        deadline_date: assignDeadline || null,
        require_confidential: assignRequireConfidential,
      });
      setAssignInviteTarget(null);
      setBanner({
        kind: "success",
        text: t("rec.assigned_success", "Recommendation assigned to your selected university application."),
      });
      await loadAll();
    } catch (err) {
      setBanner({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not assign recommendation.",
      });
    } finally {
      setSavingAssign(false);
    }
  };

  const statusBadge = (status: string) => {
    switch (status) {
      case "submitted":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold text-emerald-900">
            <CheckCircle2 className="w-3 h-3" />
            {t("rec.status.submitted", "Submitted")}
          </span>
        );
      case "invitation_pending":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-sky-50 border border-sky-200 px-2.5 py-0.5 text-[11px] font-bold text-sky-900">
            <Mail className="w-3 h-3" />
            {t("rec.status.invitation_pending", "Invitation Pending")}
          </span>
        );
      case "invitation_accepted":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 text-[11px] font-bold text-indigo-900">
            <ShieldCheck className="w-3 h-3" />
            {t("rec.status.invitation_accepted", "Invitation Accepted")}
          </span>
        );
      case "in_progress":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-violet-50 border border-violet-200 px-2.5 py-0.5 text-[11px] font-bold text-violet-900">
            <Clock className="w-3 h-3" />
            {t("rec.status.in_progress", "In Progress")}
          </span>
        );
      case "delivery_failed":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-red-50 border border-red-200 px-2.5 py-0.5 text-[11px] font-bold text-red-900">
            <MailWarning className="w-3 h-3" />
            {t("rec.status.delivery_failed", "Delivery Failed — Email Not Sent")}
          </span>
        );
      case "expired":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[11px] font-bold text-amber-900">
            <AlertTriangle className="w-3 h-3" />
            {t("rec.status.expired", "Expired")}
          </span>
        );
      case "cancelled":
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 border border-zinc-300 px-2.5 py-0.5 text-[11px] font-bold text-zinc-700">
            <XCircle className="w-3 h-3" />
            {t("rec.status.cancelled", "Cancelled")}
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 border border-zinc-200 px-2.5 py-0.5 text-[11px] font-bold text-zinc-700">
            {t("rec.status.not_requested", "Not Requested")}
          </span>
        );
    }
  };

  if (!isAuthenticated && !loading) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16 text-center space-y-4">
        <Lock className="w-10 h-10 text-indigo-600 mx-auto" />
        <h1 className="text-2xl font-extrabold text-zinc-900">
          {t("rec.title", "UniGlobe Recommendation Management")}
        </h1>
        <p className="text-sm text-zinc-600">
          {t("auth.sign_in_required", "Please sign in to manage your recommenders and confidential invitations.")}
        </p>
        <Link
          href="/login"
          className="inline-flex items-center rounded-xl bg-indigo-600 px-5 py-2.5 text-xs font-bold text-white"
        >
          {t("nav.sign_in", "Sign In")}
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-zinc-200 pb-6">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-[11px] font-bold text-indigo-800">
            <Users className="w-3.5 h-3.5" />
            {pathway === "transfer"
              ? t("rec.eyebrow_tr", "Transfer Student OS — Faculty, Advisor & Employer Recommendations")
              : t("rec.eyebrow_fy", "First-Year Student OS — Counselor & Secondary Teacher Recommendations")}
          </div>
          <h1
            data-testid="recommendations-dashboard-heading"
            className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900 mt-2"
          >
            {t("rec.title", "Recommendation Management")}
          </h1>
          <p className="text-sm text-zinc-600 mt-1 max-w-3xl">
            {t(
              "rec.subtitle",
              "Invite teachers, professors, counselors, and mentors through scoped one-time portal links, track real-time submission status, and reuse confidential letters across eligible applications."
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <Link
            href={dashboardHref}
            className="rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
          >
            {pathway === "transfer"
              ? t("nav.tr_dashboard", "Transfer Dashboard")
              : t("nav.fy_dashboard", "First-Year Dashboard")}
          </Link>
          <Link
            href="/documents"
            className="rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-bold text-indigo-800 hover:bg-indigo-100"
          >
            {t("vault.nav_short", "Document Vault")}
          </Link>
          <Link
            href="/applications"
            className="rounded-xl border border-zinc-200 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
          >
            {t("nav.applications", "Applications Workspace")}
          </Link>
        </div>
      </div>

      {/* Honest Email Delivery Provider Status Banner */}
      {overview && !overview.email_status.configured && (
        <div
          data-testid="rec-email-unconfigured-banner"
          className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 flex items-start gap-3"
        >
          <MailWarning className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-extrabold">
              {t("rec.email_unconfigured_title", "Transactional Email Delivery Not Configured")}
            </p>
            <p className="text-amber-900 leading-relaxed">{overview.email_status.reason}</p>
            {overview.email_status.missing_configuration.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <span className="font-bold text-[11px]">
                  {t("vault.missing_env_label", "Required configuration:")}
                </span>
                {overview.email_status.missing_configuration.map((cfg) => (
                  <code
                    key={cfg}
                    className="rounded bg-amber-100 border border-amber-300 px-2 py-0.5 text-[10px] font-mono text-amber-950"
                  >
                    {cfg}
                  </code>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Approaching Deadlines Summary Alert */}
      {overview && overview.approaching_deadlines_count > 0 && (
        <div
          data-testid="rec-approaching-deadlines-banner"
          className="rounded-2xl border border-orange-200 bg-orange-50 p-3.5 text-xs text-orange-950 flex items-center gap-2.5"
        >
          <Calendar className="w-4 h-4 text-orange-700 shrink-0" />
          <span className="font-bold">
            {t(
              "rec.approaching_deadlines_notice",
              "{count} open recommendation request(s) have a deadline within the next 14 days."
            ).replace("{count}", String(overview.approaching_deadlines_count))}
          </span>
        </div>
      )}

      {banner && (
        <div
          role="status"
          data-testid="rec-status-banner"
          className={`rounded-xl border p-3.5 text-xs font-medium flex items-center justify-between gap-3 ${
            banner.kind === "error"
              ? "border-red-200 bg-red-50 text-red-950"
              : banner.kind === "warning"
                ? "border-amber-200 bg-amber-50 text-amber-950"
                : "border-emerald-200 bg-emerald-50 text-emerald-950"
          }`}
        >
          <span>{banner.text}</span>
          <button type="button" onClick={() => setBanner(null)} className="text-[11px] font-bold underline">
            {t("common.dismiss", "Dismiss")}
          </button>
        </div>
      )}

      {/* Add Recommender Form */}
      <form
        onSubmit={handleAddRecommender}
        data-testid="add-recommender-form"
        className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-4"
      >
        <div className="flex items-center gap-2 border-b border-zinc-100 pb-3">
          <UserPlus className="w-4 h-4 text-indigo-600" />
          <h2 className="text-sm font-extrabold text-zinc-900">
            {t("rec.add_recommender_heading", "Add Recommender to Your Directory")}
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <div>
            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
              {t("rec.full_name_label", "Recommender Full Name")} *
            </label>
            <input
              type="text"
              required
              data-testid="rec-fullname-input"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder={
                pathway === "transfer"
                  ? "e.g. Prof. Jean-Baptiste Pierre"
                  : "e.g. Mme. Marie-Claire Auguste"
              }
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
              {t("rec.email_label", "Official Email Address")} *
            </label>
            <input
              type="email"
              required
              data-testid="rec-email-input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="professor@university.edu"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
              {t("rec.role_type_label", "Recommender Role")} *
            </label>
            <select
              data-testid="rec-type-select"
              value={recType}
              onChange={(e) => setRecType(e.target.value)}
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            >
              {(overview?.recommendation_types || []).map((rt) => (
                <option key={rt.id} value={rt.id}>
                  {rt.is_pathway_priority ? "★ " : ""}
                  {t(rt.label_key, rt.default_label)}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
              {t("rec.organization_label", "School / University / Organization")}
            </label>
            <input
              type="text"
              data-testid="rec-org-input"
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              placeholder={
                pathway === "transfer"
                  ? "e.g. Miami Dade College / Université d'État d'Haïti"
                  : "e.g. Collège Saint-Louis de Bourdon"
              }
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
              {t("rec.title_subject_label", "Title / Department / Subject")}
            </label>
            <input
              type="text"
              data-testid="rec-title-input"
              value={titleOrSubject}
              onChange={(e) => setTitleOrSubject(e.target.value)}
              placeholder="e.g. Chair of Mathematics / Guidance Counselor"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
              {t("rec.relationship_label", "Relationship to Applicant")}
            </label>
            <input
              type="text"
              data-testid="rec-relationship-input"
              value={relationshipDesc}
              onChange={(e) => setRelationshipDesc(e.target.value)}
              placeholder="e.g. Calculus II Professor (2025–2026)"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button
            type="submit"
            data-testid="rec-add-submit-btn"
            disabled={savingRecommender || !fullName.trim() || !email.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
          >
            {savingRecommender ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />}
            <span>{t("rec.add_and_invite_btn", "Save Recommender & Prepare Invitation")}</span>
          </button>
        </div>
      </form>

      {/* Saved Recommenders Directory Quick Strip */}
      {overview && overview.recommenders.length > 0 && (
        <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-3">
          <h2 className="text-xs font-extrabold uppercase tracking-wider text-zinc-600">
            {t("rec.directory_heading", "Your Saved Recommenders")} ({overview.recommenders.length})
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {overview.recommenders.map((rec) => (
              <div
                key={rec.id}
                data-testid={`recommender-card-${rec.id}`}
                className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 flex items-start justify-between gap-3 text-xs"
              >
                <div className="space-y-0.5 min-w-0">
                  <p className="font-extrabold text-zinc-900 truncate">{rec.full_name}</p>
                  <p className="text-zinc-600 truncate">{rec.email}</p>
                  {rec.institution_or_organization && (
                    <p className="text-[11px] text-zinc-500 truncate">{rec.institution_or_organization}</p>
                  )}
                </div>
                <button
                  type="button"
                  data-testid={`open-invite-modal-btn-${rec.id}`}
                  onClick={() => {
                    setInviteRecommenderTarget(rec);
                    setInviteType(rec.recommender_type || "academic_teacher");
                    setInviteAppId("");
                    setInvitePurposeNote("");
                    setInviteDeadline("");
                    setInviteAllowReuse(true);
                    setInviteConfidential(true);
                  }}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-[11px] font-bold text-white hover:bg-indigo-700 shrink-0"
                >
                  <Send className="w-3 h-3" />
                  <span>{t("rec.invite_btn", "Invite")}</span>
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Active & Historical Recommendation Invitations */}
      <div className="space-y-4">
        <h2 className="text-sm font-extrabold text-zinc-900">
          {t("rec.invitations_heading", "Recommendation Requests & Status Tracking")} (
          {overview?.invitations.length || 0})
        </h2>

        {loading ? (
          <div className="rounded-2xl border border-zinc-200 bg-white p-12 text-center text-xs text-zinc-500 flex items-center justify-center gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-indigo-600" />
            <span>{t("rec.loading", "Loading recommendation requests...")}</span>
          </div>
        ) : !overview || overview.invitations.length === 0 ? (
          <div
            data-testid="rec-empty-invitations"
            className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center space-y-2"
          >
            <Users className="w-9 h-9 text-zinc-300 mx-auto" />
            <p className="text-sm font-bold text-zinc-900">
              {t("rec.empty_title", "No recommendation invitations sent yet")}
            </p>
            <p className="text-xs text-zinc-500 max-w-md mx-auto">
              {t(
                "rec.empty_desc",
                "Add a teacher, counselor, professor, or advisor above to send a scoped recommendation portal invitation."
              )}
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {overview.invitations.map((inv) => {
              const canResend = ["invitation_pending", "invitation_accepted", "in_progress", "delivery_failed", "expired"].includes(inv.status);
              const canCancel = ["invitation_pending", "invitation_accepted", "in_progress", "delivery_failed"].includes(inv.status);
              const canRemove = !inv.has_submission && ["not_requested", "delivery_failed", "cancelled", "expired"].includes(inv.status);
              const canAssign = inv.status !== "cancelled" && applications.length > 0;
              const isBusy = busyInviteId === inv.id;

              return (
                <div
                  key={inv.id}
                  data-testid={`invitation-card-${inv.id}`}
                  className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-4"
                >
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-base font-extrabold text-zinc-900">{inv.recommender_name}</h3>
                        {statusBadge(inv.status)}
                        {inv.is_confidential ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-zinc-900 px-2.5 py-0.5 text-[10px] font-bold text-white">
                            <Lock className="w-2.5 h-2.5" />
                            {t("rec.confidential_sealed_badge", "Confidential (Access Waived)")}
                          </span>
                        ) : (
                          <span className="rounded-full bg-zinc-100 border border-zinc-200 px-2.5 py-0.5 text-[10px] font-semibold text-zinc-700">
                            {t("rec.non_confidential_badge", "Non-Confidential")}
                          </span>
                        )}
                        {inv.allow_reuse && (
                          <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-bold text-indigo-800">
                            {t("rec.reusable_badge", "Reusable")}
                          </span>
                        )}
                      </div>

                      <p className="text-xs text-zinc-600">
                        {inv.recommender_email}
                        {inv.recommender_title ? ` • ${inv.recommender_title}` : ""}
                        {inv.recommender_organization ? ` • ${inv.recommender_organization}` : ""}
                      </p>

                      <div className="flex flex-wrap items-center gap-3 text-[11px] text-zinc-500 pt-0.5">
                        <span>
                          {t("rec.type_prefix", "Role")}:{" "}
                          <strong className="text-zinc-800">{inv.recommendation_type.replace(/_/g, " ")}</strong>
                        </span>
                        {inv.deadline_date && (
                          <span
                            className={
                              inv.days_until_deadline !== null &&
                              inv.days_until_deadline !== undefined &&
                              inv.days_until_deadline <= 14 &&
                              inv.status !== "submitted"
                                ? "font-bold text-orange-800"
                                : ""
                            }
                          >
                            {t("rec.deadline_prefix", "Deadline")}: {inv.deadline_date}
                          </span>
                        )}
                        {inv.confirmation_code && (
                          <span className="font-mono font-bold text-emerald-800">
                            {t("rec.confirmation_prefix", "Confirmation")}: {inv.confirmation_code}
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Invitation Action Buttons */}
                    <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                      {canAssign && (
                        <button
                          type="button"
                          data-testid={`assign-rec-btn-${inv.id}`}
                          onClick={() => {
                            setAssignInviteTarget(inv);
                            setAssignAppId(applications[0]?.id || "");
                            setAssignRole(inv.recommendation_type);
                            setAssignDeadline(inv.deadline_date || "");
                            setAssignRequireConfidential(inv.is_confidential);
                          }}
                          className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 border border-indigo-200 px-3 py-1.5 text-xs font-bold text-indigo-800 hover:bg-indigo-100"
                        >
                          <Link2 className="w-3.5 h-3.5" />
                          <span>{t("rec.assign_app_btn", "Assign to Application")}</span>
                        </button>
                      )}

                      {canResend && (
                        <button
                          type="button"
                          disabled={isBusy}
                          data-testid={`resend-rec-btn-${inv.id}`}
                          onClick={() => handleResend(inv)}
                          className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-bold text-zinc-800 hover:bg-zinc-50 disabled:opacity-50"
                        >
                          <RefreshCw className={`w-3.5 h-3.5 ${isBusy ? "animate-spin" : ""}`} />
                          <span>{t("rec.resend_btn", "Resend")}</span>
                        </button>
                      )}

                      {canCancel && (
                        <button
                          type="button"
                          disabled={isBusy}
                          data-testid={`cancel-rec-btn-${inv.id}`}
                          onClick={() => handleCancel(inv)}
                          className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50 disabled:opacity-50"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          <span>{t("common.cancel", "Cancel")}</span>
                        </button>
                      )}

                      {canRemove && (
                        <button
                          type="button"
                          disabled={isBusy}
                          data-testid={`remove-rec-btn-${inv.id}`}
                          onClick={() => handleRemoveUnused(inv)}
                          aria-label={t("rec.remove_unused_btn", "Remove unused invitation")}
                          className="rounded-lg border border-zinc-200 bg-white p-1.5 text-zinc-500 hover:text-red-700"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Honest Delivery Failure Diagnostic Row */}
                  {inv.status === "delivery_failed" && inv.email_delivery_error && (
                    <div
                      data-testid={`delivery-failed-detail-${inv.id}`}
                      className="rounded-xl border border-red-200 bg-red-50/80 p-3 text-xs text-red-950 flex items-start gap-2"
                    >
                      <ShieldAlert className="w-4 h-4 text-red-700 shrink-0 mt-0.5" />
                      <div>
                        <strong>{t("rec.delivery_failed_label", "Email Not Dispatched:")}</strong>{" "}
                        {inv.email_delivery_error}
                      </div>
                    </div>
                  )}

                  {/* Confidential Sealed Notice when Submitted */}
                  {inv.has_submission && inv.is_confidential && (
                    <div
                      data-testid={`confidential-sealed-notice-${inv.id}`}
                      className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 text-xs text-emerald-950 flex items-center gap-2"
                    >
                      <Lock className="w-4 h-4 text-emerald-700 shrink-0" />
                      <span>
                        {t(
                          "rec.sealed_from_student_msg",
                          "Submitted confidentially via the UniGlobe Recommender Portal. Letter contents are cryptographically sealed and cannot be viewed or edited by the student."
                        )}
                      </span>
                    </div>
                  )}

                  {/* Assigned University Applications */}
                  <div className="pt-2 border-t border-zinc-100 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5 text-xs">
                      <span className="text-[11px] font-bold text-zinc-500 mr-1">
                        {t("rec.assigned_apps_label", "Assigned Applications")} ({inv.assigned_applications.length}):
                      </span>
                      {inv.assigned_applications.length > 0 ? (
                        inv.assigned_applications.map((asgn) => (
                          <span
                            key={asgn.assignment_id}
                            data-testid={`rec-assigned-chip-${asgn.application_id}`}
                            className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-900"
                          >
                            <FileCheck2 className="w-3 h-3" />
                            <span>{asgn.institution_name}</span>
                          </span>
                        ))
                      ) : (
                        <span className="text-[11px] text-zinc-400">
                          {t("rec.no_apps_assigned_yet", "Not assigned to an application workspace yet")}
                        </span>
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() =>
                        setExpandedHistory((prev) => ({ ...prev, [inv.id]: !prev[inv.id] }))
                      }
                      className="inline-flex items-center gap-1 text-[11px] font-bold text-indigo-700 hover:underline"
                    >
                      <History className="w-3 h-3" />
                      <span>
                        {expandedHistory[inv.id]
                          ? t("rec.hide_history", "Hide Timeline")
                          : t("rec.show_history", "Status Timeline")}
                      </span>
                    </button>
                  </div>

                  {expandedHistory[inv.id] && inv.status_history.length > 0 && (
                    <div className="rounded-xl bg-zinc-50 border border-zinc-200 p-3 space-y-1.5 text-[11px]">
                      {inv.status_history.map((h) => (
                        <div key={h.id} className="flex flex-wrap items-center justify-between gap-2 text-zinc-700">
                          <div>
                            <span className="font-bold text-zinc-900">{h.to_status}</span>
                            {h.note ? ` — ${h.note}` : ""}
                          </div>
                          <span className="font-mono text-[10px] text-zinc-500">
                            {new Date(h.created_at).toISOString().slice(0, 16).replace("T", " ")}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* ===================================================================== */}
      {/* MODAL 1: SEND SCOPED RECOMMENDER INVITATION                           */}
      {/* ===================================================================== */}
      {inviteRecommenderTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <form
            onSubmit={handleSendInvitation}
            data-testid="send-rec-invitation-modal"
            className="bg-white border border-zinc-200 rounded-2xl w-full max-w-lg p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-extrabold text-zinc-900">
                  {t("rec.send_modal_title", "Send Recommender Portal Invitation")}
                </h3>
                <p className="text-xs text-zinc-500">
                  {inviteRecommenderTarget.full_name} ({inviteRecommenderTarget.email})
                </p>
              </div>
              <button
                type="button"
                onClick={() => setInviteRecommenderTarget(null)}
                className="text-zinc-400 hover:text-zinc-700"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-zinc-700 mb-1">
                  {t("rec.role_type_label", "Recommendation Type")} *
                </label>
                <select
                  value={inviteType}
                  onChange={(e) => setInviteType(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
                >
                  {(overview?.recommendation_types || []).map((rt) => (
                    <option key={rt.id} value={rt.id}>
                      {t(rt.label_key, rt.default_label)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-bold text-zinc-700 mb-1">
                  {t("rec.deadline_optional_label", "Requested Deadline (Optional)")}
                </label>
                <input
                  type="date"
                  value={inviteDeadline}
                  onChange={(e) => setInviteDeadline(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("rec.initial_app_label", "Initial University Application (Optional)")}
              </label>
              <select
                data-testid="invite-target-app-select"
                value={inviteAppId}
                onChange={(e) => setInviteAppId(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
              >
                <option value="">
                  {t("rec.reusable_pool_option", "General Reusable Recommendation (assign to multiple applications)")}
                </option>
                {applications.map((app) => (
                  <option key={app.id} value={app.id}>
                    {app.institution?.official_name || app.institution_id}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("rec.purpose_note_label", "Note to Recommender (Optional)")}
              </label>
              <textarea
                rows={3}
                data-testid="invite-purpose-note-input"
                value={invitePurposeNote}
                onChange={(e) => setInvitePurposeNote(e.target.value)}
                placeholder={t(
                  "rec.purpose_note_placeholder",
                  "Remind your teacher or professor of courses taken, research projects, or target programs..."
                )}
                className="w-full rounded-xl border border-zinc-300 p-3 text-xs text-zinc-900"
              />
            </div>

            <div className="space-y-2 rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 text-xs">
              <label className="flex items-start gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  data-testid="invite-confidential-checkbox"
                  checked={inviteConfidential}
                  onChange={(e) => setInviteConfidential(e.target.checked)}
                  className="mt-0.5"
                />
                <span>
                  <strong>{t("rec.waive_access_title", "Confidential Recommendation (Waive Right of Access):")}</strong>{" "}
                  {t(
                    "rec.waive_access_desc",
                    "I waive my right to view the submitted letter. Most universities require confidential letters, and this waiver cannot be reversed once submitted."
                  )}
                </span>
              </label>

              <label className="flex items-start gap-2 cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={inviteAllowReuse}
                  onChange={(e) => setInviteAllowReuse(e.target.checked)}
                  className="mt-0.5"
                />
                <span>
                  {t(
                    "rec.allow_reuse_label",
                    "Allow this recommendation to be reused across multiple eligible university applications in my pathway."
                  )}
                </span>
              </label>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setInviteRecommenderTarget(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-xs font-bold text-zinc-700"
              >
                {t("common.cancel", "Cancel")}
              </button>
              <button
                type="submit"
                data-testid="confirm-send-invitation-btn"
                disabled={sendingInvite}
                className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {sendingInvite ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                <span>{t("rec.send_invite_submit_btn", "Send Recommendation Invitation")}</span>
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ===================================================================== */}
      {/* MODAL 2: ASSIGN RECOMMENDATION TO ELIGIBLE UNIVERSITY APPLICATION     */}
      {/* ===================================================================== */}
      {assignInviteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs">
          <form
            onSubmit={handleSaveAssignment}
            data-testid="assign-rec-modal"
            className="bg-white border border-zinc-200 rounded-2xl w-full max-w-md p-6 shadow-2xl space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-zinc-900">
                {t("rec.assign_modal_title", "Assign Recommendation to Application")}
              </h3>
              <button type="button" onClick={() => setAssignInviteTarget(null)} className="text-zinc-400 hover:text-zinc-700">
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-xs text-zinc-600">
              <strong>{assignInviteTarget.recommender_name}</strong> ({assignInviteTarget.status})
            </p>

            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("vault.target_application_label", "University Application")} *
              </label>
              <select
                required
                data-testid="assign-rec-app-select"
                value={assignAppId}
                onChange={(e) => setAssignAppId(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs text-zinc-900"
              >
                {applications.map((app) => (
                  <option key={app.id} value={app.id}>
                    {app.institution?.official_name || app.institution_id}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-zinc-700 mb-1">
                {t("rec.role_type_label", "Requirement Role")}
              </label>
              <input
                type="text"
                value={assignRole}
                onChange={(e) => setAssignRole(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setAssignInviteTarget(null)}
                className="rounded-xl border border-zinc-300 px-4 py-2 text-xs font-bold text-zinc-700"
              >
                {t("common.cancel", "Cancel")}
              </button>
              <button
                type="submit"
                data-testid="assign-rec-save-btn"
                disabled={savingAssign || !assignAppId}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white disabled:opacity-50"
              >
                {savingAssign ? t("common.saving", "Assigning...") : t("rec.assign_app_btn", "Assign to Application")}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
