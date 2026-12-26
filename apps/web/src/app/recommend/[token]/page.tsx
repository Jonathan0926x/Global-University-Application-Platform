"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  FileSignature,
  GraduationCap,
  Loader2,
  Lock,
  ShieldCheck,
} from "lucide-react";
import {
  fetchRecommenderPortalView,
  NativeBuilderApiError,
  RecommenderPortalView,
  submitRecommenderPortalLetter,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export default function ConfidentialRecommenderPortalPage() {
  const params = useParams<{ token: string }>();
  const token = typeof params?.token === "string" ? params.token : "";
  const { t } = useI18n();

  const [invite, setInvite] = useState<RecommenderPortalView | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [letterText, setLetterText] = useState("");
  const [signature, setSignature] = useState("");
  const [confirmAuthorship, setConfirmAuthorship] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [sealedTimestamp, setSealedTimestamp] = useState<string | null>(null);

  const loadInvite = useCallback(async () => {
    if (!token) {
      setLoadError("Invalid recommender portal URL.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError(null);
    try {
      const view = await fetchRecommenderPortalView(token);
      setInvite(view);
      setSignature((prev) => prev || view.recommender_name || "");
      if (view.already_submitted) {
        setSealedTimestamp(view.submitted_at || new Date().toISOString());
      }
    } catch (err) {
      setLoadError(
        err instanceof NativeBuilderApiError || err instanceof Error
          ? err.message
          : "This recommender invitation link is invalid or has expired."
      );
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    loadInvite();
  }, [loadInvite]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting || !invite) return;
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
      setInvite((prev) => (prev ? { ...prev, already_submitted: true, submitted_at: res.submitted_at } : prev));
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Could not submit confidential recommendation."
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <Loader2 className="mx-auto h-7 w-7 animate-spin text-indigo-600" />
        <p className="mt-3 text-sm font-medium text-zinc-600">
          Verifying isolated recommender invitation...
        </p>
      </div>
    );
  }

  if (loadError || !invite) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <div
          role="alert"
          data-testid="recommender-portal-error"
          className="rounded-3xl border border-red-200 bg-red-50 p-8 text-center space-y-3"
        >
          <AlertCircle className="mx-auto h-8 w-8 text-red-600" />
          <h1 className="text-lg font-extrabold text-red-950">
            Recommender Invitation Unavailable
          </h1>
          <p className="text-xs text-red-900 leading-relaxed">
            {loadError || "This link is invalid or has expired. Ask the applicant to generate a fresh invitation link."}
          </p>
          <div className="pt-2">
            <Link
              href="/"
              className="inline-flex items-center rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
            >
              Return to UniGlobe Home
            </Link>
          </div>
        </div>
      </div>
    );
  }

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

        <div className="mt-4 rounded-2xl border border-emerald-200 bg-emerald-50/70 p-3.5 text-xs text-emerald-950 flex items-start gap-2.5">
          <ShieldCheck className="h-4 w-4 text-emerald-700 shrink-0 mt-0.5" />
          <div>
            <strong>Strict Confidentiality & Isolated Access:</strong> You are submitting directly through an
            isolated one-time cryptographic token without needing any student account credentials.{" "}
            {invite.is_confidential
              ? "The applicant has waived access to inspect this letter: its contents are sealed and never visible or editable by the student."
              : "Your signed submission will be attached immutable to this university application."}
          </div>
        </div>
      </div>

      {invite.already_submitted || sealedTimestamp ? (
        <div
          data-testid="recommender-sealed-confirmation"
          className="rounded-3xl border border-emerald-200 bg-white p-8 text-center shadow-2xs space-y-3"
        >
          <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
          <h2 className="text-xl font-extrabold text-zinc-950">
            Confidential Recommendation Sealed & Recorded
          </h2>
          <p className="text-xs text-zinc-600 max-w-lg mx-auto leading-relaxed">
            Thank you, <strong>{invite.recommender_name}</strong>. Your recommendation for{" "}
            <strong>{invite.student_display_name}</strong> ({invite.institution_name}) has been cryptographically
            sealed. For security and confidentiality, submitted letter contents cannot be reopened or viewed.
          </p>
          {sealedTimestamp && (
            <p className="text-[11px] font-mono text-zinc-500">
              Sealed timestamp: {sealedTimestamp}
            </p>
          )}
        </div>
      ) : (
        <form
          onSubmit={handleSubmit}
          data-testid="recommender-portal-form"
          className="rounded-3xl border border-zinc-200 bg-white p-6 sm:p-8 shadow-2xs space-y-5"
        >
          <div className="flex items-center justify-between border-b border-zinc-100 pb-4">
            <div className="flex items-center gap-2">
              <GraduationCap className="h-5 w-5 text-indigo-600" />
              <div>
                <h2 className="text-sm font-bold text-zinc-900">
                  Recommender: {invite.recommender_name}
                  {invite.recommender_title ? ` (${invite.recommender_title})` : ""}
                </h2>
                {invite.submission_instructions && (
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Applicant Note: {invite.submission_instructions}
                  </p>
                )}
              </div>
            </div>
          </div>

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
            <label
              htmlFor="recommender-letter-text"
              className="block text-xs font-bold text-zinc-800 mb-1.5"
            >
              Confidential Evaluation & Letter of Recommendation *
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
            <p className="mt-1 text-[11px] text-zinc-500">
              {letterText.trim().length} characters (minimum 40 characters; max 25,000 characters)
            </p>
          </div>

          <div>
            <label
              htmlFor="recommender-signature"
              className="block text-xs font-bold text-zinc-800 mb-1.5"
            >
              Electronic Signature (Full Name & Title) *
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
              I certify that I am the named recommender, that this evaluation is my own authentic assessment
              of <strong>{invite.student_display_name}</strong>, and I understand this letter will be sealed
              upon submission.
            </span>
          </label>

          <button
            type="submit"
            data-testid="recommender-submit-btn"
            disabled={submitting}
            className="w-full inline-flex items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3 text-xs font-bold text-white shadow-2xs hover:bg-indigo-700 disabled:opacity-50"
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <FileSignature className="h-4 w-4" />
            )}
            <span>
              {submitting
                ? "Sealing & Submitting..."
                : "Submit Sealed Confidential Recommendation"}
            </span>
          </button>
        </form>
      )}
    </div>
  );
}
