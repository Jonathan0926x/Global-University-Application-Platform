"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Globe2,
  GraduationCap,
  ArrowRightLeft,
  User,
  LayoutDashboard,
  Compass,
  Bot,
  FileText,
  ChevronDown,
  Menu,
  X,
  Sparkles,
  Send,
  Coins,
  Award,
  LogOut
} from "lucide-react";
import { useI18n } from "@/lib/i18n/context";
import { LanguageModal } from "@/components/i18n/LanguageModal";
import { auth, AuthSession } from "@/lib/auth";

export function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const { language, direction, t } = useI18n();
  const [langModalOpen, setLangModalOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [session, setSession] = useState<AuthSession>({ isAuthenticated: false, user: null, token: null });

  useEffect(() => {
    setSession(auth.getSession());
    return auth.onAuthChange(() => setSession(auth.getSession()));
  }, []);

  const handleLogout = () => {
    auth.clearSession();
    router.push("/login");
  };

  const navLinks = [
    { href: "/dashboard", label: t("nav.student_os", "Student OS"), icon: LayoutDashboard },
    { href: "/matching", label: t("nav.matching", "Match Engine"), icon: Sparkles },
    { href: "/financial", label: t("nav.financial", "Financial & Aid"), icon: Coins },
    { href: "/credentials", label: t("nav.credentials", "Credentials"), icon: Award },
    { href: "/first-year", label: t("nav.first_year", "First-Year Portal"), icon: GraduationCap },
    { href: "/transfer", label: t("nav.transfer", "Transfer Portal"), icon: ArrowRightLeft },
    { href: "/applications", label: t("nav.applications", "Applications"), icon: Send },
    { href: "/counselor", label: t("nav.counselor", "AI Counselor"), icon: Bot },
    { href: "/documents", label: t("nav.documents", "Document Vault"), icon: FileText },
    { href: "/universities", label: t("nav.universities", "Universities"), icon: Compass },
    { href: "/profile", label: t("nav.profile", "Universal Profile"), icon: User },
  ];

  return (
    <>
      <header className="sticky top-0 z-40 w-full border-b border-zinc-200 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-2 px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <Link href="/" className="flex shrink-0 items-center gap-2 group">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-zinc-900 text-white transition-transform group-hover:scale-105">
                <Globe2 className="h-4 w-4" />
              </div>
              <span className="font-semibold tracking-tight text-zinc-900 text-base">UniGlobe</span>
            </Link>

            <nav className="hidden 2xl:flex items-center gap-0.5">
              {navLinks.map((link) => {
                const Icon = link.icon;
                const isActive = pathname === link.href || pathname?.startsWith(link.href + "/");
                return (
                  <Link
                    key={link.href}
                    href={link.href}
                    className={`flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-1.5 text-[11px] font-medium transition-colors ${
                      isActive
                        ? "bg-zinc-100 text-zinc-900 font-semibold"
                        : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5 shrink-0 text-zinc-500" />
                    <span>{link.label}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {/* Language & Regional trigger button */}
            <button
              onClick={() => setLangModalOpen(true)}
              className="flex items-center gap-2 rounded-xl border border-zinc-200 bg-zinc-50 hover:bg-zinc-100 dark:bg-zinc-800 dark:border-zinc-700 px-3 py-1.5 text-xs font-semibold text-zinc-700 dark:text-zinc-200 transition-all shadow-xs"
              title={t("header.change_lang", "Change language and regional formats")}
            >
              <span className="text-base">{language.flagEmoji}</span>
              <span className="max-w-[120px] truncate">{language.nativeName}</span>
              {direction === "rtl" && (
                <span className="text-[9px] font-mono font-bold px-1 py-0.2 rounded bg-purple-100 text-purple-700">
                  RTL
                </span>
              )}
              <ChevronDown className="h-3 w-3 text-zinc-400" />
            </button>

            {session.isAuthenticated && session.user ? (
              <div className="flex items-center gap-1.5">
                <Link
                  href="/profile"
                  className="flex h-9 items-center gap-2 rounded-lg border border-zinc-200 bg-white px-2.5 text-xs font-medium text-zinc-700 shadow-xs hover:bg-zinc-50 transition-colors"
                >
                  <div className="h-5 w-5 rounded-full bg-brand-600 text-white flex items-center justify-center text-[11px] font-bold">
                    {(session.user.firstName || session.user.email || "U")[0].toUpperCase()}
                  </div>
                  <span className="hidden sm:inline max-w-[110px] truncate">
                    {session.user.firstName || session.user.email.split("@")[0]}
                  </span>
                </Link>
                {auth.hasRealSession() && (
                  <button
                    onClick={handleLogout}
                    title={t("auth.sign_out", "Sign Out")}
                    className="flex h-9 items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2 text-xs font-medium text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            ) : (
              <Link
                href="/login"
                className="flex h-9 items-center rounded-lg bg-zinc-900 px-3 text-xs font-semibold text-white hover:bg-zinc-800 transition-colors"
              >
                {t("auth.sign_in", "Sign In")}
              </Link>
            )}

            {/* Mobile Hamburger Menu Toggle */}
            <button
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
          <div className="2xl:hidden border-t border-zinc-200 bg-white px-4 py-3 space-y-1 shadow-lg animate-in slide-in-from-top-2">
            {navLinks.map((link) => {
              const Icon = link.icon;
              const isActive = pathname === link.href || pathname?.startsWith(link.href + "/");
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  onClick={() => setMobileMenuOpen(false)}
                  className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-zinc-100 text-zinc-900 font-semibold"
                      : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900"
                  }`}
                >
                  <Icon className="h-4 w-4 text-zinc-500" />
                  <span>{link.label}</span>
                </Link>
              );
            })}
          </div>
        )}
      </header>

      {/* Language & Region Selector Modal */}
      <LanguageModal isOpen={langModalOpen} onClose={() => setLangModalOpen(false)} />
    </>
  );
}
