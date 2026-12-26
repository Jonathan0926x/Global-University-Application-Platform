"use client";

import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  Building2,
  Check,
  ChevronDown,
  Loader2,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import {
  autocompleteInstitutions,
  countryCodeToFlag,
  fetchInstitutionDetail,
  InstitutionAutocompleteItem,
  isAbortLikeError,
  SearchRequestSequencer,
} from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export interface UniversityFilterSelectProps {
  value: string[];
  onChange: (
    institutionIds: string[],
    selectedItems: InstitutionAutocompleteItem[]
  ) => void;
  countryCodes?: string[];
  multiple?: boolean;
  acceptsFirstYear?: boolean;
  acceptsTransfer?: boolean;
  acceptsInternational?: boolean;
  label?: string;
  placeholder?: string;
  showHeader?: boolean;
  showChips?: boolean;
  disabled?: boolean;
  onTotalMatchingChange?: (total: number) => void;
  onSelectedItemsChange?: (items: InstitutionAutocompleteItem[]) => void;
  className?: string;
}

export function UniversityFilterSelect({
  value,
  onChange,
  countryCodes = [],
  multiple = true,
  acceptsFirstYear,
  acceptsTransfer,
  acceptsInternational,
  label,
  placeholder,
  showHeader = true,
  showChips = true,
  disabled = false,
  onTotalMatchingChange,
  onSelectedItemsChange,
  className = "",
}: UniversityFilterSelectProps) {
  const { t, language, formatNumber } = useI18n();
  const listboxId = useId();
  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [items, setItems] = useState<InstitutionAutocompleteItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [activeIndex, setActiveIndex] = useState<number>(-1);
  const [selectedMap, setSelectedMap] = useState<Record<string, InstitutionAutocompleteItem>>({});
  const sequencerRef = useRef<SearchRequestSequencer>(new SearchRequestSequencer());
  const onTotalMatchingChangeRef = useRef(onTotalMatchingChange);
  onTotalMatchingChangeRef.current = onTotalMatchingChange;
  const tRef = useRef(t);
  tRef.current = t;

  const normalizedValue = useMemo(
    () => Array.from(new Set((value || []).map((id) => id.trim()).filter(Boolean))),
    [value]
  );
  const selectedSet = useMemo(() => new Set(normalizedValue), [normalizedValue]);
  const countryKey = useMemo(
    () =>
      (countryCodes || [])
        .map((c) => c.trim().toUpperCase())
        .filter(Boolean)
        .join(","),
    [countryCodes]
  );

  const displayCountryName = useCallback(
    (code: string, fallback?: string | null) => {
      try {
        return new Intl.DisplayNames([language.tag], { type: "region" }).of(code.toUpperCase()) || fallback || code;
      } catch {
        return fallback || code;
      }
    },
    [language.tag]
  );

  // Hydrate metadata for externally-supplied institution UUIDs (e.g. shareable URL params)
  useEffect(() => {
    const missing = normalizedValue.filter((id) => !selectedMap[id]);
    if (missing.length === 0) return;

    const fromLoaded = items.filter((it) => missing.includes(it.id));
    if (fromLoaded.length > 0) {
      setSelectedMap((prev) => {
        const next = { ...prev };
        for (const it of fromLoaded) next[it.id] = it;
        return next;
      });
    }

    const stillMissing = missing.filter((id) => !fromLoaded.some((it) => it.id === id));
    if (stillMissing.length === 0) return;

    let active = true;
    Promise.all(
      stillMissing.map((id) =>
        fetchInstitutionDetail(id)
          .then((detail) => ({
            id: detail.id,
            official_name: detail.official_name,
            local_name: (detail as unknown as { local_name?: string }).local_name || null,
            abbreviation: detail.abbreviation || null,
            campus_name: detail.campus_name || null,
            country_code: detail.country_code,
            country_name: null,
            state_province: detail.state_province || null,
            city: detail.city || null,
            institution_type: detail.institution_type,
            control_type: detail.control_type || null,
            accepts_first_year: detail.accepts_first_year,
            accepts_transfer: detail.accepts_transfer,
            accepts_international: detail.accepts_international,
            is_verified: detail.is_verified,
            catalog_status: detail.is_verified ? "verified_catalog" : "needs_verification",
            has_portal_or_admissions_url: Boolean(
              detail.application_portal_url || detail.admissions_website
            ),
          }))
          .catch(() => null)
      )
    ).then((hydrated) => {
      if (!active) return;
      const valid = hydrated.filter(Boolean) as InstitutionAutocompleteItem[];
      if (valid.length > 0) {
        setSelectedMap((prev) => {
          const next = { ...prev };
          for (const it of valid) next[it.id] = it;
          return next;
        });
      }
    });

    return () => {
      active = false;
    };
  }, [normalizedValue, items, selectedMap]);

  const selectedItems = useMemo(
    () => normalizedValue.map((id) => selectedMap[id]).filter(Boolean),
    [normalizedValue, selectedMap]
  );

  useEffect(() => {
    onSelectedItemsChange?.(selectedItems);
  }, [selectedItems, onSelectedItemsChange]);

  // Debounce search text (220ms) — immediately clears stale error when user types
  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed === debouncedQuery) return;
    const timer = setTimeout(() => {
      setDebouncedQuery(trimmed);
    }, 220);
    return () => clearTimeout(timer);
  }, [query, debouncedQuery]);

  // Cancel any active request on unmount
  useEffect(() => {
    const seq = sequencerRef.current;
    return () => seq.cancelActive();
  }, []);

  const executeSearch = useCallback(
    async (bypassCache = false) => {
      const { seq, signal } = sequencerRef.current.next();
      setLoading(true);
      setFetchError(null);
      setPage(1);
      try {
        const res = await autocompleteInstitutions(
          {
            q: debouncedQuery || undefined,
            country_codes: countryKey || undefined,
            accepts_first_year: acceptsFirstYear,
            accepts_transfer: acceptsTransfer,
            accepts_international: acceptsInternational,
            page: 1,
            page_size: 15,
          },
          { signal, bypassCache }
        );
        if (!sequencerRef.current.isLatest(seq)) return;
        setItems(res.items);
        setTotal(res.total);
        setHasMore(res.has_more);
        setActiveIndex(res.items.length > 0 ? 0 : -1);
        onTotalMatchingChangeRef.current?.(res.total);
      } catch (err) {
        if (isAbortLikeError(err) || !sequencerRef.current.isLatest(seq)) {
          return;
        }
        setItems([]);
        setHasMore(false);
        setFetchError(
          tRef.current(
            "filter.fetch_error",
            "Could not reach the university catalog service. Please retry."
          )
        );
      } finally {
        if (sequencerRef.current.isLatest(seq)) {
          setLoading(false);
        }
      }
    },
    [
      debouncedQuery,
      countryKey,
      acceptsFirstYear,
      acceptsTransfer,
      acceptsInternational,
    ]
  );

  useEffect(() => {
    if (!isOpen) return;
    executeSearch(false);
  }, [isOpen, executeSearch]);

  const handleLoadMore = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (loadingMore || !hasMore) return;
    const nextPage = page + 1;
    setLoadingMore(true);
    try {
      const res = await autocompleteInstitutions({
        q: debouncedQuery || undefined,
        country_codes: countryKey || undefined,
        accepts_first_year: acceptsFirstYear,
        accepts_transfer: acceptsTransfer,
        accepts_international: acceptsInternational,
        page: nextPage,
        page_size: 15,
      });
      setItems((prev) => {
        const seen = new Set(prev.map((p) => p.id));
        const merged = [...prev];
        for (const item of res.items) {
          if (!seen.has(item.id)) {
            seen.add(item.id);
            merged.push(item);
          }
        }
        return merged;
      });
      setPage(nextPage);
      setHasMore(res.has_more);
      setTotal(res.total);
    } catch {
      setFetchError(
        t("filter.fetch_error", "Could not reach the university catalog service. Please retry.")
      );
    } finally {
      setLoadingMore(false);
    }
  };

  // Close on outside click
  useEffect(() => {
    const onDocClick = (ev: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(ev.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const emitSelection = (nextIds: string[], nextMap: Record<string, InstitutionAutocompleteItem>) => {
    const resolved = nextIds.map((id) => nextMap[id]).filter(Boolean);
    onChange(nextIds, resolved);
  };

  const toggleItem = (item: InstitutionAutocompleteItem) => {
    const nextMap = { ...selectedMap, [item.id]: item };
    setSelectedMap(nextMap);

    if (!multiple) {
      const nextIds = selectedSet.has(item.id) ? [] : [item.id];
      emitSelection(nextIds, nextMap);
      setQuery("");
      setIsOpen(false);
      return;
    }

    const nextIds = selectedSet.has(item.id)
      ? normalizedValue.filter((id) => id !== item.id)
      : [...normalizedValue, item.id];
    emitSelection(nextIds, nextMap);
  };

  const removeById = (id: string) => {
    const nextIds = normalizedValue.filter((cur) => cur !== id);
    emitSelection(nextIds, selectedMap);
  };

  const clearAllUniversities = (e?: React.MouseEvent) => {
    e?.stopPropagation();
    emitSelection([], selectedMap);
    setQuery("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!isOpen) {
      if (e.key === "ArrowDown" || e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        setIsOpen(true);
        setTimeout(() => inputRef.current?.focus(), 15);
      }
      return;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      setIsOpen(false);
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (items.length === 0 ? -1 : (prev + 1) % items.length));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) =>
        items.length === 0 ? -1 : (prev - 1 + items.length) % items.length
      );
    } else if (e.key === "Enter" && activeIndex >= 0 && activeIndex < items.length) {
      e.preventDefault();
      toggleItem(items[activeIndex]);
    }
  };

  const renderStatusBadge = (status: string) => {
    if (status === "verified_admissions") {
      return (
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
          <ShieldCheck className="h-2.5 w-2.5" />
          {t("ac.status_verified_admissions", "Verified Admissions")}
        </span>
      );
    }
    if (status === "verified_catalog") {
      return (
        <span className="rounded-full bg-sky-50 border border-sky-200 px-2 py-0.5 text-[10px] font-semibold text-sky-700">
          {t("ac.status_verified_catalog", "Verified Record")}
        </span>
      );
    }
    return (
      <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
        {t("univ.badge_needs_verification", "NEEDS VERIFICATION")}
      </span>
    );
  };

  const activeOptionId =
    activeIndex >= 0 && items[activeIndex]
      ? `${listboxId}-opt-${items[activeIndex].id}`
      : undefined;

  return (
    <div ref={containerRef} data-testid="university-filter" className={`relative ${className}`}>
      {showHeader && (
        <div className="flex items-center justify-between gap-2 mb-1.5">
          <label className="inline-flex items-center gap-1.5 text-xs font-bold text-zinc-800">
            <Building2 className="h-3.5 w-3.5 text-indigo-600" />
            <span>{label || t("filter.university_label", "University")}</span>
            {(normalizedValue.length > 0 || total > 0) && (
              <span className="rounded-full bg-zinc-100 border border-zinc-200 px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                {normalizedValue.length > 0
                  ? `${normalizedValue.length} ${t("filter.selected", "selected")}`
                  : `${formatNumber(total)}`}
              </span>
            )}
          </label>
          {normalizedValue.length > 0 && (
            <button
              type="button"
              data-testid="university-filter-clear"
              onClick={clearAllUniversities}
              className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 hover:underline"
            >
              {t("filter.clear", "Clear")}
            </button>
          )}
        </div>
      )}

      {!isOpen ? (
        <button
          type="button"
          disabled={disabled}
          data-testid="university-filter-trigger"
          aria-label={label || t("filter.university_label", "University")}
          aria-haspopup="listbox"
          aria-expanded={isOpen}
          onClick={() => {
            setIsOpen(true);
            setTimeout(() => inputRef.current?.focus(), 15);
          }}
          onKeyDown={handleKeyDown}
          className={`w-full flex items-center justify-between gap-2 rounded-xl border bg-white px-3 py-2.5 text-left text-xs transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50 ${
            normalizedValue.length > 0
              ? "border-indigo-300 bg-indigo-50/30"
              : "border-zinc-300 hover:border-zinc-400"
          }`}
        >
          {selectedItems.length > 0 ? (
            <span className="flex items-center gap-1.5 min-w-0 truncate font-semibold text-zinc-900">
              <span className="truncate">
                {selectedItems
                  .slice(0, 2)
                  .map(
                    (it) =>
                      `${countryCodeToFlag(it.country_code)} ${it.official_name} (${it.country_code.trim()})`
                  )
                  .join(", ")}
                {selectedItems.length > 2 ? ` +${selectedItems.length - 2}` : ""}
              </span>
            </span>
          ) : (
            <span className="flex items-center gap-2 text-zinc-500 truncate">
              <Search className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
              <span className="truncate">
                {placeholder ||
                  (multiple
                    ? t(
                        "filter.university_multi_placeholder",
                        "All universities — search by name, acronym, local name, or city..."
                      )
                    : t(
                        "filter.university_single_placeholder",
                        "Search & select university by name, acronym, or city..."
                      ))}
              </span>
            </span>
          )}
          <ChevronDown className="h-3.5 w-3.5 text-zinc-400 shrink-0" />
        </button>
      ) : (
        <div className="relative">
          <Search className="h-3.5 w-3.5 text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            ref={inputRef}
            type="text"
            role="combobox"
            aria-expanded={isOpen}
            aria-controls={listboxId}
            aria-activedescendant={activeOptionId}
            aria-autocomplete="list"
            aria-label={label || t("filter.university_label", "University")}
            data-testid="university-filter-search-input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              placeholder ||
              t(
                "filter.university_search_input",
                "Type Oxford, McGill, Montréal, UEH, Sorbonne, Harvard..."
              )
            }
            className="w-full rounded-xl border border-indigo-500 bg-white pl-8 pr-8 py-2.5 text-xs text-zinc-900 placeholder:text-zinc-400 focus:outline-none ring-2 ring-indigo-500/20"
          />
          <button
            type="button"
            aria-label={t("common.dismiss", "Close")}
            onClick={() => {
              setQuery("");
              setIsOpen(false);
            }}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-700"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Selected University Chips */}
      {showChips && selectedItems.length > 0 && (
        <div data-testid="university-selected-chips" className="mt-2 flex flex-wrap items-center gap-1.5">
          {selectedItems.map((it) => (
            <span
              key={it.id}
              data-testid={`university-chip-${it.id}`}
              className="inline-flex items-center gap-1 rounded-full bg-sky-50 border border-sky-200 px-2.5 py-0.5 text-[11px] font-semibold text-sky-950 max-w-full"
            >
              <span aria-hidden="true" className="shrink-0">
                {countryCodeToFlag(it.country_code)}
              </span>
              <span className="truncate">
                {it.official_name} ({it.country_code.trim()})
              </span>
              <button
                type="button"
                data-testid={`remove-university-${it.id}`}
                aria-label={`Remove ${it.official_name}`}
                onClick={() => removeById(it.id)}
                className="ml-0.5 rounded-full p-0.5 text-sky-800 hover:bg-sky-100 hover:text-red-700 shrink-0"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}

      {/* Dropdown Listbox */}
      {isOpen && (
        <div
          id={listboxId}
          role="listbox"
          aria-multiselectable={multiple}
          data-testid="university-filter-listbox"
          className="absolute z-50 mt-1.5 w-full min-w-[300px] sm:min-w-[390px] max-h-80 overflow-y-auto rounded-xl border border-zinc-200 bg-white shadow-xl divide-y divide-zinc-100"
        >
          {/* Count & Clear bar */}
          <div className="px-3 py-2 bg-zinc-50 text-[11px] text-zinc-600 flex items-center justify-between gap-2">
            <span data-testid="university-filter-matching-count">
              {loading
                ? t("ac.searching", "Searching global catalog...")
                : fetchError
                  ? t("common.error", "Connection issue")
                  : `${formatNumber(total)} ${t("univ.matching_institutions", "matching institutions")}`}
            </span>
            <div className="flex items-center gap-2">
              {normalizedValue.length > 0 && (
                <button
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    clearAllUniversities();
                  }}
                  className="font-semibold text-indigo-600 hover:underline"
                >
                  {t("filter.clear_universities", "Clear universities")}
                </button>
              )}
              {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />}
            </div>
          </div>

          {fetchError ? (
            <div data-testid="university-filter-error" className="p-5 text-center space-y-2">
              <AlertCircle className="h-6 w-6 text-red-600 mx-auto" />
              <p className="text-xs font-semibold text-red-900">{fetchError}</p>
              <button
                type="button"
                data-testid="university-filter-retry-btn"
                onMouseDown={(e) => {
                  e.preventDefault();
                  executeSearch(true);
                }}
                className="inline-flex items-center gap-1 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800"
              >
                <RefreshCw className="h-3 w-3" />
                {t("common.retry", "Retry")}
              </button>
            </div>
          ) : !loading && items.length === 0 ? (
            <div data-testid="university-filter-empty" className="p-6 text-center space-y-1.5">
              <Building2 className="h-6 w-6 text-zinc-400 mx-auto" />
              <p className="text-xs font-semibold text-zinc-800">
                {t("ac.empty_title", "No universities found")}
              </p>
              <p className="text-[11px] text-zinc-500">
                {t(
                  "ac.empty_hint",
                  "Try searching by official name, unaccented spelling, city, or country code (e.g., FR, CA, HT)."
                )}
              </p>
            </div>
          ) : (
            items.map((item, index) => {
              const isSelected = selectedSet.has(item.id);
              const isActive = index === activeIndex;
              const locationParts = [
                item.city,
                item.state_province,
                displayCountryName(item.country_code, item.country_name),
              ].filter(Boolean);

              return (
                <div
                  key={item.id}
                  id={`${listboxId}-opt-${item.id}`}
                  role="option"
                  aria-selected={isSelected}
                  data-testid={`university-option-${item.id}`}
                  onMouseEnter={() => setActiveIndex(index)}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    toggleItem(item);
                  }}
                  className={`px-3 py-2.5 cursor-pointer transition-colors flex items-start justify-between gap-2 ${
                    isActive
                      ? "bg-indigo-50/80"
                      : isSelected
                        ? "bg-indigo-50/40"
                        : "hover:bg-zinc-50"
                  }`}
                >
                  <div className="flex items-start gap-2 min-w-0">
                    {multiple && (
                      <span
                        className={`mt-0.5 h-4 w-4 rounded border flex items-center justify-center shrink-0 ${
                          isSelected
                            ? "bg-indigo-600 border-indigo-600 text-white"
                            : "border-zinc-300 bg-white"
                        }`}
                      >
                        {isSelected && <Check className="h-3 w-3" />}
                      </span>
                    )}
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex items-center gap-1.5">
                        <span aria-hidden="true" className="text-sm shrink-0">
                          {countryCodeToFlag(item.country_code)}
                        </span>
                        <span className="text-xs font-bold text-zinc-900 truncate">
                          {item.official_name}
                        </span>
                        {item.abbreviation && item.abbreviation !== item.official_name && (
                          <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-zinc-100 text-zinc-600 shrink-0">
                            {item.abbreviation}
                          </span>
                        )}
                      </div>
                      {item.local_name && item.local_name !== item.official_name && (
                        <div className="text-[11px] text-zinc-600 truncate pl-5">
                          {item.local_name}
                        </div>
                      )}
                      <div className="text-[11px] text-zinc-500 flex flex-wrap items-center gap-1.5 pl-5">
                        <span>{locationParts.join(", ")}</span>
                        <span>•</span>
                        <span className="capitalize">
                          {t(
                            `univ.type_${item.institution_type}`,
                            item.institution_type.replace(/_/g, " ")
                          )}
                        </span>
                        {item.campus_name && item.campus_name !== "Main Campus" && (
                          <>
                            <span>•</span>
                            <span className="text-indigo-700 font-medium">{item.campus_name}</span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-col items-end gap-1 shrink-0">
                    {renderStatusBadge(item.catalog_status)}
                    {!multiple && isSelected && <Check className="h-3.5 w-3.5 text-indigo-600" />}
                  </div>
                </div>
              );
            })
          )}

          {hasMore && !fetchError && (
            <div className="p-2 bg-zinc-50 text-center">
              <button
                type="button"
                data-testid="university-filter-load-more"
                onMouseDown={handleLoadMore}
                disabled={loadingMore}
                className="w-full rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
              >
                {loadingMore
                  ? t("ac.loading_more", "Loading more...")
                  : t("ac.load_more", "Load more universities ({shown} of {total})")
                      .replace("{shown}", formatNumber(items.length))
                      .replace("{total}", formatNumber(total))}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
