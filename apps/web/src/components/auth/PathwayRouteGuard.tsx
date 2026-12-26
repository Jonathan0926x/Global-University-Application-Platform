"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  ArrowRightLeft,
  GraduationCap,
  Loader2,
  Lock,
  LogIn,
  Settings,
  ShieldAlert,
} from "lucide-react";
import { auth, AuthSession } from "@/lib/auth";
import { fetchAuthSession } from "@/lib/api-client";
import { evaluatePathwayRouteAccess, StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

interface PathwayRouteGuardProps {
  requiredPathway: StudentPathway;
  children: React.ReactNode;
}

export function PathwayRouteGuard({ requiredPathway, children }: PathwayRouteGuardProps) {
  const router = useRouter();
  const { t } = useI18n();

  const [mounted, setMounted] = useState(false);
  const [verifying, setVerifying] = useState(true);
  const [session, setSession] = useState<AuthSession>({
    isAuthenticated: false,
    user: null,
    token: null,
  });
  const [hasToken, setHasToken] = useState(false);

  useEffect(() => {
    setMounted(true);
    const syncLocal = () => {
      setSession(auth.getSession());
      setHasToken(auth.hasRealSession());
    };
    syncLocal();
    const unsub = auth.onAuthChange(syncLocal);
    return unsub;
  }, []);

  useEffect(() => {
    if (!mounted) return;
    let active = true;
    async function verifyWithServer() {
      const current = auth.getSession();
      const realToken = auth.hasRealSession();
      if (!current.isAuthenticated || !realToken) {
        if (active) setVerifying(false);
        return;
      }
      const serverSession = await fetchAuthSession();
      if (!active) return;
      if (serverSession && serverSession.authenticated && serverSession.user) {
        const effectivePw =
          serverSession.applicant_type ?? serverSession.user.applicant_type ?? null;
        const needsSelect = Boolean(serverSession.requires_pathway_selection);
        auth.updateStoredUser({
          role: serverSession.user.role,
          applicantType: effectivePw,
          requiresPathwaySelection: needsSelect,
          preferredLanguage: serverSession.user.preferred_language,
        });
        setSession(auth.getSession());
      } else if (serverSession && !serverSession.authenticated) {
        auth.clearSession();
        setSession(auth.getSession());
        setHasToken(false);
      }
      setVerifying(false);
    }
    verifyWithServer();
    return () => {
      active = false;
    };
  }, [mounted]);

  const access = evaluatePathwayRouteAccess({
    requiredPathway,
    isAuthenticated: session.isAuthenticated,
    hasVerifiedToken: hasToken,
    role: session.user?.role,
    applicantType: session.user?.applicantType,
    requiresPathwaySelection: session.user?.requiresPathwaySelection,
  });

  useEffect(() => {
    if (!mounted || verifying) return;
    if (access.decision === "redirect_select_pathway") {
      router.replace("/select-pathway");
    }
  }, [access.decision, mounted, router, verifying]);

  if (!mounted || verifying) {
    return (
      <div className="mx-auto flex min-h-[60vh] max-w-2xl items-center justify-center px-4">
        <div className="flex items-center gap-2.5 text-sm font-medium text-zinc-600">
          <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
          <span>{t("guard.verifying", "Verifying your Student OS pathway...")}</span>
        </div>
      </div>
    );
  }

  if (access.decision === "require_auth") {
    const isTransfer = requiredPathway === "transfer";
    return (
      <div className="mx-auto flex min-h-[70vh] max-w-xl items-center px-4 py-12">
        <div
          data-testid="pathway-auth-gate"
          className="w-full rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm space-y-5"
        >
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-zinc-900 text-white">
            <Lock className="h-5 w-5" />
          </div>
          <div className="space-y-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-zinc-100 px-3 py-1 text-xs font-semibold text-zinc-800">
              {isTransfer ? (
                <>
                  <ArrowRightLeft className="h-3.5 w-3.5 text-sky-600" />
                  {t("guard.transfer_os_badge", "Transfer Student OS")}
                </>
              ) : (
                <>
                  <GraduationCap className="h-3.5 w-3.5 text-indigo-600" />
                  {t("guard.fy_os_badge", "First-Year Student OS")}
                </>
              )}
            </span>
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900">
              {isTransfer
                ? t("guard.auth_transfer_title", "Sign in to your Transfer Student Account")
                : t("guard.auth_fy_title", "Sign in to your First-Year Student Account")}
            </h1>
            <p className="text-sm leading-relaxed text-zinc-600">
              {isTransfer
                ? t(
                    "guard.auth_transfer_desc",
                    "Transfer dashboards, college credit articulation, syllabus evaluation, and transfer application workspaces require an authenticated Transfer Student account."
                  )
                : t(
                    "guard.auth_fy_desc",
                    "First-year dashboards, secondary school records, essays, counselor recommendations, and first-year workspaces require an authenticated First-Year Student account."
                  )}
            </p>
          </div>

          <div className="flex flex-col sm:flex-row gap-3 pt-2">
            <Link
              href={access.registerHref}
              data-testid="pathway-gate-register-btn"
              className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-900 px-4 py-3 text-sm font-semibold text-white hover:bg-zinc-800"
            >
              <span>
                {isTransfer
                  ? t("landing.cta_create_transfer", "Create Transfer Account")
                  : t("landing.cta_create_fy", "Create First-Year Account")}
              </span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href={access.loginHref}
              data-testid="pathway-gate-login-btn"
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 py-3 text-sm font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              <LogIn className="h-4 w-4" />
              <span>{t("auth.sign_in", "Sign In")}</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (access.decision === "redirect_select_pathway") {
    return (
      <div className="mx-auto flex min-h-[60vh] max-w-xl items-center justify-center px-4">
        <div className="flex items-center gap-2 text-sm text-zinc-600">
          <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
          <span>{t("guard.redirect_select", "Redirecting to applicant pathway confirmation...")}</span>
        </div>
      </div>
    );
  }

  if (access.decision === "deny_cross_pathway") {
    const userIsTransfer = access.userPathway === "transfer";
    return (
      <div className="mx-auto flex min-h-[70vh] max-w-xl items-center px-4 py-12">
        <div
          role="alert"
          data-testid="pathway-access-denied"
          className="w-full rounded-2xl border border-amber-200 bg-white p-8 shadow-sm space-y-5"
        >
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-amber-100 text-amber-800">
            <ShieldAlert className="h-6 w-6" />
          </div>

          <div className="space-y-2">
            <span className="inline-flex items-center rounded-full bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-bold text-amber-900">
              {t("guard.restricted_badge", "Dedicated Applicant Pathway Separation")}
            </span>
            <h1 className="text-2xl font-extrabold tracking-tight text-zinc-900">
              {userIsTransfer
                ? t(
                    "guard.denied_for_transfer_title",
                    "Your account is configured as a Transfer Student"
                  )
                : t(
                    "guard.denied_for_fy_title",
                    "Your account is configured as a First-Year Student"
                  )}
            </h1>
            <p className="text-sm leading-relaxed text-zinc-600">
              {userIsTransfer
                ? t(
                    "guard.denied_for_transfer_desc",
                    "To keep your credit evaluations, college transcripts, and transfer requirements clean and accurate, First-Year Student OS tools are separated from Transfer Student accounts."
                  )
                : t(
                    "guard.denied_for_fy_desc",
                    "To keep your secondary school requirements, essays, and first-year checklists focused and accurate, Transfer Student OS tools are separated from First-Year Student accounts."
                  )}
            </p>
          </div>

          <div className="flex flex-col sm:flex-row gap-3 pt-2">
            <Link
              href={access.allowedPortalHref}
              data-testid="pathway-return-own-os-btn"
              className="flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-900 px-4 py-3 text-sm font-semibold text-white hover:bg-zinc-800"
            >
              <span>
                {userIsTransfer
                  ? t("guard.go_transfer_os", "Open Transfer Student OS")
                  : t("guard.go_fy_os", "Open First-Year Student OS")}
              </span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/profile?tab=settings"
              data-testid="pathway-account-settings-link"
              className="inline-flex items-center justify-center gap-2 rounded-xl border border-zinc-200 bg-white px-4 py-3 text-sm font-semibold text-zinc-700 hover:bg-zinc-50"
            >
              <Settings className="h-4 w-4" />
              <span>{t("guard.account_settings", "Account Settings")}</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
