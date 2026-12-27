"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { auth } from "@/lib/auth";
import { verifyStoredSession } from "@/lib/auth-client";
import { resolvePostAuthRedirect } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

/**
 * /dashboard routes authenticated students straight to their dedicated Student OS
 * (/first-year or /transfer, or /select-pathway when legacy migration confirmation is needed),
 * and sends unauthenticated visitors to the pathway onboarding landing page (/).
 */
export default function DashboardRedirectPage() {
  const router = useRouter();
  const { t } = useI18n();

  useEffect(() => {
    let active = true;
    async function routeToStudentOs() {
      const hasToken = auth.hasRealSession();
      const local = auth.getSession();
      if (!hasToken || !local.isAuthenticated) {
        router.replace("/");
        return;
      }

      const result = await verifyStoredSession({
        rawToken: auth.getRawToken(),
        storedUser: local.user,
        onClearInvalidSession: () => auth.clearSession(),
      });
      if (!active) return;

      if (result.status === "valid") {
        auth.updateStoredUser(result.userPatch);
        router.replace(result.destination);
        return;
      }

      if (result.status === "invalid" || result.status === "missing") {
        auth.clearSession();
        router.replace("/login");
        return;
      }

      // Transient network hiccup with locally valid unexpired JWT: route to stored Student OS without unnecessary logout
      router.replace(
        resolvePostAuthRedirect({
          role: local.user?.role,
          applicantType: local.user?.applicantType,
          requiresPathwaySelection: local.user?.requiresPathwaySelection,
        })
      );
    }
    routeToStudentOs();
    return () => {
      active = false;
    };
  }, [router]);

  return (
    <div className="mx-auto flex min-h-[65vh] max-w-xl items-center justify-center px-4">
      <div className="flex items-center gap-2.5 text-sm font-medium text-zinc-600">
        <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
        <span>{t("guard.verifying", "Opening your dedicated Student OS...")}</span>
      </div>
    </div>
  );
}
