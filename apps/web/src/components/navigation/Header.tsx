"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ArrowRightLeft,
  Bot,
  ChevronDown,
  Coins,
  Compass,
  FileText,
  Globe2,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  PenLine,
  Send,
  Sparkles,
  User,
  Users,
  X,
} from "lucide-react";
import { useI18n } from "@/lib/i18n/context";
import { LanguageModal } from "@/components/i18n/LanguageModal";
import { auth, AuthSession } from "@/lib/auth";
import { getConfiguredApiBaseUrl } from "@/lib/api-config";
import {
  shouldShowAuthenticatedNavigation,
  verifyStoredSession,
} from "@/lib/auth-client";
import {
  getNavigationItemsForPathway,
  isStudentPathway,
  PathwayNavItem,
} from "@/lib/pathway-routing";

function iconForNavItem(item: PathwayNavItem) {
  if (item.id.includes("dashboard")) return LayoutDashboard;
  if (item.id.includes("universities")) return Compass;
  if (item.id.includes("matching")) return Sparkles;
  if (item.id.includes("workspaces")) return Send;
  if (item.id.includes("essays")) return PenLine;
  if (item.id.includes("recommendations")) return Users;
  if (item.id.includes("credits")) return ArrowRightLeft;
  if (item.id.includes("financial")) return Coins;
  if (item.id.includes("documents") || item.id.includes("transcripts")) return FileText;
  if (item.id.includes("counselor")) return Bot;
  if (item.id.includes("profile")) return User;
  return GraduationCap;
}

