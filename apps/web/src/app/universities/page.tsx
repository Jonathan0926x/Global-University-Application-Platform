"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Building2,
  Search,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  GraduationCap,
  Globe2,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  Database,
  Users,
  DollarSign,
  SlidersHorizontal,
} from "lucide-react";
import {
  searchInstitutions,
  fetchInstitutionFilters,
  fetchCountries,
  createApplication,
  InstitutionV3,
  InstitutionFilterOptions,
  CountryItem,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

const SOURCE_LABELS: Record<string, string> = {
  ipeds: "NCES IPEDS",
  college_scorecard: "College Scorecard",
  openalex_ror: "OpenAlex / ROR",
  official_website: "Official Website",
};

const TYPE_KEYS = [
  "university",
  "liberal_arts_college",
  "community_college",
  "technical_college",
  "vocational",
  "branch_campus",
  "specialized",
  "other",
] as const;

export default function UniversitiesPage() {
  const router = useRouter();
  const { t, formatNumber, language: uiLanguage } = useI18n();
  const displayCountryName = (code: string, fallback: string) => {
    try {
      return new Intl.DisplayNames([uiLanguage.tag], { type: "region" }).of(code.toUpperCase()) || fallback;
    } catch {
      return fallback;
    }
  };

  const [institutions, setInstitutions] = useState<InstitutionV3[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const limit = 24;

  const [filters, setFilters] = useState<InstitutionFilterOptions | null>(null);
  const [countries, setCountries] = useState<CountryItem[]>([]);
  const [loading, setLoading] = useState(true);

  // Query state
  const [searchInput, setSearchInput] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [country, setCountry] = useState("");
  const [region, setRegion] = useState("");
  const [language, setLanguage] = useState("");
  const [degreeLevel, setDegreeLevel] = useState("");
  const [stateCode, setStateCode] = useState("");
  const [instType, setInstType] = useState("");
  const [control, setControl] = useState("");
  const [tuitionMax, setTuitionMax] = useState("");
  const [enrollmentMin, setEnrollmentMin] = useState("");
  const [filterPathway, setFilterPathway] = useState<"all" | "transfer" | "first_year">("all");
  const [sortBy, setSortBy] = useState("relevance");

  const [applyingId, setApplyingId] = useState<string | null>(null);
  const [createdNotice, setCreatedNotice] = useState<string | null>(null);
  const [errorNotice, setErrorNotice] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQ(searchInput);
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    async function loadMeta() {
      const [filterData, countryData] = await Promise.all([
        fetchInstitutionFilters(),
        fetchCountries(),
      ]);
      setFilters(filterData);
      setCountries(countryData);
    }
    loadMeta();
  }, []);

  const loadResults = useCallback(async () => {
    setLoading(true);
    try {
      const res = await searchInstitutions({
        q: debouncedQ || undefined,
        country: country || undefined,
        region: region || undefined,
        language: language || undefined,
        degree_level: degreeLevel || undefined,
        state: stateCode || undefined,
        type: instType || undefined,
        control: control || undefined,
        accepts_transfer: filterPathway === "transfer" ? true : undefined,
        accepts_first_year: filterPathway === "first_year" ? true : undefined,
        tuition_max: tuitionMax ? Number(tuitionMax) : undefined,
        enrollment_min: enrollmentMin ? Number(enrollmentMin) : undefined,
        sort: sortBy,
        page,
        limit,
      });
      setInstitutions(res.items);
      setTotal(res.total);
    } catch (err) {
      console.error("Failed to search institutions:", err);
    } finally {
      setLoading(false);
    }
  }, [debouncedQ, country, region, language, degreeLevel, stateCode, instType, control, filterPathway, tuitionMax, enrollmentMin, sortBy, page]);

  useEffect(() => {
    loadResults();
  }, [loadResults]);

  const handleStartApplication = async (inst: InstitutionV3, pathway: "first_year" | "transfer") => {
    setApplyingId(inst.id);
    setErrorNotice(null);
    try {
      await createApplication(inst.id, pathway);
      setCreatedNotice(
        t("univ.created_notice", "Application workspace created for {name}. Redirecting to your tracker...").replace(
          "{name}",
          inst.official_name
        )
      );
      setTimeout(() => {
        router.push("/applications");
      }, 900);
    } catch (err) {
      console.error("Failed to create application:", err);
      setErrorNotice(t("univ.create_error", "Could not create workspace. Please sign in and try again."));
      setApplyingId(null);
    }
  };

  const resetFilters = () => {
    setSearchInput("");
    setDebouncedQ("");
    setCountry("");
    setRegion("");
    setLanguage("");
    setDegreeLevel("");
    setStateCode("");
    setInstType("");
    setControl("");
    setTuitionMax("");
    setEnrollmentMin("");
    setFilterPathway("all");
    setSortBy("relevance");
    setPage(1);
  };

  const formatMoneyOrUnavailable = (amount?: number | null, currency: string = "USD") => {
    if (amount === null || amount === undefined) {
      return t("common.not_reported", "Not Reported");
    }
    return `${currency === "USD" ? "$" : `${currency} `}${formatNumber(Math.round(amount))}`;
  };

  const typeLabel = (val: string) => t(`univ.type_${val}`, val);
  const controlLabel = (val: string) => t(`univ.control_${val}`, val);

  const hasActiveFilter = Boolean(
    debouncedQ ||
      country ||
      region ||
      language ||
      degreeLevel ||
      stateCode ||
      instType ||
      control ||
      tuitionMax ||
      enrollmentMin ||
      filterPathway !== "all"
  );

  const totalPages = Math.max(1, Math.ceil(total / limit));
  const countryNameMap = Object.fromEntries(countries.map((c) => [c.code, c.name]));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand-600">
            <Globe2 className="w-4 h-4" /> {t("univ.badge", "Global Admissions Directory")}
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 mt-1">
            {t("univ.title", "Global University Directory")}
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            {t(
              "univ.subtitle",
              "Discover accredited institutions across 40+ countries. Incomplete admissions data is clearly marked as needing verification."
            )}
          </p>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          {filters && (
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100 border border-slate-200 text-xs font-medium text-slate-800">
              <Database className="w-3.5 h-3.5" />
              <span>
                {formatNumber(filters.total_institutions)}{" "}
                {t("univ.institutions_indexed", "Institutions Indexed")}
              </span>
            </div>
          )}
          <Link
            href="/dashboard"
            className="px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold hover:bg-slate-50 text-slate-700 transition-colors"
          >
            {t("nav.student_os", "Student OS")}
          </Link>
        </div>
      </div>

      {createdNotice && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-800 text-sm flex items-center gap-2">
          <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
          <span>{createdNotice}</span>
        </div>
      )}

      {errorNotice && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-red-800 text-sm flex items-center gap-2">
          <AlertCircle className="w-5 h-5 text-red-600 shrink-0" />
          <span>{errorNotice}</span>
        </div>
      )}

      {/* Search & Multi-Faceted Filter Bar */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row gap-3">
          {/* Full-text Search Input */}
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder={t("univ.search_placeholder", "Search university, city, or acronym...")}
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:bg-white"
            />
          </div>

          {/* Pathway Pills */}
          <div className="flex items-center gap-2 overflow-x-auto pb-1 lg:pb-0">
            <button
              onClick={() => { setFilterPathway("all"); setPage(1); }}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-colors ${
                filterPathway === "all"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {t("univ.filter_all", "All Institutions")}
            </button>
            <button
              onClick={() => { setFilterPathway("transfer"); setPage(1); }}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-colors ${
                filterPathway === "transfer"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {t("univ.filter_transfer", "Accepts Transfer")}
            </button>
            <button
              onClick={() => { setFilterPathway("first_year"); setPage(1); }}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-colors ${
                filterPathway === "first_year"
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {t("univ.filter_first_year", "Accepts First-Year")}
            </button>
          </div>
        </div>

        {/* Faceted Dropdowns */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-3 pt-2 border-t border-slate-100">
          {/* Region Filter */}
          <select
            aria-label={t("univ.aria_region", "Filter by region")}
            value={region}
            onChange={(e) => { setRegion(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_region", "All Regions")}</option>
            {filters?.regions?.map((r) => (
              <option key={r.region} value={r.region}>
                {t(`region.${r.region}`, r.region)} ({formatNumber(r.count)})
              </option>
            ))}
          </select>

          {/* Language Filter */}
          <select
            aria-label={t("univ.aria_language", "Filter by instruction language")}
            value={language}
            onChange={(e) => { setLanguage(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_language", "Instruction Language")}</option>
            <option value="fr">Français (fr)</option>
            <option value="en">English (en)</option>
            <option value="ht">Kreyòl (ht)</option>
            <option value="de">Deutsch (de)</option>
            <option value="es">Español (es)</option>
            <option value="nl">Nederlands (nl)</option>
            <option value="it">Italiano (it)</option>
            <option value="ja">日本語 (ja)</option>
            <option value="ko">한국어 (ko)</option>
            <option value="zh">中文 (zh)</option>
            <option value="ar">العربية (ar)</option>
          </select>

          {/* Degree Level Filter */}
          <select
            aria-label={t("univ.aria_degree", "Filter by degree level")}
            value={degreeLevel}
            onChange={(e) => { setDegreeLevel(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_degree", "Degree Level")}</option>
            <option value="undergraduate">{t("univ.degree_undergrad", "Undergraduate / Bachelor")}</option>
            <option value="graduate">{t("univ.degree_grad", "Graduate / Master / PhD")}</option>
          </select>

          {/* Country Filter */}
          <select
            aria-label={t("univ.aria_country", "Filter by country")}
            value={country}
            onChange={(e) => {
              setCountry(e.target.value);
              if (e.target.value && e.target.value !== "US") setStateCode("");
              setPage(1);
            }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_country", "All Countries")}</option>
            {filters?.countries.map((c) => (
              <option key={c.code} value={c.code}>
                {displayCountryName(c.code, countryNameMap[c.code] || c.code)} ({formatNumber(c.count)})
              </option>
            ))}
          </select>

          {/* State Filter */}
          <select
            aria-label={t("univ.aria_state", "Filter by US state")}
            value={stateCode}
            onChange={(e) => { setStateCode(e.target.value); setPage(1); }}
            disabled={country !== "" && country !== "US"}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium disabled:opacity-50"
          >
            <option value="">{t("univ.filter_state", "All States (US)")}</option>
            {filters?.us_states.map((st) => (
              <option key={st} value={st}>{st}</option>
            ))}
          </select>

          {/* Institution Type */}
          <select
            aria-label={t("univ.aria_type", "Filter by institution type")}
            value={instType}
            onChange={(e) => { setInstType(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_type", "All Institution Types")}</option>
            {TYPE_KEYS.map((val) => (
              <option key={val} value={val}>{typeLabel(val)}</option>
            ))}
          </select>

          {/* Control Type (Public/Private) */}
          <select
            aria-label={t("univ.aria_control", "Filter by public or private")}
            value={control}
            onChange={(e) => { setControl(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_control", "Public & Private")}</option>
            <option value="public">{t("univ.control_public", "Public")}</option>
            <option value="private_nonprofit">{t("univ.control_private_nonprofit", "Private Nonprofit")}</option>
            <option value="private_forprofit">{t("univ.control_private_forprofit", "Private For-Profit")}</option>
          </select>

          {/* Tuition Max */}
          <select
            aria-label={t("univ.aria_tuition", "Filter by max tuition")}
            value={tuitionMax}
            onChange={(e) => { setTuitionMax(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_tuition", "Any Reported Tuition")}</option>
            {[5000, 10000, 20000, 35000, 50000].map((val) => (
              <option key={val} value={String(val)}>
                {t("univ.tuition_under", "Under {amount} / yr").replace("{amount}", `$${formatNumber(val)}`)}
              </option>
            ))}
          </select>

          {/* Min Enrollment */}
          <select
            aria-label={t("univ.aria_size", "Filter by minimum enrollment")}
            value={enrollmentMin}
            onChange={(e) => { setEnrollmentMin(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_size", "Any Size")}</option>
            {[1000, 5000, 15000, 30000].map((val) => (
              <option key={val} value={String(val)}>
                {t("univ.size_plus", "{count}+ Students").replace("{count}", formatNumber(val))}
              </option>
            ))}
          </select>

          {/* Sort */}
          <select
            aria-label={t("univ.aria_sort", "Sort institutions")}
            value={sortBy}
            onChange={(e) => { setSortBy(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="relevance">{t("univ.sort_relevance", "Relevance")}</option>
            <option value="enrollment_desc">{t("univ.sort_enrollment", "Largest Enrollment")}</option>
            <option value="tuition_asc">{t("univ.sort_tuition", "Lowest Tuition")}</option>
            <option value="name_asc">{t("univ.sort_name", "A–Z")}</option>
          </select>
        </div>

        {/* Result Summary & Reset */}
        <div className="flex items-center justify-between text-xs text-slate-600 pt-1">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="w-3.5 h-3.5 text-slate-500" />
            <span>
              {t("univ.showing", "Showing")}{" "}
              <strong className="text-slate-900">
                {total === 0 ? 0 : (page - 1) * limit + 1}–{Math.min(page * limit, total)}
              </strong>{" "}
              {t("common.of", "of")}{" "}
              <strong className="text-slate-900">{formatNumber(total)}</strong>{" "}
              {t("univ.matching_institutions", "matching institutions")}
            </span>
          </div>
          {hasActiveFilter && (
            <button onClick={resetFilters} className="text-brand-600 hover:underline font-medium">
              {t("univ.reset_filters", "Reset All Filters")}
            </button>
          )}
        </div>
      </div>

      {/* Institutions Grid */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-64 rounded-2xl border border-slate-200 bg-white animate-pulse p-6" />
          ))}
        </div>
      ) : institutions.length === 0 ? (
        <div className="text-center py-16 bg-white border border-slate-200 rounded-2xl">
          <Building2 className="w-10 h-10 text-slate-400 mx-auto mb-3" />
          <p className="text-sm font-semibold text-slate-700">
            {t("univ.empty_title", "No institutions matched your current filter combination.")}
          </p>
          <button onClick={resetFilters} className="mt-3 text-xs font-semibold text-brand-600 hover:underline">
            {t("univ.empty_cta", "Clear filters to explore all {count} records").replace(
              "{count}",
              filters ? formatNumber(filters.total_institutions) : ""
            )}
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {institutions.map((inst) => (
            <div
              key={inst.id}
              className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm hover:shadow-md transition-all flex flex-col justify-between"
            >
              <div>
                {/* Top badges row */}
                <div className="flex items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                      {typeLabel(inst.institution_type)}
                    </span>
                    {inst.control_type && (
                      <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700">
                        {controlLabel(inst.control_type)}
                      </span>
                    )}
                  </div>
                  {inst.is_verified ? (
                    <span
                      className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1 shrink-0"
                      title={`${t("univ.verified_via", "Verified via")} ${SOURCE_LABELS[inst.primary_source || ""] || inst.primary_source || ""}`}
                    >
                      <ShieldCheck className="w-3 h-3" />
                      {t("univ.badge_verified", "VERIFIED")}
                    </span>
                  ) : (
                    <span
                      className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 shrink-0"
                      title={t(
                        "univ.needs_verif_tooltip",
                        "Admissions requirements, deadlines, tuition, and application portal require verification."
                      )}
                    >
                      {t("univ.badge_needs_verification", "NEEDS VERIFICATION")}
                    </span>
                  )}
                </div>

                {/* Institution Name & Location */}
                <div className="mt-3">
                  <Link href={`/universities/${inst.id}`} className="group">
                    <h3 className="text-base font-bold text-slate-900 group-hover:text-brand-600 transition-colors leading-snug">
                      {inst.official_name}
                    </h3>
                  </Link>
                  <p className="text-xs text-slate-600 mt-1">
                    {[inst.city, inst.state_province, inst.country_code].filter(Boolean).join(", ")}
                    {inst.ipeds_unit_id && (
                      <span className="ml-2 font-mono text-[10px] text-slate-500">
                        IPEDS: {inst.ipeds_unit_id}
                      </span>
                    )}
                  </p>
                </div>

                {/* Verified Metrics Grid (distinguishing Not Reported from 0) */}
                <div className="mt-4 grid grid-cols-2 gap-2.5 text-xs">
                  <div className="rounded-xl bg-slate-50 p-2.5 border border-slate-200/80">
                    <div className="text-[10px] text-slate-500 flex items-center gap-1 font-medium">
                      <DollarSign className="w-3 h-3" /> {t("univ.tuition_in_state", "In-State / Resident")}
                    </div>
                    <div
                      className={`font-semibold mt-0.5 ${
                        inst.tuition_in_state == null ? "text-slate-500 italic font-normal" : "text-slate-900"
                      }`}
                    >
                      {formatMoneyOrUnavailable(inst.tuition_in_state, inst.currency)}
                    </div>
                  </div>

                  <div className="rounded-xl bg-slate-50 p-2.5 border border-slate-200/80">
                    <div className="text-[10px] text-slate-500 flex items-center gap-1 font-medium">
                      <DollarSign className="w-3 h-3" /> {t("univ.tuition_out_of_state", "Out-of-State / Intl.")}
                    </div>
                    <div
                      className={`font-semibold mt-0.5 ${
                        inst.tuition_out_of_state == null ? "text-slate-500 italic font-normal" : "text-slate-900"
                      }`}
                    >
                      {formatMoneyOrUnavailable(inst.tuition_out_of_state, inst.currency)}
                    </div>
                  </div>

                  <div className="rounded-xl bg-slate-50 p-2.5 border border-slate-200/80">
                    <div className="text-[10px] text-slate-500 flex items-center gap-1 font-medium">
                      <Users className="w-3 h-3" /> {t("univ.enrollment", "Enrollment")}
                    </div>
                    <div
                      className={`font-semibold mt-0.5 ${
                        inst.total_enrollment == null ? "text-slate-500 italic font-normal" : "text-slate-900"
                      }`}
                    >
                      {inst.total_enrollment == null
                        ? t("common.not_reported", "Not Reported")
                        : formatNumber(inst.total_enrollment)}
                    </div>
                  </div>

                  <div className="rounded-xl bg-slate-50 p-2.5 border border-slate-200/80">
                    <div className="text-[10px] text-slate-500 font-medium">
                      {t("univ.acceptance_rate", "Acceptance Rate")}
                    </div>
                    <div
                      className={`font-semibold mt-0.5 ${
                        inst.acceptance_rate == null ? "text-slate-500 italic font-normal" : "text-slate-900"
                      }`}
                    >
                      {inst.acceptance_rate == null
                        ? t("common.not_reported", "Not Reported")
                        : `${inst.acceptance_rate}%`}
                    </div>
                  </div>
                </div>
              </div>

              {/* Footer Actions */}
              <div className="mt-5 pt-4 border-t border-slate-100 space-y-2.5">
                <div className="flex items-center justify-between text-xs">
                  <Link
                    href={`/universities/${inst.id}`}
                    className="font-semibold text-brand-600 hover:underline flex items-center gap-1"
                  >
                    {t("univ.view_profile", "View Intelligence Profile")} <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                  {inst.official_website && (
                    <a
                      href={inst.official_website}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-slate-500 hover:text-slate-900 flex items-center gap-1"
                      title={t("univ.official_website", "Official Website")}
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>

                <div className="flex gap-2">
                  {inst.accepts_transfer && (
                    <button
                      onClick={() => handleStartApplication(inst, "transfer")}
                      disabled={applyingId === inst.id}
                      className="flex-1 py-1.5 px-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-[11px] font-semibold transition-colors disabled:opacity-50"
                    >
                      {applyingId === inst.id
                        ? t("common.creating", "Creating...")
                        : t("univ.start_transfer", "Start Transfer")}
                    </button>
                  )}
                  {inst.accepts_first_year && (
                    <button
                      onClick={() => handleStartApplication(inst, "first_year")}
                      disabled={applyingId === inst.id}
                      className="flex-1 py-1.5 px-2.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-800 text-[11px] font-semibold transition-colors disabled:opacity-50 flex items-center justify-center gap-1"
                    >
                      <GraduationCap className="w-3 h-3" /> {t("common.first_year", "First-Year")}
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Pagination Controls */}
      {total > limit && (
        <div className="flex items-center justify-between bg-white border border-slate-200 rounded-2xl px-5 py-3.5 shadow-sm">
          <div className="text-xs text-slate-600">
            {t("common.page", "Page")} <strong className="text-slate-900">{page}</strong>{" "}
            {t("common.of", "of")}{" "}
            <strong className="text-slate-900">{formatNumber(totalPages)}</strong>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-40"
            >
              <ChevronLeft className="w-4 h-4" /> {t("common.previous", "Previous")}
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-40"
            >
              {t("common.next", "Next")} <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
