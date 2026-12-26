"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  ExternalLink,
  Globe2,
  Loader2,
  Lock,
  Search,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import {
  countryCodeToFlag,
  fetchIntegrationDirectory,
  IntegrationDirectoryResponse,
  UniversityIntegrationRecord,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

const ALL_STATUSES = [
  "not_integrated",
  "researching",
  "in_development",
  "pending_authorization",
  "approved",
  "active",
  "temporarily_unavailable",
  "deprecated",
] as const;

const STATUS_META: Record<string, { label: string; badge: string }> = {
  not_integrated: {
    label: "Not Integrated (External Portal Handoff)",
    badge: "bg-zinc-100 text-zinc-700 border-zinc-200",
  },
  researching: {
    label: "Researching Official Specification",
    badge: "bg-sky-50 text-sky-800 border-sky-200",
  },
  in_development: {
    label: "Adapter In Development",
    badge: "bg-indigo-50 text-indigo-800 border-indigo-200",
  },
  pending_authorization: {
    label: "Pending Institutional Authorization",
    badge: "bg-amber-50 text-amber-900 border-amber-200",
  },
  approved: {
    label: "Approved Institutional Partnership",
    badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
  active: {
    label: "Active Authorized Submission",
    badge: "bg-emerald-100 text-emerald-950 border-emerald-300",
  },
  temporarily_unavailable: {
    label: "Temporarily Unavailable",
    badge: "bg-orange-50 text-orange-900 border-orange-200",
  },
  deprecated: {
    label: "Deprecated",
    badge: "bg-stone-100 text-stone-700 border-stone-200",
  },
};

const METHOD_LABELS: Record<string, string> = {
  native_api: "Native Direct University API",
  authorized_institution_integration: "Authorized Institution Integration",
  approved_application_network: "Approved National / Application Network",
  institution_approved_secure_handoff: "Institution-Approved Secure Package Handoff",
  external_portal: "Official External University Portal Fallback",
};

export default function UniversityIntegrationDirectoryPage() {
  const { t } = useI18n();
  const [searchInput, setSearchInput] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [methodFilter, setMethodFilter] = useState("");
  const [pathwayFilter, setPathwayFilter] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState<IntegrationDirectoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQ(searchInput.trim());
      setPage(1);
    }, 240);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchIntegrationDirectory({
        q: debouncedQ || undefined,
        integration_status: statusFilter || undefined,
        submission_method: methodFilter || undefined,
        pathway: pathwayFilter || undefined,
        page,
        page_size: 25,
      });
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load University Integration Directory."
      );
    } finally {
      setLoading(false);
    }
  }, [debouncedQ, statusFilter, methodFilter, pathwayFilter, page]);

  useEffect(() => {
    loadDirectory();
  }, [loadDirectory]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <Link
            href="/applications"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:underline mb-2"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Application Workspaces</span>
          </Link>
          <h1
            data-testid="integrations-directory-heading"
            className="text-2xl sm:text-3xl font-extrabold text-zinc-950 tracking-tight"
          >
            {t("integrations.title", "University Application Integration Directory")}
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-zinc-600 max-w-3xl">
            Transparent registry of every catalog university&apos;s application submission capability,
            authorization state, supported applicant pathways, and official portal fallback behavior.
          </p>
        </div>
      </div>

      {/* Honest Institutional Authorization Policy Banner */}
      <div
        data-testid="integration-policy-banner"
        className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 text-xs text-indigo-950 flex items-start gap-3"
      >
        <ShieldAlert className="h-5 w-5 text-indigo-700 shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-bold">
            Strict Institutional Authorization Standard (Zero Unauthorized Scraping or Unapproved Submission)
          </p>
          <p className="leading-relaxed text-indigo-900">
            {data?.policy_notice ||
              "Only institutional integrations with status 'approved' or 'active', documented institutional authorization, and verified production credentials enable direct native application transmission. All other institutions preserve your completed UniGlobe application package and generate an honest Official External Portal Handoff summary."}
          </p>
        </div>
      </div>

      {/* 8-State Registry Status Summary Strip */}
      <div
        data-testid="integration-status-summary"
        className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5"
      >
        {ALL_STATUSES.map((st) => {
          const count = data?.status_counts?.[st] ?? 0;
          const active = statusFilter === st;
          return (
            <button
              key={st}
              type="button"
              data-testid={`integration-status-pill-${st}`}
              onClick={() => {
                setStatusFilter((prev) => (prev === st ? "" : st));
                setPage(1);
              }}
              className={`rounded-2xl border p-3 text-left transition-all ${
                active
                  ? "border-indigo-600 bg-indigo-50/70 ring-1 ring-indigo-600"
                  : "border-zinc-200 bg-white hover:border-zinc-300"
              }`}
            >
              <div className="text-lg font-extrabold text-zinc-950">{count.toLocaleString()}</div>
              <div className="mt-0.5 text-[10px] font-bold uppercase tracking-wide text-zinc-500">
                {st.replace(/_/g, " ")}
              </div>
            </button>
          );
        })}
      </div>

      {/* Search & Filters */}
      <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-2xs grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
          <input
            type="text"
            data-testid="integrations-search-input"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            placeholder="Search university, acronym, or city..."
            className="w-full rounded-xl border border-zinc-300 bg-white pl-9 pr-3 py-2 text-xs text-zinc-900 focus:border-indigo-600 focus:outline-hidden"
          />
        </div>

        <select
          aria-label="Filter by integration status"
          data-testid="integrations-status-select"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
        >
          <option value="">All 8 Integration Statuses</option>
          {ALL_STATUSES.map((st) => (
            <option key={st} value={st}>
              {STATUS_META[st]?.label || st}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by submission method"
          value={methodFilter}
          onChange={(e) => {
            setMethodFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
        >
          <option value="">All 5 Provider Categories</option>
          {Object.entries(METHOD_LABELS).map(([k, label]) => (
            <option key={k} value={k}>
              {label}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by applicant pathway"
          value={pathwayFilter}
          onChange={(e) => {
            setPathwayFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
        >
          <option value="">All Applicant Pathways</option>
          <option value="first_year">First-Year Undergraduate</option>
          <option value="transfer">Transfer Undergraduate</option>
        </select>
      </div>

      {/* Results List */}
      {loading ? (
        <div className="rounded-2xl border border-zinc-200 bg-white p-12 text-center">
          <Loader2 className="mx-auto h-6 w-6 animate-spin text-indigo-600" />
          <p className="mt-2 text-xs font-medium text-zinc-600">
            Loading University Submission Integration Registry...
          </p>
        </div>
      ) : error ? (
        <div
          role="alert"
          className="rounded-2xl border border-red-200 bg-red-50 p-6 text-xs text-red-900 flex items-center justify-between"
        >
          <span className="inline-flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-red-600" />
            {error}
          </span>
          <button
            type="button"
            onClick={loadDirectory}
            className="rounded-lg bg-red-700 px-3 py-1.5 text-white font-bold"
          >
            Retry
          </button>
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-12 text-center">
          <Globe2 className="mx-auto h-8 w-8 text-zinc-400" />
          <p className="mt-2 text-sm font-bold text-zinc-900">
            No institutions match the current integration filter
          </p>
          <button
            type="button"
            onClick={() => {
              setSearchInput("");
              setStatusFilter("");
              setMethodFilter("");
              setPathwayFilter("");
              setPage(1);
            }}
            className="mt-3 rounded-xl border border-zinc-200 px-3.5 py-1.5 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
          >
            Reset Filters
          </button>
        </div>
      ) : (
        <div className="space-y-3">
          {data.items.map((item: UniversityIntegrationRecord) => {
            const meta = STATUS_META[item.integration_status] || STATUS_META.not_integrated;
            return (
              <div
                key={item.institution_id}
                data-testid={`integration-row-${item.institution_id}`}
                className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-2xs flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${meta.badge}`}
                    >
                      {meta.label}
                    </span>
                    {item.direct_native_submission_enabled ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[10px] font-bold text-white">
                        <CheckCircle2 className="h-3 w-3" />
                        Direct Native Submission Enabled
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 border border-zinc-200 px-2.5 py-0.5 text-[10px] font-semibold text-zinc-700">
                        <Lock className="h-3 w-3" />
                        Direct Transmission Disabled (External Portal Fallback)
                      </span>
                    )}
                  </div>

                  <h2 className="text-base font-extrabold text-zinc-950 flex items-center gap-2">
                    <span>{countryCodeToFlag(item.country_code)}</span>
                    <Link
                      href={`/universities/${item.institution_id}`}
                      className="hover:text-indigo-700 hover:underline"
                    >
                      {item.official_institution_name}
                    </Link>
                  </h2>

                  <p className="text-xs text-zinc-600">
                    Method:{" "}
                    <strong className="text-zinc-800">
                      {METHOD_LABELS[item.submission_method] || item.submission_method}
                    </strong>{" "}
                    • Provider: <code className="text-[11px]">{item.integration_provider}</code> •
                    Authorization: <strong className="text-zinc-800">{item.authorization_status}</strong> •
                    Pathways:{" "}
                    <strong className="text-zinc-800">
                      {item.supported_applicant_pathways.join(", ")}
                    </strong>
                  </p>
                  {item.notes && (
                    <p className="text-[11px] text-zinc-500 leading-relaxed">{item.notes}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {item.official_source_url && (
                    <a
                      href={item.official_source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-3 py-2 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
                    >
                      <Building2 className="h-3.5 w-3.5 text-zinc-500" />
                      <span>{item.official_source_name || "Official Source"}</span>
                      <ExternalLink className="h-3 w-3 text-zinc-400" />
                    </a>
                  )}
                  <Link
                    href={`/universities/${item.institution_id}`}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-bold text-indigo-800 hover:bg-indigo-100"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    <span>Institution Profile</span>
                  </Link>
                </div>
              </div>
            );
          })}

          {/* Pagination */}
          {data.total > data.page_size && (
            <div className="flex items-center justify-between pt-3 text-xs text-zinc-600">
              <span>
                Showing page {data.page} of {Math.ceil(data.total / data.page_size)} ({data.total.toLocaleString()}{" "}
                institutions)
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 font-semibold disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page * data.page_size >= data.total}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-xl border border-zinc-200 bg-white px-3 py-1.5 font-semibold disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
