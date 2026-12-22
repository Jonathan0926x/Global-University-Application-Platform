"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Globe2,
  Info,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import {
  ApplicationRouteItem,
  fetchInstitutionRouting,
  InstitutionRoutingResolution,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export interface OfficialPortalCardProps {
  institutionId: string;
  institutionName: string;
  defaultPathway?: "first_year" | "transfer" | "graduate" | "international_first_year";
  initialResolution?: InstitutionRoutingResolution | null;
  onLaunchRecorded?: (route: ApplicationRouteItem | null, targetUrl: string, acknowledgeUnverified: boolean) => Promise<void> | void;
  compact?: boolean;
}

const STANDARD_FALLBACK =
  "We have not yet verified this university's application portal. Visit the official admissions website to locate its application instructions.";

export function OfficialPortalCard({
  institutionId,
  institutionName,
  defaultPathway = "first_year",
  initialResolution = null,
  onLaunchRecorded,
  compact = false,
}: OfficialPortalCardProps) {
  const { t } = useI18n();
  const [pathway, setPathway] = useState<string>(defaultPathway);
  const [resolution, setResolution] = useState<InstitutionRoutingResolution | null>(initialResolution);
  const [loading, setLoading] = useState(!initialResolution);
  const [selectedRouteId, setSelectedRouteId] = useState<string>("");
  const [ackUnverified, setAckUnverified] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    fetchInstitutionRouting(institutionId, pathway)
      .then((res) => {
        if (!active) return;
        setResolution(res);
        if (res?.verified_routes?.[0]) {
          setSelectedRouteId(res.verified_routes[0].id);
        } else if (res?.needs_verification_routes?.[0]) {
          setSelectedRouteId(res.needs_verification_routes[0].id);
        } else {
          setSelectedRouteId("");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [institutionId, pathway]);

  const portalStatus = resolution?.portal_status || "no_verified_destination";
  const verifiedRoutes = resolution?.verified_routes || [];
  const needsVerifRoutes = resolution?.needs_verification_routes || [];
  const countrySystemRoutes = resolution?.country_system_routes || [];

  const activeVerified = verifiedRoutes.find((r) => r.id === selectedRouteId) || verifiedRoutes[0] || null;
  const activeCandidate = activeVerified || needsVerifRoutes[0] || null;

  const extractDomain = (url?: string | null) => {
    if (!url) return null;
    try {
      return new URL(url).hostname;
    } catch {
      return resolution?.destination_domain || null;
    }
  };

  const targetUrl = activeCandidate?.official_url || null;
  const destinationDomain = extractDomain(targetUrl) || resolution?.destination_domain || null;

  const statusMeta = (() => {
    switch (portalStatus) {
      case "verified":
        return {
          label: t("portal.status_verified", "Verified official portal"),
          cls: "bg-emerald-50 text-emerald-800 border-emerald-200",
          icon: ShieldCheck,
        };
      case "admissions_page_only":
        return {
          label: t(
            "portal.status_admissions_only",
            "Official admissions page identified; application destination not confirmed"
          ),
          cls: "bg-sky-50 text-sky-800 border-sky-200",
          icon: Info,
        };
      case "needs_verification":
        return {
          label: t("portal.status_needs_verification", "Needs verification"),
          cls: "bg-amber-50 text-amber-900 border-amber-200",
          icon: AlertTriangle,
        };
      case "link_unavailable":
        return {
          label: t("portal.status_unavailable", "Link unavailable"),
          cls: "bg-rose-50 text-rose-800 border-rose-200",
          icon: ShieldAlert,
        };
      default:
        return {
          label: t("portal.status_none", "No verified application destination available"),
          cls: "bg-zinc-100 text-zinc-700 border-zinc-200",
          icon: AlertTriangle,
        };
    }
  })();

  const StatusIcon = statusMeta.icon;

  const handleOpenPortal = async () => {
    if (!targetUrl) return;
    if (!activeVerified && !ackUnverified) return;
    setBusy(true);
    try {
      if (onLaunchRecorded) {
        await onLaunchRecorded(activeCandidate, targetUrl, ackUnverified);
      } else {
        window.open(targetUrl, "_blank", "noopener,noreferrer");
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      data-testid="official-portal-card"
      className={`rounded-2xl border border-zinc-200 bg-white ${compact ? "p-4" : "p-6"} shadow-xs space-y-4`}
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-zinc-100 pb-3.5">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-wider text-indigo-700 flex items-center gap-1.5">
            <Globe2 className="h-3.5 w-3.5" />
            {t("portal.eyebrow", "Official University Application Portal")}
          </div>
          <h3 className="text-base font-extrabold text-zinc-900 mt-0.5">{institutionName}</h3>
        </div>

        {/* Pathway Switcher */}
        <div className="flex items-center gap-1.5 flex-wrap">
          <label className="text-[11px] font-semibold text-zinc-500">
            {t("portal.pathway_label", "Pathway:")}
          </label>
          <select
            aria-label={t("portal.pathway_label", "Application Pathway")}
            value={pathway}
            onChange={(e) => {
              setPathway(e.target.value);
              setAckUnverified(false);
            }}
            className="rounded-lg border border-zinc-300 bg-zinc-50 px-2.5 py-1.5 text-xs font-semibold text-zinc-900"
          >
            <option value="first_year">{t("portal.pw_first_year", "Undergraduate / First-Year")}</option>
            <option value="international_first_year">{t("portal.pw_intl_fy", "International First-Year")}</option>
            <option value="transfer">{t("portal.pw_transfer", "Transfer Applicant")}</option>
            <option value="graduate">{t("portal.pw_graduate", "Graduate (Master's / Doctoral)")}</option>
          </select>
        </div>
      </div>

      {loading ? (
        <div className="h-20 rounded-xl bg-zinc-100 animate-pulse" />
      ) : (
        <div className="space-y-3.5">
          {/* Verification Status + Destination Domain */}
          <div className="flex flex-wrap items-center gap-2">
            <span className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${statusMeta.cls}`}>
              <StatusIcon className="h-3.5 w-3.5 shrink-0" />
              {statusMeta.label}
            </span>

            {destinationDomain && (
              <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 border border-zinc-200 px-2.5 py-1 text-[11px] font-mono text-zinc-800">
                {t("portal.domain_label", "Destination domain:")} <strong dir="ltr">{destinationDomain}</strong>
              </span>
            )}

            {activeCandidate?.verified_at && (
              <span className="text-[11px] text-zinc-500">
                {t("portal.verified_date", "Verified:")} {new Date(activeCandidate.verified_at).toISOString().slice(0, 10)}
              </span>
            )}
          </div>

          {verifiedRoutes.length > 1 && (
            <div>
              <label className="block text-[11px] font-semibold text-zinc-600 mb-1">
                {t("app.select_portal", "Select Verified Application Portal")}
              </label>
              <select
                value={selectedRouteId}
                onChange={(e) => setSelectedRouteId(e.target.value)}
                className="w-full sm:w-auto rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-medium text-zinc-900"
              >
                {verifiedRoutes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.platform_name}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Active Verified or Unverified Route Details */}
          {activeVerified ? (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3.5 text-xs space-y-1.5">
              <div className="font-bold text-zinc-900 flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                <span>{activeVerified.platform_name}</span>
              </div>
              <div dir="ltr" className="font-mono text-[11px] text-indigo-700 break-all">
                {activeVerified.official_url}
              </div>
              {activeVerified.international_instructions && (
                <p className="text-zinc-700 leading-relaxed pt-1">{activeVerified.international_instructions}</p>
              )}
              <div className="text-[11px] text-zinc-500 pt-1">
                {t("app.source_label", "Source")}: {activeVerified.source_name}
              </div>
            </div>
          ) : needsVerifRoutes.length > 0 ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-xs space-y-2 text-amber-950">
              <div className="flex items-start gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-700 mt-0.5 shrink-0" />
                <div>
                  <p className="font-bold">
                    {t(
                      "portal.fallback_exact",
                      STANDARD_FALLBACK
                    )}
                  </p>
                  <p className="mt-1 text-amber-900">
                    {t("portal.unverified_warning", "Candidate registry link has not been independently verified yet:")}{" "}
                    <span dir="ltr" className="font-mono text-[11px] underline break-all">
                      {needsVerifRoutes[0].official_url}
                    </span>
                  </p>
                </div>
              </div>
              <label className="inline-flex items-center gap-2 text-[11px] font-semibold text-zinc-800 cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={ackUnverified}
                  onChange={(e) => setAckUnverified(e.target.checked)}
                />
                {t(
                  "app.ack_unverified",
                  "I understand this registry URL is unverified and want to open it in a new tab."
                )}
              </label>
            </div>
          ) : (
            <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4 text-xs text-amber-950 space-y-2">
              <div className="flex items-start gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-700 mt-0.5 shrink-0" />
                <p className="font-semibold leading-relaxed">
                  {t("portal.fallback_exact", STANDARD_FALLBACK)}
                </p>
              </div>
            </div>
          )}

          {/* Country / National Application System Reference (e.g., Études en France, Parcoursup, UCAS, OUAC, uni-assist) */}
          {!activeVerified && countrySystemRoutes.length > 0 && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-3.5 text-xs space-y-1.5">
              <div className="font-bold text-indigo-950">
                {t("portal.national_system_heading", "Verified National / Centralized Admissions System for this Country:")}
              </div>
              {countrySystemRoutes.map((nr) => (
                <div key={nr.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-1">
                  <div>
                    <div className="font-semibold text-zinc-900">{nr.platform_name}</div>
                    {nr.international_instructions && (
                      <div className="text-[11px] text-zinc-600">{nr.international_instructions}</div>
                    )}
                  </div>
                  <a
                    href={nr.official_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 rounded-lg border border-indigo-300 bg-white px-2.5 py-1.5 text-[11px] font-bold text-indigo-700 hover:bg-indigo-50 shrink-0"
                  >
                    {nr.destination_domain || "Official System"} <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              ))}
            </div>
          )}

          {/* Primary Button + Official Admissions / University Links + External Handoff Notice */}
          <div className="pt-1 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              {targetUrl ? (
                <button
                  type="button"
                  data-testid="open-official-portal-btn"
                  disabled={busy || (!activeVerified && !ackUnverified)}
                  onClick={handleOpenPortal}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-bold text-white shadow-xs hover:bg-indigo-700 disabled:opacity-45 transition-colors"
                >
                  <ExternalLink className="h-4 w-4" />
                  {t("portal.open_btn", "Open Official Application Portal")}
                </button>
              ) : null}

              {resolution?.admissions_website && (
                <a
                  href={resolution.admissions_website}
                  target="_blank"
                  rel="noopener noreferrer"
                  data-testid="official-admissions-website-link"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
                >
                  {t("portal.visit_admissions", "Official Admissions Website")}
                  <ExternalLink className="h-3.5 w-3.5 text-zinc-500" />
                </a>
              )}

              {resolution?.official_website && resolution.official_website !== resolution.admissions_website && (
                <a
                  href={resolution.official_website}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-zinc-600 hover:text-zinc-900 hover:underline px-2 py-1.5"
                >
                  {t("univ.official_website", "Official Website")} <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          </div>

          {/* Leaving UniGlobe Handoff Explanation */}
          <p className="text-[11px] text-zinc-500 border-t border-zinc-100 pt-2.5">
            {t(
              "portal.leaving_notice",
              "External Handoff Notice: Opening an external portal launches a new browser tab on the university's or national system's domain while preserving your UniGlobe application workspace. UniGlobe never creates accounts or submits applications automatically."
            )}
          </p>
        </div>
      )}
    </div>
  );
}
