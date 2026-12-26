"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  ArrowRightLeft,
  CheckCircle2,
  GraduationCap,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import { auth } from "@/lib/auth";
import { fetchAuthSession, selectInitialPathway } from "@/lib/api-client";
import { isStudentPathway, StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

export default function SelectPathwayPage() {
  const router = useRouter();
  const { t } = useI18n();

  const [choice, setChoice] = useState<StudentPathway | null>(null);
  const [checking, setChecking] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function inspectSession() {
      if (!auth.hasRealSession()) {
        router.replace("/login");
        return;
      }
      const sess = await fetchAuthSession();
      if (!active) return;
      if (!sess || !sess.authenticated || !sess.user) {
        auth.clearSession();
        router.replace("/login");
        return;
      }
      const effectivePw = sess.applicant_type ?? sess.user.applicant_type ?? null;
      if (isStudentPathway(effectivePw) && !sess.requires_pathway_selection) {
        auth.updateStoredUser({
          applicantType: effectivePw,
          requiresPathwaySelection: false,
        });
        router.replace(effectivePw === "transfer" ? "/transfer" : "/first-year");
        return;
      }
      setChecking(false);
    }
    inspectSession();
    return () => {
      active = false;
    };
  }, [router]);

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!choice || submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await selectInitialPathway(choice);
      auth.updateStoredUser({
        applicantType: res.applicant_type,
        requiresPathwaySelection: false,
      });
      router.push(res.portal_route || (res.applicant_type === "transfer" ? "/transfer" : "/first-year"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not confirm applicant pathway.");
    } finally {
      setSubmitting(false);
    }
  };

  if (checking) {
    return (
      <div className="mx-auto flex min-h-[60vh] max-w-xl items-center justify-center px-4">
        <div className="flex items-center gap-2 text-sm text-zinc-600">
          <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
          <span>{t("select_pw.checking", "Loading your account status...")}</span>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-3xl items-center px-4 py-12">
      <form
        onSubmit={handleConfirm}
        data-testid="select-pathway-form"
        className="w-full rounded-3xl border border-zinc-200 bg-white p-7 sm:p-10 shadow-sm space-y-6"
      >
        <div className="space-y-2 text-center max-w-2xl mx-auto">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-bold text-emerald-900">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
            {t("select_pw.preserved_badge", "100% of Your Profile, Saved Universities & Documents Are Preserved")}
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900">
            {t("select_pw.title", "Confirm Your Applicant Pathway")}
          </h1>
          <p className="text-sm text-zinc-600 leading-relaxed">
            {t(
              "select_pw.subtitle",
              "UniGlobe now provides dedicated First-Year and Transfer Student OS experiences. Please confirm which pathway applies to you so we can open the right dashboard without guessing."
            )}
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-medium text-red-800"
          >
            <AlertCircle className="h-4 w-4 text-red-600 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <button
            type="button"
            data-testid="confirm-option-first-year"
            onClick={() => setChoice("first_year")}
            className={`text-left rounded-2xl border-2 p-6 transition-all space-y-3 ${
              choice === "first_year"
                ? "border-indigo-600 bg-indigo-50/60 ring-2 ring-indigo-500/20"
                : "border-zinc-200 hover:border-indigo-300"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white">
                <GraduationCap className="h-6 w-6" />
              </div>
              {choice === "first_year" && <CheckCircle2 className="h-5 w-5 text-indigo-600" />}
            </div>
            <h2 className="text-lg font-extrabold text-zinc-900">
              {t("landing.fy_title", "First-Year Student")}
            </h2>
            <p className="text-xs leading-relaxed text-zinc-600">
              {t(
                "landing.fy_description",
                "I'm applying to university for the first time as an undergraduate student."
              )}
            </p>
          </button>

          <button
            type="button"
            data-testid="confirm-option-transfer"
            onClick={() => setChoice("transfer")}
            className={`text-left rounded-2xl border-2 p-6 transition-all space-y-3 ${
              choice === "transfer"
                ? "border-sky-600 bg-sky-50/60 ring-2 ring-sky-500/20"
                : "border-zinc-200 hover:border-sky-300"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-900 text-white">
                <ArrowRightLeft className="h-6 w-6 text-sky-300" />
              </div>
              {choice === "transfer" && <CheckCircle2 className="h-5 w-5 text-sky-600" />}
            </div>
            <h2 className="text-lg font-extrabold text-zinc-900">
              {t("landing.transfer_title", "Transfer Student")}
            </h2>
            <p className="text-xs leading-relaxed text-zinc-600">
              {t(
                "landing.transfer_description",
                "I'm currently attending or have previously attended a college or university and want to transfer to another institution."
              )}
            </p>
          </button>
        </div>

        <button
          type="submit"
          data-testid="select-pathway-submit-btn"
          disabled={!choice || submitting}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-zinc-900 py-3.5 text-sm font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
        >
          {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
          <span>{t("select_pw.confirm_btn", "Confirm Pathway & Open My Student OS")}</span>
          <ArrowRight className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
