"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  FileSignature,
  FileUp,
  GraduationCap,
  Loader2,
  Lock,
  Save,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import {
  acceptScopedRecommenderPortal,
  fetchRecommenderPortalView,
  fetchScopedRecommenderPortal,
  NativeBuilderApiError,
  RecommenderPortalView,
  saveScopedRecommenderDraft,
  ScopedRecommenderPortalView,
  submitRecommenderPortalLetter,
  submitScopedUploadedRecommendation,
  submitScopedWrittenRecommendation,
  VaultApiError,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export default function ConfidentialRecommenderPortalPage() {
  const params = useParams<{ token: string }>();
  const token = typeof params?.token === "string" ? params.token : "";
  const { t } = useI18n();

  // Supports Milestone 2 Scoped Recommender Invitations + legacy workspace tokens seamlessly
  const [scopedInvite, setScopedInvite] = useState<ScopedRecommenderPortalView | null>(null);
  const [legacyInvite, setLegacyInvite] = useState<RecommenderPortalView | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Scoped acceptance & relationship verification
  const [relationshipConfirmed, setRelationshipConfirmed] = useState(false);
  const [relationshipText, setRelationshipText] = useState("");
  const [confirmIdentityBox, setConfirmIdentityBox] = useState(false);
  const [accepting, setAccepting] = useState(false);

  // Submission mode: Method A (written) or Method B (uploaded PDF/DOCX)
  const [submissionMethod, setSubmissionMethod] = useState<"written" | "upload">("written");
  const [recommenderTitle, setRecommenderTitle] = useState("");
  const [recommenderOrg, setRecommenderOrg] = useState("");
  const [letterText, setLetterText] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [signature, setSignature] = useState("");
  const [confirmAuthorship, setConfirmAuthorship] = useState(false);

  const [savingDraft, setSavingDraft] = useState(false);
  const [draftNotice, setDraftNotice] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [sealedTimestamp, setSealedTimestamp] = useState<string | null>(null);
  const [confirmationCode, setConfirmationCode] = useState<string | null>(null);

  const loadInvite = useCallback(async () => {
    if (!token) {
      setLoadError("Invalid recommender portal URL.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError(null);
    try {
      const scoped = await fetchScopedRecommenderPortal(token);
      setScopedInvite(scoped);
      setLegacyInvite(null);
      setSignature((prev) => prev || scoped.draft_recommender_signature || scoped.recommender_name || "");
      setRecommenderTitle(scoped.recommender_title || "");
      setRecommenderOrg(scoped.recommender_organization || "");
      setRelationshipText(
        scoped.draft_relationship_details || scoped.expected_relationship || ""
      );
      setLetterText(scoped.draft_letter_text || "");
      if (
        scoped.draft_relationship_confirmed ||
        scoped.status === "invitation_accepted" ||
        scoped.status === "in_progress"
      ) {
        setRelationshipConfirmed(true);
        setConfirmIdentityBox(true);
      }
      if (scoped.already_submitted) {
        setSealedTimestamp(scoped.submitted_at || new Date().toISOString());
        setConfirmationCode(scoped.confirmation_code || null);
      }
    } catch (scopedErr) {
      // Only fall back to legacy single-application token lookup when 404 Not Found
      if (scopedErr instanceof VaultApiError && (scopedErr.status === 410 || scopedErr.status === 403)) {
        setLoadError(scopedErr.message);
        setLoading(false);
        return;
      }
      try {
        const view = await fetchRecommenderPortalView(token);
        setLegacyInvite(view);
        setScopedInvite(null);
        setSignature((prev) => prev || view.recommender_name || "");
        if (view.already_submitted) {
          setSealedTimestamp(view.submitted_at || new Date().toISOString());
        }
      } catch (legacyErr) {
        setLoadError(
          scopedErr instanceof Error
            ? scopedErr.message
            : legacyErr instanceof NativeBuilderApiError || legacyErr instanceof Error
              ? legacyErr.message
              : "This recommender invitation link is invalid or has expired."
        );
      }
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadInvite();
  }, [loadInvite]);

  const handleAcceptIdentity = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scopedInvite || accepting) return;
    setSubmitError(null);
    if (!confirmIdentityBox) {
      setSubmitError(t("rec_portal.err_confirm_identity", "Please confirm that you are the invited recommender."));
      return;
    }
    if (relationshipText.trim().length < 3) {
      setSubmitError(
        t("rec_portal.err_relationship_required", "Please confirm your academic or professional relationship with the applicant.")
      );
      return;
    }
    setAccepting(true);
    try {
      await acceptScopedRecommenderPortal(token, {
        confirm_identity: true,
        confirmed_relationship: relationshipText.trim(),
      });
      setRelationshipConfirmed(true);
      setScopedInvite((prev) => (prev ? { ...prev, status: "invitation_accepted" } : prev));
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not confirm identity.");
    } finally {
      setAccepting(false);
    }
  };

  const handleSaveDraft = async () => {
    if (!scopedInvite || savingDraft) return;
    setSavingDraft(true);
    setSubmitError(null);
    setDraftNotice(null);
    try {
      const res = await saveScopedRecommenderDraft(token, {
        confirmed_relationship: relationshipText.trim() || undefined,
        letter_text: letterText || undefined,
        recommender_signature: signature.trim() || undefined,
      });
      setScopedInvite(res);
      setDraftNotice(
        t("rec_portal.draft_saved_at", "Draft saved ({ts}). Opening or saving a draft does not submit your recommendation.").replace(
          "{ts}",
          new Date().toLocaleTimeString()
        )
      );
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not save draft.");
    } finally {
      setSavingDraft(false);
    }
  };

  const handleScopedSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scopedInvite || submitting) return;
    setSubmitError(null);

    if (relationshipText.trim().length < 3) {
      setSubmitError(
        t("rec_portal.err_relationship_required", "Please confirm your relationship with the applicant.")
      );
      return;
    }
    if (signature.trim().length < 2) {
      setSubmitError(t("rec_portal.err_signature_required", "Please enter your full name as an electronic signature."));
      return;
    }
    if (!confirmAuthorship) {
      setSubmitError(
        t("rec_portal.err_authorship_required", "Please confirm original authorship before sealing and submitting.")
      );
      return;
    }

    setSubmitting(true);
    try {
      if (submissionMethod === "upload") {
        if (!uploadFile) {
          setSubmitError(t("rec_portal.err_file_required", "Please select a PDF or DOCX letter file to upload."));
          setSubmitting(false);
          return;
        }
        const res = await submitScopedUploadedRecommendation(token, {
          file: uploadFile,
          confirmed_relationship: relationshipText.trim(),
          recommender_signature: signature.trim(),
          confirm_original_authorship: true,
          letter_text: letterText.trim() || undefined,
          recommender_title: recommenderTitle.trim() || undefined,
          recommender_organization: recommenderOrg.trim() || undefined,
        });
        setLetterText("");
        setUploadFile(null);
        setSealedTimestamp(res.submitted_at);
        setConfirmationCode(res.confirmation_code);
        setScopedInvite((prev) =>
          prev
            ? {
                ...prev,
                already_submitted: true,
                submitted_at: res.submitted_at,
                confirmation_code: res.confirmation_code,
              }
            : prev
        );
      } else {
        if (letterText.trim().length < 40) {
          setSubmitError(
            t("rec_portal.err_letter_min_len", "Please provide a complete recommendation letter (at least 40 characters).")
          );
          setSubmitting(false);
          return;
        }
        const res = await submitScopedWrittenRecommendation(token, {
          confirmed_relationship: relationshipText.trim(),
          letter_text: letterText.trim(),
          recommender_title: recommenderTitle.trim() || undefined,
          recommender_organization: recommenderOrg.trim() || undefined,
          recommender_signature: signature.trim(),
          confirm_original_authorship: true,
        });
        setLetterText("");
        setSealedTimestamp(res.submitted_at);
        setConfirmationCode(res.confirmation_code);
        setScopedInvite((prev) =>
          prev
            ? {
                ...prev,
                already_submitted: true,
                submitted_at: res.submitted_at,
                confirmation_code: res.confirmation_code,
              }
            : prev
        );
      }
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not submit confidential recommendation.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleLegacySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting || !legacyInvite) return;
    setSubmitError(null);

    if (letterText.trim().length < 40) {
      setSubmitError("Please provide a complete recommendation letter (at least 40 characters).");
      return;
    }
    if (signature.trim().length < 2) {
      setSubmitError("Please enter your full name as an electronic signature.");
      return;
    }
    if (!confirmAuthorship) {
      setSubmitError("Please confirm original authorship before sealing and submitting your letter.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await submitRecommenderPortalLetter(token, {
        letter_text: letterText.trim(),
        recommender_signature: signature.trim(),
        confirm_original_authorship: true,
      });
      setLetterText("");
      setSealedTimestamp(res.submitted_at);
      setLegacyInvite((prev) => (prev ? { ...prev, already_submitted: true, submitted_at: res.submitted_at } : prev));
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not submit confidential recommendation.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <Loader2 className="mx-auto h-7 w-7 animate-spin text-indigo-600" />
        <p className="mt-3 text-sm font-medium text-zinc-600">
          {t("rec_portal.verifying_link", "Verifying isolated recommender invitation...")}
        </p>
      </div>
    );
  }

  if (loadError || (!scopedInvite && !legacyInvite)) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <div
          role="alert"
          data-testid="recommender-portal-error"
          className="rounded-3xl border border-red-200 bg-red-50 p-8 text-center space-y-3"
        >
          <AlertCircle className="mx-auto h-8 w-8 text-red-600" />
          <h1 className="text-lg font-extrabold text-red-950">
            {t("rec_portal.unavailable_title", "Recommender Invitation Unavailable")}
          </h1>
          <p className="text-xs text-red-900 leading-relaxed">
            {loadError || "This link is invalid, cancelled, or expired. Ask the applicant to send a fresh invitation."}
          </p>
          <div className="pt-2">
            <Link
              href="/"
              className="inline-flex items-center rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
            >
              {t("rec_portal.return_home", "Return to UniGlobe Home")}
            </Link>
          </div>
        </div>
      </div>
    );
  }

  // Render Milestone 2 Scoped Recommender Portal
  if (scopedInvite) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6 space-y-6">
        <div className="rounded-3xl border border-indigo-200 bg-gradient-to-r from-indigo-50 via-white to-slate-50 p-6 sm:p-8 shadow-2xs">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-3 py-1 text-xs font-bold text-indigo-900">
            <Lock className="h-3.5 w-3.5" />
            <span>{t("rec_portal.title", "UniGlobe Confidential Recommender Portal")}</span>
          </div>
          <h1
            data-testid="recommender-portal-heading"
            className="mt-3 text-2xl font-extrabold text-zinc-950"
          >
            {t("rec_portal.heading_for", "Letter of Recommendation for {student}").replace(
              "{student}",
              scopedInvite.student_display_name
            )}
          </h1>
          <p className="mt-1.5 text-xs text-zinc-600 leading-relaxed">
            {scopedInvite.target_institution_name ? (
              <>
                {t("rec_portal.target_inst", "Target Institution")}:{" "}
                <strong className="text-zinc-900">{scopedInvite.target_institution_name}</strong> •{" "}
              </>
            ) : null}
            {t("rec_portal.pathway_label", "Pathway")}:{" "}
            <strong className="text-zinc-900">
              {scopedInvite.applicant_pathway === "transfer"
                ? t("rec_portal.pathway_tr", "Transfer Undergraduate Admission")
                : t("rec_portal.pathway_fy", "First-Year Undergraduate Admission")}
            </strong>{" "}
            • {t("rec_portal.role_label", "Role")}:{" "}
            <strong className="text-zinc-900">{scopedInvite.recommendation_type.replace(/_/g, " ")}</strong>
            {scopedInvite.deadline_date ? ` • Deadline: ${scopedInvite.deadline_date}` : ""}
          </p>

          <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-3.5 text-xs text-emerald-950 flex items-start gap-2.5">
            <ShieldCheck className="h-4 w-4 text-emerald-700 shrink-0 mt-0.5" />
            <div>
              <strong>{t("rec_portal.isolated_access_title", "Scoped Token & Strict Confidentiality:")}</strong>{" "}
              {scopedInvite.is_confidential
                ? t(
                    "rec_portal.confidential_notice",
                    "The applicant has waived their right of access. Your recommendation will be cryptographically sealed upon submission and can never be viewed or edited by the student."
                  )
                : t(
                    "rec_portal.non_confidential_notice",
                    "Your signed submission will be recorded immutably and cannot be edited by the student."
                  )}
            </div>
          </div>
        </div>

        {scopedInvite.already_submitted || sealedTimestamp ? (
          <div
            data-testid="recommender-sealed-confirmation"
            className="rounded-3xl border border-emerald-200 bg-white p-8 text-center shadow-2xs space-y-3"
          >
            <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
            <h2 className="text-xl font-extrabold text-zinc-950">
              {t("rec_portal.sealed_title", "Recommendation Sealed & Submitted")}
            </h2>
            <p className="text-xs text-zinc-600 max-w-lg mx-auto leading-relaxed">
              {t(
                "rec_portal.sealed_body",
                "Thank you, {recommender}. Your recommendation for {student} has been recorded and sealed."
              )
                .replace("{recommender}", scopedInvite.recommender_name)
                .replace("{student}", scopedInvite.student_display_name)}
            </p>
            {confirmationCode && (
              <div
                data-testid="recommender-confirmation-code"
                className="inline-block rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-2 text-xs font-mono font-extrabold text-emerald-900"
              >
                Confirmation Reference: {confirmationCode}
              </div>
            )}
            {sealedTimestamp && (
              <p className="text-[11px] font-mono text-zinc-500">
                Sealed timestamp: {sealedTimestamp}
              </p>
            )}
          </div>
        ) : !relationshipConfirmed ? (
          /* STEP 1: VERIFY IDENTITY & CONFIRM RELATIONSHIP */
          <form
            onSubmit={handleAcceptIdentity}
            data-testid="recommender-accept-step"
            className="rounded-3xl border border-zinc-200 bg-white p-6 sm:p-8 shadow-2xs space-y-5"
          >
            <div className="flex items-center gap-2.5 border-b border-zinc-100 pb-4">
              <UserCheck className="h-5 w-5 text-indigo-600" />
              <div>
                <h2 className="text-sm font-extrabold text-zinc-900">
                  {t("rec_portal.step1_title", "Step 1 — Verify Your Identity & Relationship")}
                </h2>
                <p className="text-xs text-zinc-500">
                  Invited Recommender: <strong>{scopedInvite.recommender_name}</strong>
                  {scopedInvite.recommender_organization ? ` • ${scopedInvite.recommender_organization}` : ""}
                </p>
              </div>
            </div>

            {scopedInvite.purpose_note && (
              <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 text-xs text-zinc-700">
                <strong>{t("rec_portal.applicant_note", "Note from Applicant:")}</strong>{" "}
                {scopedInvite.purpose_note}
              </div>
            )}

            {submitError && (
              <div
                role="alert"
                className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900 flex items-center gap-2"
              >
                <AlertCircle className="h-4 w-4 text-red-600 shrink-0" />
                <span>{submitError}</span>
              </div>
            )}

            <div>
              <label className="block text-xs font-bold text-zinc-800 mb-1.5">
                {t("rec_portal.relationship_label", "Your Academic or Professional Relationship with the Applicant")} *
              </label>
              <input
                type="text"
                required
                data-testid="recommender-relationship-input"
                value={relationshipText}
                onChange={(e) => setRelationshipText(e.target.value)}
                placeholder="e.g. Taught student in AP Calculus / Organic Chemistry I (2025–2026)"
                className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-xs text-zinc-900"
              />
            </div>

            <label className="flex items-start gap-2.5 rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 text-xs text-zinc-800 cursor-pointer">
              <input
                type="checkbox"
                data-testid="recommender-confirm-identity-checkbox"
                checked={confirmIdentityBox}
                onChange={(e) => setConfirmIdentityBox(e.target.checked)}
                className="mt-0.5"
              />
              <span>
                {t(
                  "rec_portal.confirm_identity_label",
                  "I confirm that I am {name} and that I agree to provide an authentic recommendation for {student}."
                )
                  .replace("{name}", scopedInvite.recommender_name)
                  .replace("{student}", scopedInvite.student_display_name)}
              </span>
            </label>

            <button
              type="submit"
              data-testid="recommender-accept-btn"
              disabled={accepting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {accepting ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserCheck className="h-4 w-4" />}
              <span>{t("rec_portal.accept_continue_btn", "Accept Invitation & Continue to Recommendation")}</span>
            </button>
          </form>
        ) : (
          /* STEP 2: WRITTEN RECOMMENDATION (METHOD A) OR UPLOADED LETTER (METHOD B) */
          <form
            onSubmit={handleScopedSubmit}
            data-testid="recommender-portal-form"
            className="rounded-3xl border border-zinc-200 bg-white p-6 sm:p-8 shadow-2xs space-y-5"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-zinc-100 pb-4">
              <div className="flex items-center gap-2">
                <GraduationCap className="h-5 w-5 text-indigo-600" />
                <div>
                  <h2 className="text-sm font-bold text-zinc-900">
                    {scopedInvite.recommender_name}
                  </h2>
                  <p className="text-xs text-zinc-500">{relationshipText}</p>
                </div>
              </div>

              {/* Method A vs Method B Switch */}
              <div className="inline-flex rounded-xl border border-zinc-200 bg-zinc-50 p-1">
                <button
                  type="button"
                  data-testid="method-written-tab"
                  onClick={() => setSubmissionMethod("written")}
                  className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                    submissionMethod === "written" ? "bg-zinc-900 text-white" : "text-zinc-600"
                  }`}
                >
                  {t("rec_portal.method_written", "Written Form")}
                </button>
                <button
                  type="button"
                  data-testid="method-upload-tab"
                  onClick={() => setSubmissionMethod("upload")}
                  className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                    submissionMethod === "upload" ? "bg-zinc-900 text-white" : "text-zinc-600"
                  }`}
                >
                  {t("rec_portal.method_upload", "Upload Letter (PDF / DOCX)")}
                </button>
              </div>
            </div>

            {draftNotice && (
              <div
                role="status"
                data-testid="recommender-draft-notice"
                className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-900"
              >
                {draftNotice}
              </div>
            )}

            {submitError && (
              <div
                role="alert"
                data-testid="recommender-submit-error"
                className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900 flex items-center gap-2"
              >
                <AlertCircle className="h-4 w-4 text-red-600 shrink-0" />
                <span>{submitError}</span>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-zinc-800 mb-1">
                  {t("rec_portal.your_title_label", "Your Official Title")}
                </label>
                <input
                  type="text"
                  value={recommenderTitle}
                  onChange={(e) => setRecommenderTitle(e.target.value)}
                  placeholder="e.g. Associate Professor of Computer Science"
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-zinc-800 mb-1">
                  {t("rec_portal.your_org_label", "Institution / Organization")}
                </label>
                <input
                  type="text"
                  value={recommenderOrg}
                  onChange={(e) => setRecommenderOrg(e.target.value)}
                  placeholder="e.g. Lycée Alexandre Pétion / Miami Dade College"
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                />
              </div>
            </div>

            {submissionMethod === "written" ? (
              <div>
                <label
                  htmlFor="recommender-letter-text"
                  className="block text-xs font-bold text-zinc-800 mb-1.5"
                >
                  {t("rec_portal.letter_label", "Confidential Evaluation & Letter of Recommendation")} *
                </label>
                <textarea
                  id="recommender-letter-text"
                  data-testid="recommender-letter-textarea"
                  rows={11}
                  value={letterText}
                  onChange={(e) => setLetterText(e.target.value)}
                  placeholder="Write or paste your formal recommendation letter evaluating the applicant's academic preparation, intellectual curiosity, character, and readiness..."
                  className="w-full rounded-2xl border border-zinc-300 bg-white p-3.5 text-xs text-zinc-900 leading-relaxed focus:border-indigo-600 focus:outline-hidden"
                />
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-zinc-500">
                  <span>{letterText.trim().length} characters (minimum 40 characters)</span>
                  <button
                    type="button"
                    data-testid="recommender-save-draft-btn"
                    disabled={savingDraft}
                    onClick={handleSaveDraft}
                    className="inline-flex items-center gap-1 font-bold text-indigo-700 hover:underline"
                  >
                    <Save className="h-3.5 w-3.5" />
                    <span>{savingDraft ? "Saving..." : t("rec_portal.save_draft_btn", "Save Progress Draft")}</span>
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                {!scopedInvite.uploads_enabled ? (
                  <div
                    data-testid="recommender-upload-disabled-notice"
                    className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950"
                  >
                    <strong>{t("doc.fail_closed_title", "File Upload Currently Disabled:")}</strong>{" "}
                    {scopedInvite.upload_guard_notice ||
                      "Private encrypted storage and ClamAV scanning are currently disabled. Please use the Written Form tab to submit your sealed letter."}
                  </div>
                ) : (
                  <div>
                    <label className="block text-xs font-bold text-zinc-800 mb-1.5">
                      {t("rec_portal.upload_file_label", "Official Signed Letter (PDF or DOCX)")} *
                    </label>
                    <input
                      type="file"
                      data-testid="recommender-letter-file-input"
                      accept=".pdf,.docx"
                      onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                    />
                  </div>
                )}

                <div>
                  <label className="block text-xs font-bold text-zinc-800 mb-1">
                    {t("rec_portal.optional_cover_note", "Optional Summary Note")}
                  </label>
                  <textarea
                    rows={3}
                    value={letterText}
                    onChange={(e) => setLetterText(e.target.value)}
                    placeholder="Optional brief summary accompanying your uploaded letterhead PDF/DOCX..."
                    className="w-full rounded-xl border border-zinc-300 bg-white p-3 text-xs text-zinc-900"
                  />
                </div>
              </div>
            )}

            <div>
              <label
                htmlFor="recommender-signature"
                className="block text-xs font-bold text-zinc-800 mb-1.5"
              >
                {t("rec_portal.signature_label", "Electronic Signature (Full Name & Title)")} *
              </label>
              <input
                id="recommender-signature"
                data-testid="recommender-signature-input"
                type="text"
                value={signature}
                onChange={(e) => setSignature(e.target.value)}
                placeholder="e.g. Prof. Marie-Claire Jean, Chair of Mathematics"
                className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-xs text-zinc-900 focus:border-indigo-600 focus:outline-hidden"
              />
            </div>

            <label className="flex items-start gap-2.5 rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 text-xs text-zinc-800 cursor-pointer">
              <input
                type="checkbox"
                data-testid="recommender-authorship-checkbox"
                checked={confirmAuthorship}
                onChange={(e) => setConfirmAuthorship(e.target.checked)}
                className="mt-0.5 rounded border-zinc-300 text-indigo-600"
              />
              <span>
                {t(
                  "rec_portal.authorship_cert_label",
                  "I certify that I am the named recommender, that this evaluation is my own authentic assessment of {student}, and I understand this submission will be permanently sealed."
                ).replace("{student}", scopedInvite.student_display_name)}
              </span>
            </label>

            <button
              type="submit"
              data-testid="recommender-submit-btn"
              disabled={submitting || (submissionMethod === "upload" && !scopedInvite.uploads_enabled)}
              className="w-full inline-flex items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3 text-xs font-bold text-white shadow-2xs hover:bg-indigo-700 disabled:opacity-50"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : submissionMethod === "upload" ? (
                <FileUp className="h-4 w-4" />
              ) : (
                <FileSignature className="h-4 w-4" />
              )}
              <span>
                {submitting
                  ? t("rec_portal.submitting_btn", "Scanning, Sealing & Submitting...")
                  : t("rec_portal.submit_btn", "Submit Sealed Confidential Recommendation")}
              </span>
            </button>
          </form>
        )}
      </div>
    );
  }

  // Legacy single-application token fallback
  const invite = legacyInvite!;
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 sm:px-6 space-y-6">
      <div className="rounded-3xl border border-indigo-200 bg-gradient-to-r from-indigo-50 via-white to-slate-50 p-6 sm:p-8 shadow-2xs">
        <div className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-3 py-1 text-xs font-bold text-indigo-900">
          <Lock className="h-3.5 w-3.5" />
          <span>{t("rec_portal.title", "UniGlobe Confidential Recommender Portal")}</span>
        </div>
        <h1
          data-testid="recommender-portal-heading"
          className="mt-3 text-2xl font-extrabold text-zinc-950"
        >
          Official Letter of Recommendation for {invite.student_display_name}
        </h1>
        <p className="mt-1.5 text-xs text-zinc-600 leading-relaxed">
          Target Institution: <strong className="text-zinc-900">{invite.institution_name}</strong> •
          Pathway:{" "}
          <strong className="text-zinc-900">
            {invite.applicant_pathway === "transfer" ? "Transfer Admission" : "First-Year Undergraduate Admission"}
          </strong>{" "}
          • Role: <strong className="text-zinc-900">{invite.requirement_role}</strong>
        </p>
      </div>

      {invite.already_submitted || sealedTimestamp ? (
        <div
          data-testid="recommender-sealed-confirmation"
          className="rounded-3xl border border-emerald-200 bg-white p-8 text-center shadow-2xs space-y-3"
        >
          <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
          <h2 className="text-xl font-extrabold text-zinc-950">
            Confidential Recommendation Sealed &amp; Recorded
          </h2>
          {sealedTimestamp && (
            <p className="text-[11px] font-mono text-zinc-500">
              Sealed timestamp: {sealedTimestamp}
            </p>
          )}
        </div>
      ) : (
        <form
          onSubmit={handleLegacySubmit}
          data-testid="recommender-portal-form"
          className="rounded-3xl border border-zinc-200 bg-white p-6 sm:p-8 shadow-2xs space-y-5"
        >
          {submitError && (
            <div
              role="alert"
              data-testid="recommender-submit-error"
              className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-900 flex items-center gap-2"
            >
              <AlertCircle className="h-4 w-4 text-red-600 shrink-0" />
              <span>{submitError}</span>
            </div>
          )}

          <div>
            <label htmlFor="recommender-letter-text" className="block text-xs font-bold text-zinc-800 mb-1.5">
              Confidential Evaluation &amp; Letter of Recommendation *
            </label>
            <textarea
              id="recommender-letter-text"
              data-testid="recommender-letter-textarea"
              rows={11}
              value={letterText}
              onChange={(e) => setLetterText(e.target.value)}
              className="w-full rounded-2xl border border-zinc-300 bg-white p-3.5 text-xs text-zinc-900"
            />
          </div>

          <div>
            <label htmlFor="recommender-signature" className="block text-xs font-bold text-zinc-800 mb-1.5">
              Electronic Signature (Full Name &amp; Title) *
            </label>
            <input
              id="recommender-signature"
              data-testid="recommender-signature-input"
              type="text"
              value={signature}
              onChange={(e) => setSignature(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-xs text-zinc-900"
            />
          </div>

          <label className="flex items-start gap-2.5 rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 text-xs text-zinc-800 cursor-pointer">
            <input
              type="checkbox"
              data-testid="recommender-authorship-checkbox"
              checked={confirmAuthorship}
              onChange={(e) => setConfirmAuthorship(e.target.checked)}
              className="mt-0.5"
            />
            <span>
              I certify that I am the named recommender and that this letter will be sealed upon submission.
            </span>
          </label>

          <button
            type="submit"
            data-testid="recommender-submit-btn"
            disabled={submitting}
            className="w-full inline-flex items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3 text-xs font-bold text-white"
          >
            <FileSignature className="h-4 w-4" />
            <span>Submit Sealed Confidential Recommendation</span>
          </button>
        </form>
      )}
    </div>
  );
}
