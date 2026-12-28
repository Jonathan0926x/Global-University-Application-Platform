"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowRightLeft,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
  Globe2,
  GraduationCap,
  LogIn,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { auth, AuthSession } from "@/lib/auth";
import { verifyStoredSession } from "@/lib/auth-client";
import { resolvePostAuthRedirect } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

export default function HomePage() {
  const { t } = useI18n();
  const [learnMoreFy, setLearnMoreFy] = useState(false);
  const [learnMoreTransfer, setLearnMoreTransfer] = useState(false);
  const [realSession, setRealSession] = useState<AuthSession | null>(null);

  useEffect(() => {
    let active = true;
    const sync = () => {
      if (auth.hasRealSession()) {
        const current = auth.getSession();
        setRealSession(current);
        void verifyStoredSession({
          rawToken: auth.getRawToken(),
          storedUser: current.user,
          onClearInvalidSession: () => auth.clearSession(),
        }).then((res) => {
          if (!active) return;
          if (res.status === "valid") {
            auth.updateStoredUser(res.userPatch);
          } else if (res.status === "invalid" || res.status === "missing") {
            setRealSession(null);
          }
        });
      } else {
        setRealSession(null);
      }
    };
    sync();
    const unsub = auth.onAuthChange(sync);
    return () => {
      active = false;
      unsub();
    };
  }, []);

  const activePortalHref =
    realSession?.isAuthenticated && realSession.user
      ? resolvePostAuthRedirect({
          role: realSession.user.role,
          applicantType: realSession.user.applicantType,
          requiresPathwaySelection: realSession.user.requiresPathwaySelection,
        })
      : null;

  return (
    <div className="relative overflow-hidden bg-gradient-to-b from-slate-50 via-white to-zinc-50/70">
      {/* Subtle ambient background glow */}
      <div className="pointer-events-none absolute -top-44 left-1/2 -translate-x-1/2 h-[540px] w-[1080px] rounded-full bg-gradient-to-tr from-indigo-100/80 via-sky-50/70 to-emerald-50/40 blur-3xl" />

      <div className="relative mx-auto max-w-6xl px-4 pt-12 pb-20 sm:px-6 lg:px-8 lg:pt-16">
        {/* Returning Authenticated Student Quick-Resume Banner */}
        {activePortalHref && realSession?.user && (
          <div
            data-testid="returning-student-os-banner"
            className="mb-8 flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border border-indigo-200 bg-white/90 px-5 py-3.5 text-xs shadow-xs backdrop-blur-xs"
          >
            <div className="flex items-center gap-2.5 text-zinc-800">
              <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
              <span>
                {t("landing.signed_in_as", "Signed in as")}{" "}
                <strong>{realSession.user.email}</strong>
                {realSession.user.applicantType && (
                  <span className="ml-2 inline-flex items-center rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[11px] font-bold text-indigo-900">
                    {realSession.user.applicantType === "transfer"
                      ? t("landing.transfer_title", "Transfer Student")
                      : t("landing.fy_title", "First-Year Student")}
                  </span>
                )}
              </span>
            </div>
            <Link
              href={activePortalHref}
              data-testid="continue-to-student-os-btn"
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
            >
              <span>{t("landing.continue_os", "Continue to Your Student OS")}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        )}

        {/* Onboarding Hero */}
        <div className="mx-auto max-w-3xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-zinc-200 bg-white px-4 py-1.5 text-xs font-semibold text-zinc-800 shadow-2xs mb-6">
            <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
            <span>
              {t("landing.eyebrow", "Global University Application Platform • Select Your Applicant Pathway")}
            </span>
          </div>

          <h1
            data-testid="landing-main-headline"
            className="text-4xl font-extrabold tracking-tight text-zinc-950 sm:text-5xl lg:text-6xl sm:leading-[1.08]"
          >
            {t("landing.headline", "Your University Journey Starts Here.")}
          </h1>

          <p
            data-testid="landing-main-subtitle"
            className="mt-5 text-base leading-relaxed text-zinc-600 sm:text-xl"
          >
            {t(
              "landing.subtitle",
              "One student profile. Universities around the world. A smarter way to manage your applications."
            )}
          </p>

          <p className="mt-4 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            {t("landing.choose_pathway_prompt", "Choose your applicant pathway to create your dedicated account")}
          </p>
        </div>

        {/* Two Prominent, Unmistakably Distinct Applicant Pathway Cards */}
        <div className="mt-10 grid grid-cols-1 gap-6 lg:grid-cols-2 lg:gap-8 items-stretch">
          {/* CARD A — FIRST-YEAR APPLICANT */}
          <section
            aria-labelledby="card-first-year-heading"
            data-testid="pathway-card-first-year"
            className="group relative flex flex-col justify-between rounded-3xl border-2 border-indigo-200/90 bg-white p-7 sm:p-9 shadow-sm hover:border-indigo-500 hover:shadow-xl transition-all"
          >
            <div>
              <div className="flex items-center justify-between gap-3 mb-6">
                <div className="flex h-13 w-13 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-sm">
                  <GraduationCap className="h-7 w-7" />
                </div>
                <span className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wide text-indigo-900">
                  {t("landing.fy_badge", "First-Year Pathway")}
                </span>
              </div>

              <h2
                id="card-first-year-heading"
                className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-950"
              >
                {t("landing.fy_title", "First-Year Student")}
              </h2>

              <p className="mt-3 text-sm sm:text-base font-medium leading-relaxed text-zinc-700">
                {t(
                  "onb.pathway.fy_desc",
                  "For students applying to university for the first time, including students currently completing secondary school or who have already graduated."
                )}
              </p>

              <div className="mt-6 rounded-2xl border border-indigo-100 bg-indigo-50/40 p-4">
                <p className="text-[11px] font-bold uppercase tracking-wider text-indigo-900 mb-2.5">
                  {t("landing.who_this_is_for", "Designed for:")}
                </p>
                <ul className="space-y-2 text-xs sm:text-sm text-zinc-700">
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-indigo-600 shrink-0 mt-0.5" />
                    <span>{t("landing.fy_ex_1", "High school students.")}</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-indigo-600 shrink-0 mt-0.5" />
                    <span>{t("landing.fy_ex_2", "Students completing secondary education.")}</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-indigo-600 shrink-0 mt-0.5" />
                    <span>
                      {t(
                        "landing.fy_ex_3",
                        "Students who have not previously enrolled in a college or university."
                      )}
                    </span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-indigo-600 shrink-0 mt-0.5" />
                    <span>
                      {t("landing.fy_ex_4", "Students applying for their first undergraduate degree.")}
                    </span>
                  </li>
                </ul>
              </div>

              {learnMoreFy && (
                <div
                  data-testid="learn-more-first-year-panel"
                  className="mt-4 rounded-2xl border border-zinc-200 bg-zinc-50 p-4 text-xs text-zinc-700 space-y-2"
                >
                  <p className="font-bold text-zinc-900">
                    {t("landing.fy_os_includes", "Your dedicated First-Year Student OS (/first-year) includes:")}
                  </p>
                  <p className="leading-relaxed">
                    {t(
                      "landing.fy_os_details",
                      "Secondary school & national examination tracking (Baccalauréat, IB, A-Levels, SAT/ACT), first-year university matching, personal statement & supplemental essay workspaces, teacher/counselor recommendation tracking, scholarship & net-price estimation, and verified official application portals."
                    )}
                  </p>
                </div>
              )}
            </div>

            <div className="mt-7 space-y-3 pt-4 border-t border-zinc-100">
              <Link
                href="/register?pathway=first_year"
                data-testid="cta-create-first-year"
                className="flex w-full items-center justify-center gap-2 rounded-2xl bg-indigo-600 px-5 py-3.5 text-sm font-bold text-white shadow-sm hover:bg-indigo-700 transition-colors"
              >
                <span>{t("onb.pathway.fy_cta", "Continue as First-Year Applicant")}</span>
                <ArrowRight className="h-4 w-4" />
              </Link>

              <button
                type="button"
                data-testid="cta-learn-more-first-year"
                aria-expanded={learnMoreFy}
                onClick={() => setLearnMoreFy((prev) => !prev)}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
              >
                <span>{t("landing.cta_learn_more", "Learn More")}</span>
                {learnMoreFy ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              </button>
            </div>
          </section>

          {/* CARD B — TRANSFER APPLICANT */}
          <section
            aria-labelledby="card-transfer-heading"
            data-testid="pathway-card-transfer"
            className="group relative flex flex-col justify-between rounded-3xl border-2 border-sky-200/90 bg-white p-7 sm:p-9 shadow-sm hover:border-sky-600 hover:shadow-xl transition-all"
          >
            <div>
              <div className="flex items-center justify-between gap-3 mb-6">
                <div className="flex h-13 w-13 items-center justify-center rounded-2xl bg-zinc-900 text-white shadow-sm">
                  <ArrowRightLeft className="h-7 w-7 text-sky-300" />
                </div>
                <span className="rounded-full border border-sky-200 bg-sky-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wide text-sky-900">
                  {t("landing.transfer_badge", "Transfer Pathway")}
                </span>
              </div>

              <h2
                id="card-transfer-heading"
                className="text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-950"
              >
                {t("landing.transfer_title", "Transfer Student")}
              </h2>

              <p className="mt-3 text-sm sm:text-base font-medium leading-relaxed text-zinc-700">
                {t(
                  "onb.pathway.tr_desc",
                  "For students who have attended or are currently attending a university or college and want to transfer to another institution."
                )}
              </p>

              <div className="mt-6 rounded-2xl border border-sky-100 bg-sky-50/45 p-4">
                <p className="text-[11px] font-bold uppercase tracking-wider text-sky-900 mb-2.5">
                  {t("landing.who_this_is_for", "Designed for:")}
                </p>
                <ul className="space-y-2 text-xs sm:text-sm text-zinc-700">
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-sky-600 shrink-0 mt-0.5" />
                    <span>{t("landing.tr_ex_1", "Students currently enrolled in college.")}</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-sky-600 shrink-0 mt-0.5" />
                    <span>{t("landing.tr_ex_2", "Students who previously attended a university.")}</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-sky-600 shrink-0 mt-0.5" />
                    <span>{t("landing.tr_ex_3", "Students seeking to transfer academic credits.")}</span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-sky-600 shrink-0 mt-0.5" />
                    <span>
                      {t(
                        "landing.tr_ex_4",
                        "Students applying to continue an undergraduate degree at another institution."
                      )}
                    </span>
                  </li>
                </ul>
              </div>

              {learnMoreTransfer && (
                <div
                  data-testid="learn-more-transfer-panel"
                  className="mt-4 rounded-2xl border border-zinc-200 bg-zinc-50 p-4 text-xs text-zinc-700 space-y-2"
                >
                  <p className="font-bold text-zinc-900">
                    {t("landing.tr_os_includes", "Your dedicated Transfer Student OS (/transfer) includes:")}
                  </p>
                  <p className="leading-relaxed">
                    {t(
                      "landing.tr_os_details",
                      "3-tier transfer credit evaluation & course equivalency engine, college transcript & course syllabus management, major prerequisite & 60-credit degree applicability audits, transfer-specific scholarships & deadlines, and verified transfer application portals."
                    )}
                  </p>
                </div>
              )}
            </div>

            <div className="mt-7 space-y-3 pt-4 border-t border-zinc-100">
              <Link
                href="/register?pathway=transfer"
                data-testid="cta-create-transfer"
                className="flex w-full items-center justify-center gap-2 rounded-2xl bg-zinc-900 px-5 py-3.5 text-sm font-bold text-white shadow-sm hover:bg-zinc-800 transition-colors"
              >
                <span>{t("onb.pathway.tr_cta", "Continue as Transfer Applicant")}</span>
                <ArrowRight className="h-4 w-4" />
              </Link>

              <button
                type="button"
                data-testid="cta-learn-more-transfer"
                aria-expanded={learnMoreTransfer}
                onClick={() => setLearnMoreTransfer((prev) => !prev)}
                className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-4 py-2.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
              >
                <span>{t("landing.cta_learn_more", "Learn More")}</span>
                {learnMoreTransfer ? (
                  <ChevronUp className="h-3.5 w-3.5" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" />
                )}
              </button>
            </div>
          </section>
        </div>

        {/* Already Have an Account? Sign In */}
        <div className="mt-8 text-center space-y-3">
          <p className="text-sm text-zinc-600">
            {t("auth.have_account", "Already have an account?")}{" "}
            <Link
              href="/login"
              data-testid="landing-signin-link"
              className="inline-flex items-center gap-1 font-bold text-indigo-700 hover:text-indigo-800 hover:underline"
            >
              <LogIn className="h-3.5 w-3.5" />
              <span>{t("auth.sign_in", "Sign In.")}</span>
            </Link>
          </p>
        </div>

        {/* Platform Trust & Global Directory Preview Strip */}
        <div className="mt-16 rounded-3xl border border-zinc-200 bg-white p-6 sm:p-8 shadow-2xs">
          <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
            <div className="flex items-start gap-3.5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-700">
                <Globe2 className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-zinc-900">
                  {t("landing.pillar_global_title", "7,400+ Universities Worldwide")}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-zinc-600">
                  {t(
                    "landing.pillar_global_desc",
                    "Search institutions across North America, Europe, the Caribbean, Latin America, Asia, and Africa with verified admissions links."
                  )}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-sky-700">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-zinc-900">
                  {t("landing.pillar_separation_title", "Dedicated Pathway Intelligence")}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-zinc-600">
                  {t(
                    "landing.pillar_separation_desc",
                    "Purpose-built workflows keep First-Year secondary school checklists separate from Transfer credit evaluations and college transcripts."
                  )}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3.5">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                <Compass className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-sm font-bold text-zinc-900">
                  {t("landing.pillar_explore_title", "Browse the Global Directory First")}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-zinc-600">
                  {t(
                    "landing.pillar_explore_desc",
                    "Want to explore institutions before creating an account?"
                  )}{" "}
                  <Link href="/universities" className="font-bold text-emerald-700 hover:underline">
                    {t("home.feat_discovery_link", "Explore Universities →")}
                  </Link>
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Footer */}
        <footer className="mt-16 border-t border-zinc-200 pt-8 flex flex-col sm:flex-row items-center justify-between text-xs text-zinc-500 gap-4">
          <div className="font-semibold text-zinc-800">
            {t("brand.tagline", "ONE STUDENT PROFILE. EVERY UNIVERSITY. ONE GLOBAL PLATFORM.")}
          </div>
          <div>
            &copy; {new Date().getFullYear()} UniGlobe.{" "}
            {t("home.footer_rights", "All rights reserved. Designed for international higher education access.")}
          </div>
        </footer>
      </div>
    </div>
  );
}