export function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const { language, direction, t } = useI18n();
  const [langModalOpen, setLangModalOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [session, setSession] = useState<AuthSession>({
    isAuthenticated: false,
    user: null,
    token: null,
  });
  const [hasRealToken, setHasRealToken] = useState(false);

  useEffect(() => {
    const sync = () => {
      const hasToken = auth.hasRealSession();
      setHasRealToken(hasToken);
      setSession(auth.getSession());
    };
    sync();
    return auth.onAuthChange(sync);
  }, []);

  // Re-validate stored JWT against `/api/v1/session` so expired, revoked, or rotated tokens
  // are automatically cleared instead of displaying stale authenticated navigation.
  useEffect(() => {
    if (!hasRealToken) return;
    let active = true;
    const rawToken = auth.getRawToken();
    const current = auth.getSession();
    if (!rawToken || !current.user) return;

    void verifyStoredSession({
      rawToken,
      storedUser: current.user,
      onClearInvalidSession: () => auth.clearSession(),
    }).then((res) => {
      if (!active) return;
      if (res.status === "valid") {
        auth.updateStoredUser(res.userPatch);
      }
    });

    return () => {
      active = false;
    };
  }, [hasRealToken, pathname]);

  const handleLogout = () => {
    const prevHeader = auth.getAuthHeader();
    auth.clearSession();
    setMobileMenuOpen(false);
    const apiBase = getConfiguredApiBaseUrl();
    if (apiBase && prevHeader.Authorization) {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 4_000);
      fetch(`${apiBase}/auth/logout`, {
        method: "POST",
        headers: prevHeader,
        signal: ctrl.signal,
      })
        .catch(() => {})
        .finally(() => clearTimeout(timer));
    }
    router.push("/login");
  };

  const showAuthenticatedNav = shouldShowAuthenticatedNavigation({
    pathname,
    hasValidatedRealToken: hasRealToken,
    isAuthenticated: session.isAuthenticated,
  });

  const userPathway =
    showAuthenticatedNav && isStudentPathway(session.user?.applicantType)
      ? session.user?.applicantType
      : null;

  const navItems = getNavigationItemsForPathway(userPathway, showAuthenticatedNav);

  return (
    <>
      <header className="sticky top-0 z-40 w-full border-b border-zinc-200 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-2 px-4 sm:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-2.5 overflow-hidden">
            <Link href="/" className="flex shrink-0 items-center gap-2 group">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-900 text-white transition-transform group-hover:scale-105">
                <Globe2 className="h-4 w-4" />
              </div>
              <span className="font-semibold tracking-tight text-zinc-900 text-base">UniGlobe</span>
            </Link>

            {showAuthenticatedNav && userPathway && (
              <span
                data-testid="header-pathway-badge"
                className={`hidden sm:inline-flex shrink-0 whitespace-nowrap items-center gap-1 rounded-full border px-2.5 py-0.5 text-[10px] font-extrabold uppercase tracking-wide ${
                  userPathway === "transfer"
                    ? "border-sky-200 bg-sky-50 text-sky-900"
                    : "border-indigo-200 bg-indigo-50 text-indigo-900"
                }`}
              >
                {userPathway === "transfer" ? (
                  <>
                    <ArrowRightLeft className="h-3 w-3 shrink-0 text-sky-600" />
                    <span>{t("header.transfer_os", "Transfer OS")}</span>
                  </>
                ) : (
                  <>
                    <GraduationCap className="h-3 w-3 shrink-0 text-indigo-600" />
                    <span>{t("header.fy_os", "First-Year OS")}</span>
                  </>
                )}
              </span>
            )}

            <nav
              aria-label={t("header.main_nav_aria", "Primary Student Navigation")}
              data-testid="header-primary-nav"
              className="hidden 2xl:flex min-w-0 items-center gap-0.5 ml-1 overflow-x-auto"
            >
              {navItems.map((item) => {
                const Icon = iconForNavItem(item);
                const baseHref = item.href.split("?")[0].split("#")[0];
                const isActive =
                  pathname === baseHref || (baseHref !== "/" && pathname?.startsWith(baseHref + "/"));
                return (
                  <Link
                    key={item.id}
                    href={item.href}
                    data-testid={`nav-item-${item.id}`}
                    className={`flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2.5 py-1.5 text-[11px] font-medium transition-colors ${
                      isActive
                        ? "bg-zinc-100 text-zinc-900 font-semibold"
                        : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5 shrink-0 text-zinc-500" />
                    <span>{t(item.labelKey, item.fallbackLabel)}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {/* Language & Regional trigger button */}
            <button
              type="button"
              onClick={() => setLangModalOpen(true)}
              className="flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-zinc-50 hover:bg-zinc-100 px-2.5 sm:px-3 py-1.5 text-xs font-semibold text-zinc-700 transition-all shadow-2xs"
              title={t("header.change_lang", "Change language and regional formats")}
            >
              <span className="text-base">{language.flagEmoji}</span>
              <span className="hidden sm:inline max-w-[115px] truncate">{language.nativeName}</span>
              {direction === "rtl" && (
                <span className="text-[9px] font-mono font-bold px-1 py-0.2 rounded bg-purple-100 text-purple-700">
                  RTL
                </span>
              )}
              <ChevronDown className="h-3 w-3 text-zinc-400" />
            </button>

            {showAuthenticatedNav && session.user ? (
              <div className="flex items-center gap-1.5">
                <Link
                  href="/profile?tab=settings"
                  data-testid="header-account-chip"
                  className="flex h-9 items-center gap-2 rounded-lg border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-700 shadow-2xs hover:bg-zinc-50 transition-colors"
                >
                  <div className="h-5 w-5 rounded-full bg-zinc-900 text-white flex items-center justify-center text-[11px] font-bold">
                    {(session.user.firstName || session.user.email || "U")[0].toUpperCase()}
                  </div>
                  <span className="hidden sm:inline max-w-[110px] truncate">
                    {session.user.firstName || session.user.email.split("@")[0]}
                  </span>
                </Link>
                <button
                  type="button"
                  data-testid="header-signout-btn"
                  onClick={handleLogout}
                  title={t("auth.sign_out", "Sign Out")}
                  className="flex h-9 items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden md:inline">{t("auth.sign_out", "Sign Out")}</span>
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-1.5">
                <Link
                  href="/login"
                  data-testid="header-signin-link"
                  className="flex h-9 items-center rounded-lg border border-zinc-200 bg-white px-3 text-xs font-semibold text-zinc-800 hover:bg-zinc-50 transition-colors"
                >
                  {t("auth.sign_in", "Sign In")}
                </Link>
                <Link
                  href="/"
                  data-testid="header-get-started-link"
                  className="hidden sm:flex h-9 items-center rounded-lg bg-zinc-900 px-3 text-xs font-semibold text-white hover:bg-zinc-800 transition-colors"
                >
                  {t("auth.create_account", "Create Account")}
                </Link>
              </div>
            )}

            {/* Mobile / Compact Desktop Hamburger Menu Toggle */}
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="2xl:hidden p-2 rounded-lg text-zinc-600 hover:text-zinc-900 hover:bg-zinc-100 transition-colors"
              aria-label={t("header.toggle_menu", "Toggle Navigation Menu")}
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Navigation Drawer */}
        {mobileMenuOpen && (
          <div className="2xl:hidden border-t border-zinc-200 bg-white px-4 py-3 space-y-1 shadow-lg">
            {showAuthenticatedNav && userPathway && (
              <div className="px-3 py-1.5 text-[11px] font-bold uppercase tracking-wider text-zinc-500">
                {userPathway === "transfer"
                  ? t("header.transfer_os", "Transfer Student OS")
                  : t("header.fy_os", "First-Year Student OS")}
              </div>
            )}
            {navItems.map((item) => {
              const Icon = iconForNavItem(item);
              const baseHref = item.href.split("?")[0].split("#")[0];
              const isActive =
                pathname === baseHref || (baseHref !== "/" && pathname?.startsWith(baseHref + "/"));
              return (
                <Link
                  key={item.id}
                  href={item.href}
                  onClick={() => setMobileMenuOpen(false)}
                  className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-zinc-100 text-zinc-900 font-semibold"
                      : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900"
                  }`}
                >
                  <Icon className="h-4 w-4 text-zinc-500" />
                  <span>{t(item.labelKey, item.fallbackLabel)}</span>
                </Link>
              );
            })}
          </div>
        )}
      </header>

      <LanguageModal isOpen={langModalOpen} onClose={() => setLangModalOpen(false)} />
    </>
  );
}
