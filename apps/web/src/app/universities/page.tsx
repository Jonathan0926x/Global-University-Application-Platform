"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Bookmark,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Database,
  DollarSign,
  ExternalLink,
  Filter,
  Globe2,
  GraduationCap,
  Scale,
  Search,
  Share2,
  ShieldCheck,
  SlidersHorizontal,
  Users,
  X,
} from "lucide-react";
import {
  countryCodeToFlag,
  createApplication,
  fetchCountries,
  fetchInstitutionFilters,
  fetchSavedInstitutions,
  InstitutionFilterOptions,
  InstitutionV3,
  removeSavedInstitution,
  SavedInstitutionItem,
  saveInstitutionToShortlist,
  searchInstitutions,
  CountryItem,
  isAbortLikeError,
  SearchRequestSequencer,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";
import { auth } from "@/lib/auth";
import { isStudentPathway, StudentPathway } from "@/lib/pathway-routing";
import { CountryUniversityFilterBar } from "@/components/universities/CountryUniversityFilterBar";
import { normalizeCountryTokenClient, splitCsvUnique } from "@/lib/filter-state";

const SOURCE_LABELS: Record<string, string> = {
  ipeds: "NCES IPEDS",
  college_scorecard: "College Scorecard",
  openalex_ror: "OpenAlex / ROR",
  official_website: "Official Website",
  official_registry_seed: "Official Registry",
  user_supplied_catalog: "Catalog Record",
};

const TYPE_KEYS = [
  "university",
  "liberal_arts_college",
  "community_college",
  "technical_college",
  "vocational",
  "branch_campus",
  "specialized",
  "online",
  "other",
] as const;

const PAGE_SIZES = [12, 24, 48, 96] as const;

function UniversitiesDiscoveryContent() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const { t, formatNumber, language: uiLanguage } = useI18n();

  const displayCountryName = useCallback(
    (code: string, fallback?: string) => {
      try {
        return new Intl.DisplayNames([uiLanguage.tag], { type: "region" }).of(code.toUpperCase()) || fallback || code;
      } catch {
        return fallback || code;
      }
    },
    [uiLanguage.tag]
  );

  // Initialize every filter from URL query params for bookmarkable / shareable state
  const [searchInput, setSearchInput] = useState(searchParams.get("q") || "");
  const [debouncedQ, setDebouncedQ] = useState(searchParams.get("q") || "");
  const [selectedCountries, setSelectedCountries] = useState<string[]>(
    Array.from(
      new Set(
        splitCsvUnique(searchParams.get("country_codes") || searchParams.get("country"))
          .map((c) => normalizeCountryTokenClient(c))
          .filter(Boolean)
      )
    )
  );
  const [selectedInstitutionIds, setSelectedInstitutionIds] = useState<string[]>(
    splitCsvUnique(searchParams.get("institution_ids") || searchParams.get("institution_id"))
  );
  const [savedOnly, setSavedOnly] = useState(searchParams.get("saved") === "true");
  const [region, setRegion] = useState(searchParams.get("region") || "");
  const [stateCode, setStateCode] = useState(searchParams.get("state") || "");
  const [city, setCity] = useState(searchParams.get("city") || "");
  const [language, setLanguage] = useState(searchParams.get("language") || "");
  const [degreeLevel, setDegreeLevel] = useState(searchParams.get("degree") || "");
  const [instType, setInstType] = useState(searchParams.get("type") || "");
  const [control, setControl] = useState(searchParams.get("control") || "");
  const [programQuery, setProgramQuery] = useState(searchParams.get("program") || "");
  const [deliveryMode, setDeliveryMode] = useState(searchParams.get("delivery") || "");
  const [filterPathway, setFilterPathway] = useState<"all" | "transfer" | "first_year">(
    (searchParams.get("pathway") as "all" | "transfer" | "first_year") ||
      (searchParams.get("accepts_transfer") === "true"
        ? "transfer"
        : searchParams.get("accepts_first_year") === "true"
          ? "first_year"
          : "all")
  );
  const [acceptsInternational, setAcceptsInternational] = useState(searchParams.get("intl") === "true");
  const [hasVerifiedPortal, setHasVerifiedPortal] = useState(searchParams.get("portal") === "true");
  const [hasDeadlines, setHasDeadlines] = useState(searchParams.get("deadlines") === "true");
  const [testPolicy, setTestPolicy] = useState(searchParams.get("test_policy") || "");
  const [accreditation, setAccreditation] = useState(searchParams.get("accred") || "");
  const [tuitionMin, setTuitionMin] = useState(searchParams.get("tuition_min") || "");
  const [tuitionMax, setTuitionMax] = useState(searchParams.get("tuition_max") || "");
  const [includeUnreportedTuition, setIncludeUnreportedTuition] = useState(
    searchParams.get("include_unreported") === "true"
  );
  const [currencyFilter, setCurrencyFilter] = useState(searchParams.get("currency") || "");
  const [hasFinancialAid, setHasFinancialAid] = useState(searchParams.get("aid") === "true");
  const [hasScholarships, setHasScholarships] = useState(searchParams.get("scholarships") === "true");
  const [sizeBucket, setSizeBucket] = useState(searchParams.get("size") || "");
  const [enrollmentMin, setEnrollmentMin] = useState(searchParams.get("enr_min") || "");
  const [enrollmentMax, setEnrollmentMax] = useState(searchParams.get("enr_max") || "");
  const [sortBy, setSortBy] = useState(searchParams.get("sort") || "relevance");
  const [page, setPage] = useState(Math.max(1, Number(searchParams.get("page")) || 1));
  const [limit, setLimit] = useState<number>(
    PAGE_SIZES.includes(Number(searchParams.get("limit")) as (typeof PAGE_SIZES)[number])
      ? Number(searchParams.get("limit"))
      : 24
  );

  const [showAdvancedDrawer, setShowAdvancedDrawer] = useState(false);

  // Data state
  const [institutions, setInstitutions] = useState<InstitutionV3[]>([]);
  const [total, setTotal] = useState(0);
  const [filters, setFilters] = useState<InstitutionFilterOptions | null>(null);
  const [countries, setCountries] = useState<CountryItem[]>([]);
  const [savedItems, setSavedItems] = useState<SavedInstitutionItem[]>([]);
  const [compareItems, setCompareItems] = useState<InstitutionV3[]>([]);
  const [showCompareModal, setShowCompareModal] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [conflictDetected, setConflictDetected] = useState(false);
  const [conflictMessage, setConflictMessage] = useState<string | null>(null);

  const [applyingId, setApplyingId] = useState<string | null>(null);
  const [accountPathway, setAccountPathway] = useState<StudentPathway | null>(null);
  const [createdNotice, setCreatedNotice] = useState<string | null>(null);
  const [errorNotice, setErrorNotice] = useState<string | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);
  const searchSeqRef = useRef(new SearchRequestSequencer());

  useEffect(() => {
    const seq = searchSeqRef.current;
    return () => {
      seq.cancelActive();
    };
  }, []);

  // Debounce text search
  useEffect(() => {
    const timer = setTimeout(() => {
      if (debouncedQ !== searchInput) {
        setDebouncedQ(searchInput);
        setPage(1);
      }
    }, 280);
    return () => clearTimeout(timer);
  }, [searchInput, debouncedQ]);

  useEffect(() => {
    const syncPw = () => {
      const sess = auth.getSession();
      if (auth.hasRealSession() && isStudentPathway(sess.user?.applicantType)) {
        const pw = sess.user!.applicantType;
        setAccountPathway(pw);
        if (!searchParams.get("pathway") && !searchParams.get("accepts_transfer") && !searchParams.get("accepts_first_year")) {
          setFilterPathway(pw);
        }
      } else {
        setAccountPathway(null);
      }
    };
    syncPw();
    return auth.onAuthChange(syncPw);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    Promise.all([fetchInstitutionFilters(), fetchCountries(), fetchSavedInstitutions()])
      .then(([filterData, countryData, savedData]) => {
        setFilters(filterData);
        setCountries(countryData);
        setSavedItems(savedData);
      })
      .catch(() => {});
  }, []);

  // Synchronize filter state -> URL query string without full page reload
  const countryParam = useMemo(() => selectedCountries.join(","), [selectedCountries]);
  const institutionIdsParam = useMemo(() => selectedInstitutionIds.join(","), [selectedInstitutionIds]);

  useEffect(() => {
    const qs = new URLSearchParams();
    if (debouncedQ) qs.set("q", debouncedQ);
    if (countryParam) qs.set("country_codes", countryParam);
    if (institutionIdsParam) qs.set("institution_ids", institutionIdsParam);
    if (savedOnly) qs.set("saved", "true");
    if (region) qs.set("region", region);
    if (stateCode) qs.set("state", stateCode);
    if (city) qs.set("city", city);
    if (language) qs.set("language", language);
    if (degreeLevel) qs.set("degree", degreeLevel);
    if (instType) qs.set("type", instType);
    if (control) qs.set("control", control);
    if (programQuery) qs.set("program", programQuery);
    if (deliveryMode) qs.set("delivery", deliveryMode);
    if (filterPathway !== "all") qs.set("pathway", filterPathway);
    if (acceptsInternational) qs.set("intl", "true");
    if (hasVerifiedPortal) qs.set("portal", "true");
    if (hasDeadlines) qs.set("deadlines", "true");
    if (testPolicy) qs.set("test_policy", testPolicy);
    if (accreditation) qs.set("accred", accreditation);
    if (tuitionMin) qs.set("tuition_min", tuitionMin);
    if (tuitionMax) qs.set("tuition_max", tuitionMax);
    if (includeUnreportedTuition) qs.set("include_unreported", "true");
    if (currencyFilter) qs.set("currency", currencyFilter);
    if (hasFinancialAid) qs.set("aid", "true");
    if (hasScholarships) qs.set("scholarships", "true");
    if (sizeBucket) qs.set("size", sizeBucket);
    if (enrollmentMin) qs.set("enr_min", enrollmentMin);
    if (enrollmentMax) qs.set("enr_max", enrollmentMax);
    if (sortBy !== "relevance") qs.set("sort", sortBy);
    if (page > 1) qs.set("page", String(page));
    if (limit !== 24) qs.set("page_size", String(limit));

    const nextQs = qs.toString();
    const targetUrl = nextQs ? `${pathname}?${nextQs}` : pathname;
    router.replace(targetUrl, { scroll: false });
  }, [
    pathname,
    router,
    debouncedQ,
    countryParam,
    institutionIdsParam,
    savedOnly,
    region,
    stateCode,
    city,
    language,
    degreeLevel,
    instType,
    control,
    programQuery,
    deliveryMode,
    filterPathway,
    acceptsInternational,
    hasVerifiedPortal,
    hasDeadlines,
    testPolicy,
    accreditation,
    tuitionMin,
    tuitionMax,
    includeUnreportedTuition,
    currencyFilter,
    hasFinancialAid,
    hasScholarships,
    sizeBucket,
    enrollmentMin,
    enrollmentMax,
    sortBy,
    page,
    limit,
  ]);

  const effectiveInstitutionIds = useMemo(() => {
    if (!savedOnly) return selectedInstitutionIds;
    const savedIds = savedItems.map((s) => s.institution_id);
    if (selectedInstitutionIds.length === 0) return savedIds;
    const savedSet = new Set(savedIds);
    return selectedInstitutionIds.filter((id) => savedSet.has(id));
  }, [savedOnly, savedItems, selectedInstitutionIds]);

  const loadResults = useCallback(async () => {
    if (savedOnly && effectiveInstitutionIds.length === 0) {
      searchSeqRef.current.cancelActive();
      setInstitutions([]);
      setTotal(0);
      setConflictDetected(false);
      setConflictMessage(null);
      setLoading(false);
      return;
    }
    const { seq, signal } = searchSeqRef.current.next();
    setLoading(true);
    setLoadError(null);
    try {
      const res = await searchInstitutions(
        {
          q: debouncedQ || undefined,
          country_codes: countryParam || undefined,
          institution_ids: effectiveInstitutionIds.length > 0 ? effectiveInstitutionIds : undefined,
          region: region || undefined,
          language: language || undefined,
          degree_level: degreeLevel || undefined,
          state: stateCode || undefined,
          city: city.trim() || undefined,
          type: instType || undefined,
          control: control || undefined,
          program: programQuery.trim() || undefined,
          delivery_mode: deliveryMode || undefined,
          accepts_transfer: filterPathway === "transfer" ? true : undefined,
          accepts_first_year: filterPathway === "first_year" ? true : undefined,
          accepts_international: acceptsInternational ? true : undefined,
          has_verified_portal: hasVerifiedPortal ? true : undefined,
          has_deadlines: hasDeadlines ? true : undefined,
          test_policy: testPolicy || undefined,
          accreditation_status: accreditation || undefined,
          tuition_min: tuitionMin ? Number(tuitionMin) : undefined,
          tuition_max: tuitionMax ? Number(tuitionMax) : undefined,
          include_unreported_tuition: includeUnreportedTuition,
          currency: currencyFilter || undefined,
          has_financial_aid: hasFinancialAid ? true : undefined,
          has_scholarships: hasScholarships ? true : undefined,
          size_bucket: sizeBucket || undefined,
          enrollment_min: enrollmentMin ? Number(enrollmentMin) : undefined,
          enrollment_max: enrollmentMax ? Number(enrollmentMax) : undefined,
          sort: sortBy,
          page,
          page_size: limit,
        },
        { signal }
      );
      if (!searchSeqRef.current.isLatest(seq)) return;
      setInstitutions(res.items);
      setTotal(res.total);
      setConflictDetected(Boolean(res.conflict_detected));
      setConflictMessage(res.conflict_message || null);
    } catch (err) {
      if (isAbortLikeError(err) || !searchSeqRef.current.isLatest(seq)) return;
      console.error("Failed to search institutions:", err);
      setLoadError(t("univ.load_error", "Unable to load university catalog. Please check your connection and retry."));
    } finally {
      if (searchSeqRef.current.isLatest(seq)) {
        setLoading(false);
      }
    }
  }, [
    savedOnly,
    effectiveInstitutionIds,
    debouncedQ,
    countryParam,
    region,
    language,
    degreeLevel,
    stateCode,
    city,
    instType,
    control,
    programQuery,
    deliveryMode,
    filterPathway,
    acceptsInternational,
    hasVerifiedPortal,
    hasDeadlines,
    testPolicy,
    accreditation,
    tuitionMin,
    tuitionMax,
    includeUnreportedTuition,
    currencyFilter,
    hasFinancialAid,
    hasScholarships,
    sizeBucket,
    enrollmentMin,
    enrollmentMax,
    sortBy,
    page,
    limit,
    t,
  ]);

  useEffect(() => {
    loadResults();
  }, [loadResults]);

  const savedIdSet = useMemo(() => new Set(savedItems.map((s) => s.institution_id)), [savedItems]);
  const compareIdSet = useMemo(() => new Set(compareItems.map((c) => c.id)), [compareItems]);

  const handleToggleSave = async (inst: InstitutionV3) => {
    setErrorNotice(null);
    try {
      if (savedIdSet.has(inst.id)) {
        await removeSavedInstitution(inst.id);
        setSavedItems((prev) => prev.filter((s) => s.institution_id !== inst.id));
      } else {
        const added = await saveInstitutionToShortlist(inst.id, "interested");
        setSavedItems((prev) => [added, ...prev]);
      }
    } catch (err) {
      setErrorNotice(
        err instanceof Error
          ? err.message
          : t("auth.sign_in_required", "Please sign in to save your personal profile, applications, and documents.")
      );
    }
  };

  const handleToggleCompare = (inst: InstitutionV3) => {
    setCompareItems((prev) => {
      if (prev.some((p) => p.id === inst.id)) {
        return prev.filter((p) => p.id !== inst.id);
      }
      if (prev.length >= 4) return prev;
      return [...prev, inst];
    });
  };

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
      }, 750);
    } catch {
      setErrorNotice(t("univ.create_error", "Could not create workspace. Please sign in and try again."));
      setApplyingId(null);
    }
  };

  const toggleCountrySelection = (code: string) => {
    if (!code) {
      setSelectedCountries([]);
      setPage(1);
      return;
    }
    setSelectedCountries((prev) => {
      const next = prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code];
      if (!next.includes("US")) setStateCode("");
      return next;
    });
    setPage(1);
  };

  const resetFilters = () => {
    setSearchInput("");
    setDebouncedQ("");
    setSelectedCountries([]);
    setSelectedInstitutionIds([]);
    setSavedOnly(false);
    setConflictDetected(false);
    setConflictMessage(null);
    setRegion("");
    setStateCode("");
    setCity("");
    setLanguage("");
    setDegreeLevel("");
    setInstType("");
    setControl("");
    setProgramQuery("");
    setDeliveryMode("");
    setFilterPathway("all");
    setAcceptsInternational(false);
    setHasVerifiedPortal(false);
    setHasDeadlines(false);
    setTestPolicy("");
    setAccreditation("");
    setTuitionMin("");
    setTuitionMax("");
    setIncludeUnreportedTuition(false);
    setCurrencyFilter("");
    setHasFinancialAid(false);
    setHasScholarships(false);
    setSizeBucket("");
    setEnrollmentMin("");
    setEnrollmentMax("");
    setSortBy("relevance");
    setPage(1);
  };

  const copyShareableUrl = () => {
    if (typeof window !== "undefined") {
      navigator.clipboard?.writeText(window.location.href).catch(() => {});
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2000);
    }
  };

  const formatMoneyOrUnavailable = (amount?: number | null, currency: string = "USD") => {
    if (amount === null || amount === undefined) {
      return t("common.not_reported", "Not Reported");
    }
    return `${currency === "USD" ? "$" : `${currency} `}${formatNumber(Math.round(amount))}`;
  };

  const typeLabel = (val: string) => t(`univ.type_${val}`, val.replace(/_/g, " "));
  const controlLabel = (val: string) => t(`univ.control_${val}`, val.replace(/_/g, " "));

  const countryNameMap = useMemo(
    () => Object.fromEntries(countries.map((c) => [c.code, c.name])),
    [countries]
  );

  // Secondary active filter chips (Country & University chips are displayed inside CountryUniversityFilterBar)
  const secondaryFilterChips: Array<{ key: string; label: string; clear: () => void }> = [];
  if (debouncedQ) secondaryFilterChips.push({ key: "q", label: `"${debouncedQ}"`, clear: () => { setSearchInput(""); setDebouncedQ(""); setPage(1); } });
  if (savedOnly) secondaryFilterChips.push({ key: "saved", label: t("filter.saved_only", "Saved Shortlist"), clear: () => { setSavedOnly(false); setPage(1); } });
  if (region) secondaryFilterChips.push({ key: "region", label: t(`region.${region}`, region), clear: () => { setRegion(""); setPage(1); } });
  if (stateCode) secondaryFilterChips.push({ key: "state", label: `State: ${stateCode}`, clear: () => { setStateCode(""); setPage(1); } });
  if (city) secondaryFilterChips.push({ key: "city", label: `${t("univ.city_label", "City")}: ${city}`, clear: () => { setCity(""); setPage(1); } });
  if (language) secondaryFilterChips.push({ key: "lang", label: `${t("univ.filter_language", "Language")}: ${language.toUpperCase()}`, clear: () => { setLanguage(""); setPage(1); } });
  if (degreeLevel) secondaryFilterChips.push({ key: "deg", label: `${t("univ.filter_degree", "Degree")}: ${degreeLevel}`, clear: () => { setDegreeLevel(""); setPage(1); } });
  if (instType) secondaryFilterChips.push({ key: "type", label: typeLabel(instType), clear: () => { setInstType(""); setPage(1); } });
  if (control) secondaryFilterChips.push({ key: "ctrl", label: controlLabel(control), clear: () => { setControl(""); setPage(1); } });
  if (programQuery) secondaryFilterChips.push({ key: "prog", label: `${t("univ.major_label", "Program")}: ${programQuery}`, clear: () => { setProgramQuery(""); setPage(1); } });
  if (deliveryMode) secondaryFilterChips.push({ key: "deliv", label: deliveryMode, clear: () => { setDeliveryMode(""); setPage(1); } });
  if (filterPathway !== "all") secondaryFilterChips.push({ key: "pw", label: filterPathway === "transfer" ? t("univ.filter_transfer", "Accepts Transfer") : t("univ.filter_first_year", "Accepts First-Year"), clear: () => { setFilterPathway("all"); setPage(1); } });
  if (acceptsInternational) secondaryFilterChips.push({ key: "intl", label: t("univ.filter_intl", "Accepts International"), clear: () => { setAcceptsInternational(false); setPage(1); } });
  if (hasVerifiedPortal) secondaryFilterChips.push({ key: "portal", label: t("univ.filter_verified_portal", "Verified Portal"), clear: () => { setHasVerifiedPortal(false); setPage(1); } });
  if (hasDeadlines) secondaryFilterChips.push({ key: "dl", label: t("univ.filter_deadlines", "Verified Deadlines"), clear: () => { setHasDeadlines(false); setPage(1); } });
  if (tuitionMin) secondaryFilterChips.push({ key: "tmin", label: `Min: ${tuitionMin}`, clear: () => { setTuitionMin(""); setPage(1); } });
  if (tuitionMax) secondaryFilterChips.push({ key: "tmax", label: `Max: ${tuitionMax}`, clear: () => { setTuitionMax(""); setPage(1); } });
  if (currencyFilter) secondaryFilterChips.push({ key: "cur", label: currencyFilter, clear: () => { setCurrencyFilter(""); setPage(1); } });
  if (hasFinancialAid) secondaryFilterChips.push({ key: "aid", label: t("univ.filter_aid", "Financial Aid Reported"), clear: () => { setHasFinancialAid(false); setPage(1); } });
  if (hasScholarships) secondaryFilterChips.push({ key: "sch", label: t("univ.filter_scholarships", "Scholarships Available"), clear: () => { setHasScholarships(false); setPage(1); } });
  if (sizeBucket) secondaryFilterChips.push({ key: "sz", label: `Size: ${sizeBucket}`, clear: () => { setSizeBucket(""); setPage(1); } });
  if (accreditation) secondaryFilterChips.push({ key: "acc", label: accreditation, clear: () => { setAccreditation(""); setPage(1); } });

  const totalPages = Math.max(1, Math.ceil(total / limit));

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6 pb-28">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand-600">
            <Globe2 className="w-4 h-4" /> {t("univ.badge", "Global Admissions Directory")}
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 mt-1">
            {t("univ.title", "Global University Directory")}
          </h1>
          <p className="text-sm text-slate-600 mt-1 max-w-3xl">
            {t(
              "univ.subtitle",
              "Discover accredited institutions across 45 countries. Incomplete admissions data is clearly marked as needing verification."
            )}
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          {filters && (
            <div
              data-testid="catalog-total-badge"
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-100 border border-slate-200 text-xs font-semibold text-slate-800"
            >
              <Database className="w-3.5 h-3.5 text-brand-600" />
              <span>
                {formatNumber(filters.total_institutions)}{" "}
                {t("univ.institutions_indexed", "Institutions Indexed")}
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={copyShareableUrl}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Share2 className="w-3.5 h-3.5" />
            {copiedLink ? t("univ.link_copied", "Search Link Copied!") : t("univ.share_search", "Share Search")}
          </button>
          <Link
            href="/applications"
            className="px-3.5 py-1.5 rounded-xl bg-slate-900 text-xs font-semibold text-white hover:bg-slate-800 transition-colors"
          >
            {t("nav.applications", "Applications")}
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
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-red-800 text-sm flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-red-600 shrink-0" />
            <span>{errorNotice}</span>
          </div>
          <button type="button" onClick={() => setErrorNotice(null)} className="text-xs font-bold underline">
            {t("common.dismiss", "Dismiss")}
          </button>
        </div>
      )}

      {/* Two Distinct Primary Filters (Filter A: Country | Filter B: University) + Keyword & Faceted Filters */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm space-y-4">
        <CountryUniversityFilterBar
          countryCodes={selectedCountries}
          onCountryCodesChange={(codes) => {
            setSelectedCountries(codes);
            if (!codes.includes("US")) setStateCode("");
            setPage(1);
          }}
          institutionIds={selectedInstitutionIds}
          onInstitutionIdsChange={(ids) => {
            setSelectedInstitutionIds(ids);
            setPage(1);
          }}
          multipleCountries={true}
          multipleUniversities={true}
          acceptsFirstYear={filterPathway === "first_year" ? true : undefined}
          acceptsTransfer={filterPathway === "transfer" ? true : undefined}
          acceptsInternational={acceptsInternational ? true : undefined}
          totalMatchingOverride={total}
          extraActiveFiltersCount={secondaryFilterChips.length}
          serverConflictDetected={conflictDetected}
          serverConflictMessage={conflictMessage}
          onClearAll={resetFilters}
        />

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 pt-2 border-t border-slate-100">
          {/* Grid Keyword Search */}
          <div className="relative lg:col-span-6">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              data-testid="universities-search-input"
              placeholder={t("univ.search_placeholder", "Search university, city, country, or acronym...")}
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="w-full pl-10 pr-8 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:bg-white"
            />
            {searchInput && (
              <button
                type="button"
                aria-label={t("common.dismiss", "Clear search")}
                onClick={() => {
                  setSearchInput("");
                  setDebouncedQ("");
                  setPage(1);
                }}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {/* Pathway, Saved Shortlist & More Filters Trigger */}
          <div className="lg:col-span-6 flex items-center gap-1.5 justify-end flex-wrap">
            <button
              type="button"
              data-testid="saved-shortlist-filter-btn"
              onClick={() => {
                setSavedOnly((v) => !v);
                setPage(1);
              }}
              className={`inline-flex items-center gap-1 px-2.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                savedOnly
                  ? "border-indigo-600 bg-indigo-50 text-indigo-800"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              <Bookmark className={`w-3.5 h-3.5 ${savedOnly ? "fill-indigo-600" : ""}`} />
              <span>
                {t("filter.saved_only", "Saved Shortlist")} ({savedItems.length})
              </span>
            </button>
            <button
              type="button"
              onClick={() => { setFilterPathway("all"); setPage(1); }}
              className={`px-2.5 py-2 rounded-xl text-xs font-semibold transition-colors ${
                filterPathway === "all" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {t("univ.filter_all", "All")}
            </button>
            <button
              type="button"
              onClick={() => { setFilterPathway("first_year"); setPage(1); }}
              className={`px-2.5 py-2 rounded-xl text-xs font-semibold transition-colors ${
                filterPathway === "first_year" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {t("common.first_year", "First-Year")}
            </button>
            <button
              type="button"
              onClick={() => { setFilterPathway("transfer"); setPage(1); }}
              className={`px-2.5 py-2 rounded-xl text-xs font-semibold transition-colors ${
                filterPathway === "transfer" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {t("common.transfer", "Transfer")}
            </button>
            <button
              type="button"
              onClick={() => setShowAdvancedDrawer((v) => !v)}
              data-testid="toggle-advanced-filters-btn"
              className={`inline-flex items-center gap-1 px-3 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                showAdvancedDrawer
                  ? "border-indigo-600 bg-indigo-50 text-indigo-800"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              <Filter className="w-3.5 h-3.5" />
              {t("univ.more_filters", "Filters")}
            </button>
          </div>
        </div>

        {/* Core Faceted Filters Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-2.5 pt-2 border-t border-slate-100">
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
            <option value="pt">Português (pt)</option>
            <option value="ja">日本語 (ja)</option>
            <option value="ko">한국어 (ko)</option>
            <option value="zh">中文 (zh)</option>
            <option value="ar">العربية (ar)</option>
          </select>

          {/* Degree Level Filter (All Section 5.1 Academic Levels) */}
          <select
            aria-label={t("univ.aria_degree", "Filter by degree level")}
            value={degreeLevel}
            onChange={(e) => { setDegreeLevel(e.target.value); setPage(1); }}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 font-medium"
          >
            <option value="">{t("univ.filter_degree", "Degree Level")}</option>
            <option value="undergraduate">{t("univ.degree_undergrad", "Undergraduate")}</option>
            <option value="bachelors">{t("univ.degree_bachelors", "Bachelor's Degree")}</option>
            <option value="associate">{t("univ.degree_associate", "Associate / 2-Year")}</option>
            <option value="masters">{t("univ.degree_masters", "Master's Degree")}</option>
            <option value="doctoral">{t("univ.degree_doctoral", "Doctoral / PhD")}</option>
            <option value="professional">{t("univ.degree_professional", "Professional Degree")}</option>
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

          {/* Control Type (Public / Private) */}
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
        </div>

        {/* Expandable / Mobile-Friendly Advanced Filters Panel (Geographic, Academic, Financial, Admissions, Size) */}
        {showAdvancedDrawer && (
          <div className="pt-3 border-t border-slate-100 space-y-3 bg-slate-50/70 -mx-5 px-5 py-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-2.5">
              {/* State / Province */}
              <input
                type="text"
                value={stateCode}
                onChange={(e) => { setStateCode(e.target.value); setPage(1); }}
                placeholder={t("univ.state_prov_placeholder", "State / Province (e.g., QC, CA, Île-de-France)")}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              />

              {/* City */}
              <input
                type="text"
                value={city}
                onChange={(e) => { setCity(e.target.value); setPage(1); }}
                placeholder={t("univ.city_placeholder", "City (e.g., Paris, Montreal, London)")}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              />

              {/* Major / Academic Program */}
              <input
                type="text"
                value={programQuery}
                onChange={(e) => { setProgramQuery(e.target.value); setPage(1); }}
                placeholder={t("univ.program_placeholder", "Major / Field (e.g., Engineering, Computer)")}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              />

              {/* Min Tuition */}
              <input
                type="number"
                min={0}
                value={tuitionMin}
                onChange={(e) => { setTuitionMin(e.target.value); setPage(1); }}
                placeholder={t("univ.tuition_min_placeholder", "Min Annual Tuition")}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              />

              {/* Max Tuition */}
              <input
                type="number"
                min={0}
                value={tuitionMax}
                onChange={(e) => { setTuitionMax(e.target.value); setPage(1); }}
                placeholder={t("univ.tuition_max_placeholder", "Max Annual Tuition (e.g., 5000)")}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              />

              {/* Currency */}
              <select
                value={currencyFilter}
                onChange={(e) => { setCurrencyFilter(e.target.value); setPage(1); }}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              >
                <option value="">{t("univ.filter_currency", "All Currencies")}</option>
                {(filters?.currencies || [{ currency: "USD", count: 0 }, { currency: "EUR", count: 0 }, { currency: "CAD", count: 0 }, { currency: "GBP", count: 0 }]).map((c) => (
                  <option key={c.currency} value={c.currency}>
                    {c.currency}
                  </option>
                ))}
              </select>

              {/* Delivery Mode */}
              <select
                value={deliveryMode}
                onChange={(e) => { setDeliveryMode(e.target.value); setPage(1); }}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              >
                <option value="">{t("univ.filter_delivery", "Campus & Online")}</option>
                <option value="in_person">{t("univ.delivery_campus", "Campus-Based")}</option>
                <option value="online">{t("univ.delivery_online", "Online / Hybrid Programs")}</option>
              </select>

              {/* Institution Size */}
              <select
                value={sizeBucket}
                onChange={(e) => { setSizeBucket(e.target.value); setPage(1); }}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              >
                <option value="">{t("univ.filter_size", "Any Institution Size")}</option>
                <option value="small">{t("univ.size_small", "Small (< 3,000 students)")}</option>
                <option value="medium">{t("univ.size_medium", "Medium (3,000 – 15,000)")}</option>
                <option value="large">{t("univ.size_large", "Large (15,000+ students)")}</option>
              </select>

              {/* Accreditation */}
              <select
                value={accreditation}
                onChange={(e) => { setAccreditation(e.target.value); setPage(1); }}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              >
                <option value="">{t("univ.filter_accred", "Accreditation (All)")}</option>
                <option value="accredited">{t("univ.accred_verified", "Reported Accredited")}</option>
                <option value="not_reported">{t("common.not_reported", "Not Reported")}</option>
              </select>

              {/* Standardized Test Policy */}
              <select
                value={testPolicy}
                onChange={(e) => { setTestPolicy(e.target.value); setPage(1); }}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800"
              >
                <option value="">{t("univ.filter_testing", "Standardized Testing (All)")}</option>
                <option value="sat_act_reported">{t("univ.testing_reported", "SAT/ACT Benchmarks Reported")}</option>
                <option value="no_test_reported">{t("univ.testing_unreported", "Test-Optional / Not Reported")}</option>
              </select>
            </div>

            {/* Boolean Admission & Financial Checkboxes (distinguishing Not Reported honestly) */}
            <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-slate-700">
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={acceptsInternational}
                  onChange={(e) => { setAcceptsInternational(e.target.checked); setPage(1); }}
                />
                <span>{t("univ.filter_intl", "Accepts International Students")}</span>
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={hasVerifiedPortal}
                  onChange={(e) => { setHasVerifiedPortal(e.target.checked); setPage(1); }}
                />
                <span>{t("univ.filter_verified_portal", "Verified Application Portal")}</span>
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={hasDeadlines}
                  onChange={(e) => { setHasDeadlines(e.target.checked); setPage(1); }}
                />
                <span>{t("univ.filter_deadlines", "Published Deadlines")}</span>
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={hasFinancialAid}
                  onChange={(e) => { setHasFinancialAid(e.target.checked); setPage(1); }}
                />
                <span>{t("univ.filter_aid", "Financial Aid Data")}</span>
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={hasScholarships}
                  onChange={(e) => { setHasScholarships(e.target.checked); setPage(1); }}
                />
                <span>{t("univ.filter_scholarships", "Country/School Scholarships")}</span>
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer text-indigo-800 font-medium">
                <input
                  type="checkbox"
                  checked={includeUnreportedTuition}
                  onChange={(e) => { setIncludeUnreportedTuition(e.target.checked); setPage(1); }}
                />
                <span>{t("univ.include_unreported_tuition", "Include 'Not Reported' tuition")}</span>
              </label>
            </div>
          </div>
        )}

        {/* Secondary Active Filter Chips */}
        {secondaryFilterChips.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            {secondaryFilterChips.map((chip) => (
              <span
                key={chip.key}
                className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-1 text-[11px] font-semibold text-indigo-900"
              >
                <span>{chip.label}</span>
                <button
                  type="button"
                  onClick={chip.clear}
                  aria-label={`Remove ${chip.label}`}
                  className="hover:text-red-700"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            ))}
          </div>
        )}

        {/* Result Summary, Sort & Configurable Page Size */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-slate-600 pt-2 border-t border-slate-100">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="w-3.5 h-3.5 text-slate-500" />
            <span data-testid="search-results-count">
              {t("univ.showing", "Showing")}{" "}
              <strong className="text-slate-900">
                {total === 0 ? 0 : (page - 1) * limit + 1}–{Math.min(page * limit, total)}
              </strong>{" "}
              {t("common.of", "of")}{" "}
              <strong className="text-slate-900">{formatNumber(total)}</strong>{" "}
              {t("univ.matching_institutions", "matching institutions")}
            </span>
          </div>

          <div className="flex items-center gap-2.5 flex-wrap">
            <label className="inline-flex items-center gap-1.5">
              <span className="text-slate-500">{t("univ.per_page", "Per page:")}</span>
              <select
                aria-label={t("univ.per_page", "Results per page")}
                value={limit}
                onChange={(e) => {
                  setLimit(Number(e.target.value));
                  setPage(1);
                }}
                className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-semibold text-slate-800"
              >
                {PAGE_SIZES.map((sz) => (
                  <option key={sz} value={sz}>
                    {sz}
                  </option>
                ))}
              </select>
            </label>

            <select
              aria-label={t("univ.aria_sort", "Sort institutions")}
              value={sortBy}
              onChange={(e) => { setSortBy(e.target.value); setPage(1); }}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-800 font-semibold"
            >
              <option value="relevance">{t("univ.sort_relevance", "Relevance")}</option>
              <option value="name_asc">{t("univ.sort_name", "A–Z")}</option>
              <option value="enrollment_desc">{t("univ.sort_enrollment", "Largest Enrollment")}</option>
              <option value="tuition_asc">{t("univ.sort_tuition", "Lowest Tuition")}</option>
              <option value="acceptance_asc">{t("univ.sort_selective", "Most Selective")}</option>
            </select>
          </div>
        </div>
      </div>

      {/* Institutions Grid */}
      {loadError ? (
        <div className="text-center py-12 bg-red-50 border border-red-200 rounded-2xl space-y-3">
          <AlertCircle className="w-8 h-8 text-red-600 mx-auto" />
          <p className="text-sm font-semibold text-red-900">{loadError}</p>
          <button
            type="button"
            onClick={loadResults}
            className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold"
          >
            {t("common.retry", "Retry")}
          </button>
        </div>
      ) : loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="h-64 rounded-2xl border border-slate-200 bg-white animate-pulse p-6" />
          ))}
        </div>
      ) : institutions.length === 0 ? (
        <div
          data-testid="universities-empty-state"
          className="text-center py-16 bg-white border border-slate-200 rounded-2xl px-4 space-y-2"
        >
          <Building2 className="w-10 h-10 text-slate-400 mx-auto mb-2" />
          <p className="text-sm font-semibold text-slate-800">
            {conflictDetected && conflictMessage
              ? conflictMessage
              : t("univ.empty_title", "No institutions matched your current filter combination.")}
          </p>
          <button onClick={resetFilters} className="mt-2 text-xs font-semibold text-brand-600 hover:underline">
            {t("univ.empty_cta", "Clear filters to explore all {count} records").replace(
              "{count}",
              filters ? formatNumber(filters.total_institutions) : ""
            )}
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {institutions.map((inst) => {
            const isSaved = savedIdSet.has(inst.id);
            const isCompared = compareIdSet.has(inst.id);

            return (
              <div
                key={inst.id}
                data-testid={`institution-card-${inst.id}`}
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
                    <div className="flex items-center gap-1 shrink-0">
                      {inst.is_verified ? (
                        <span
                          className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1"
                          title={`${t("univ.verified_via", "Verified via")} ${SOURCE_LABELS[inst.primary_source || ""] || inst.primary_source || ""}`}
                        >
                          <ShieldCheck className="w-3 h-3" />
                          {t("univ.badge_verified", "VERIFIED")}
                        </span>
                      ) : (
                        <span
                          className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200"
                          title={t(
                            "univ.needs_verif_tooltip",
                            "Admissions requirements, deadlines, tuition, and application portal require verification."
                          )}
                        >
                          {t("univ.badge_needs_verification", "NEEDS VERIFICATION")}
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => handleToggleSave(inst)}
                        aria-label={isSaved ? t("univ.unsave_btn", "Remove from saved") : t("univ.save_btn", "Save university")}
                        className={`p-1 rounded-lg border transition-colors ${
                          isSaved
                            ? "border-indigo-300 bg-indigo-50 text-indigo-700"
                            : "border-slate-200 bg-white text-slate-400 hover:text-slate-700"
                        }`}
                      >
                        <Bookmark className={`w-3.5 h-3.5 ${isSaved ? "fill-indigo-600" : ""}`} />
                      </button>
                    </div>
                  </div>

                  {/* Institution Name & Location */}
                  <div className="mt-3">
                    <Link href={`/universities/${inst.id}`} className="group">
                      <h3 className="text-base font-bold text-slate-900 group-hover:text-brand-600 transition-colors leading-snug flex items-start gap-1.5">
                        <span aria-hidden="true" className="shrink-0">
                          {countryCodeToFlag(inst.country_code)}
                        </span>
                        <span>
                          {inst.official_name}
                          {inst.campus_name && inst.campus_name !== "Main Campus" ? ` — ${inst.campus_name}` : ""}
                        </span>
                      </h3>
                    </Link>
                    <p className="text-xs text-slate-600 mt-1">
                      {[inst.city, inst.state_province, displayCountryName(inst.country_code, countryNameMap[inst.country_code])]
                        .filter(Boolean)
                        .join(", ")}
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
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => handleToggleCompare(inst)}
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold border ${
                          isCompared
                            ? "border-indigo-600 bg-indigo-50 text-indigo-700"
                            : "border-slate-200 text-slate-600 hover:text-slate-900"
                        }`}
                      >
                        <Scale className="w-3 h-3" />
                        {isCompared ? t("univ.comparing", "Comparing") : t("univ.compare_btn", "Compare")}
                      </button>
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
                  </div>

                  <div className="flex gap-2">
                    {inst.accepts_first_year && accountPathway !== "transfer" && (
                      <button
                        type="button"
                        onClick={() => handleStartApplication(inst, "first_year")}
                        disabled={applyingId === inst.id}
                        className="flex-1 py-1.5 px-2.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-[11px] font-semibold transition-colors disabled:opacity-50 flex items-center justify-center gap-1"
                      >
                        <GraduationCap className="w-3 h-3" />
                        {applyingId === inst.id
                          ? t("common.creating", "Creating...")
                          : t("common.first_year", "First-Year")}
                      </button>
                    )}
                    {inst.accepts_transfer && accountPathway !== "first_year" && (
                      <button
                        type="button"
                        onClick={() => handleStartApplication(inst, "transfer")}
                        disabled={applyingId === inst.id}
                        className="flex-1 py-1.5 px-2.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-800 text-[11px] font-semibold transition-colors disabled:opacity-50"
                      >
                        {t("univ.start_transfer", "Start Transfer")}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Complete Pagination Controls */}
      {total > limit && (
        <div
          data-testid="universities-pagination"
          className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-white border border-slate-200 rounded-2xl px-5 py-3.5 shadow-sm"
        >
          <div className="text-xs text-slate-600">
            {t("common.page", "Page")} <strong className="text-slate-900">{page}</strong>{" "}
            {t("common.of", "of")}{" "}
            <strong className="text-slate-900">{formatNumber(totalPages)}</strong>
          </div>
          <div className="flex items-center gap-1.5 flex-wrap">
            <button
              type="button"
              onClick={() => setPage(1)}
              disabled={page <= 1}
              className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              1
            </button>
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-40"
            >
              <ChevronLeft className="w-4 h-4" /> {t("common.previous", "Previous")}
            </button>
            <span className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-bold">
              {page}
            </span>
            <button
              type="button"
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-40"
            >
              {t("common.next", "Next")} <ChevronRight className="w-4 h-4" />
            </button>
            {totalPages > 2 && (
              <button
                type="button"
                onClick={() => setPage(totalPages)}
                disabled={page >= totalPages}
                className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
              >
                {formatNumber(totalPages)}
              </button>
            )}
          </div>
        </div>
      )}

      {/* Floating Comparison Bar */}
      {compareItems.length > 0 && (
        <div className="fixed bottom-4 inset-x-4 z-40 max-w-5xl mx-auto rounded-2xl border border-slate-300 bg-slate-900 text-white px-4 py-3 shadow-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 flex-wrap text-xs">
            <Scale className="w-4 h-4 text-indigo-400 shrink-0" />
            <span className="font-bold">
              {t("univ.compare_tray", "Compare Institutions")} ({compareItems.length}/4):
            </span>
            {compareItems.map((ci) => (
              <span
                key={ci.id}
                className="inline-flex items-center gap-1 rounded-full bg-slate-800 border border-slate-700 px-2.5 py-1 text-[11px]"
              >
                <span>{countryCodeToFlag(ci.country_code)}</span>
                <span className="max-w-[140px] truncate">{ci.official_name}</span>
                <button type="button" onClick={() => handleToggleCompare(ci)} className="text-slate-400 hover:text-white">
                  <X className="w-3 h-3" />
                </button>
              </span>
            ))}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setCompareItems([])}
              className="text-xs text-slate-300 hover:text-white px-2 py-1"
            >
              {t("common.cancel", "Clear")}
            </button>
            <button
              type="button"
              onClick={() => setShowCompareModal(true)}
              data-testid="open-compare-modal-btn"
              className="rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-xs font-bold text-white"
            >
              {t("univ.compare_now", "Compare Side-by-Side")}
            </button>
          </div>
        </div>
      )}

      {/* Side-by-Side Comparison Modal */}
      {showCompareModal && compareItems.length > 0 && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-slate-200 max-w-6xl w-full max-h-[88vh] overflow-auto shadow-2xl p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h2 className="text-lg font-extrabold text-slate-900 flex items-center gap-2">
                <Scale className="w-5 h-5 text-indigo-600" />
                {t("univ.compare_modal_title", "Side-by-Side University Comparison")}
              </h2>
              <button
                type="button"
                onClick={() => setShowCompareModal(false)}
                className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 text-left">
                    <th className="py-3 pr-4 text-slate-500 font-bold uppercase w-44">
                      {t("univ.compare_metric", "Dimension")}
                    </th>
                    {compareItems.map((ci) => (
                      <th key={ci.id} className="py-3 px-3 font-extrabold text-slate-900 min-w-[200px]">
                        <div className="flex items-center gap-1.5">
                          <span>{countryCodeToFlag(ci.country_code)}</span>
                          <Link href={`/universities/${ci.id}`} className="hover:text-indigo-600 hover:underline">
                            {ci.official_name}
                          </Link>
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-800">
                  <tr>
                    <td className="py-2.5 pr-4 font-semibold text-slate-500">{t("app.country_label", "Country & City")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-2.5 px-3">
                        {[ci.city, ci.state_province, displayCountryName(ci.country_code)].filter(Boolean).join(", ")}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-4 font-semibold text-slate-500">{t("univ.filter_type", "Type & Control")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-2.5 px-3">
                        {typeLabel(ci.institution_type)}
                        {ci.control_type ? ` • ${controlLabel(ci.control_type)}` : ""}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-4 font-semibold text-slate-500">{t("univ.tuition_in_state", "Resident Tuition")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-2.5 px-3 font-semibold">
                        {formatMoneyOrUnavailable(ci.tuition_in_state, ci.currency)}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-4 font-semibold text-slate-500">{t("univ.tuition_out_of_state", "International Tuition")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-2.5 px-3 font-semibold">
                        {formatMoneyOrUnavailable(ci.tuition_out_of_state, ci.currency)}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-4 font-semibold text-slate-500">{t("univ.acceptance_rate", "Acceptance Rate")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-2.5 px-3">
                        {ci.acceptance_rate == null ? t("common.not_reported", "Not Reported") : `${ci.acceptance_rate}%`}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-4 font-semibold text-slate-500">{t("univ.enrollment", "Total Enrollment")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-2.5 px-3">
                        {ci.total_enrollment == null ? t("common.not_reported", "Not Reported") : formatNumber(ci.total_enrollment)}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-4 font-semibold text-slate-500">{t("app.applicant_pathway", "Pathways")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-2.5 px-3">
                        {[
                          ci.accepts_first_year ? t("common.first_year", "First-Year") : null,
                          ci.accepts_transfer ? t("common.transfer", "Transfer") : null,
                          ci.accepts_international ? t("univ.intl_short", "International") : null,
                        ]
                          .filter(Boolean)
                          .join(" • ")}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 pr-4 font-semibold text-slate-500">{t("univ.actions_label", "Application")}</td>
                    {compareItems.map((ci) => (
                      <td key={ci.id} className="py-3 px-3">
                        <button
                          type="button"
                          onClick={() => {
                            setShowCompareModal(false);
                            handleStartApplication(ci, "first_year");
                          }}
                          className="rounded-lg bg-slate-900 text-white px-3 py-1.5 text-xs font-bold hover:bg-slate-800"
                        >
                          {t("app.start_workspace", "Add to My Applications")}
                        </button>
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function UniversitiesPage() {
  return (
    <Suspense fallback={<div className="max-w-7xl mx-auto px-4 py-12"><div className="h-64 rounded-2xl bg-slate-100 animate-pulse" /></div>}>
      <UniversitiesDiscoveryContent />
    </Suspense>
  );
}
