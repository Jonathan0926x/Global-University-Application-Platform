"use client";

import React, { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { AlertCircle, Check, ChevronDown, Globe2, Loader2, RefreshCw, Search, X } from "lucide-react";
import { CatalogCountryOption, countryCodeToFlag, fetchCatalogCountries } from "@/lib/api-client";
import { matchesCatalogCountryQuery } from "@/lib/filter-state";
import { useI18n } from "@/lib/i18n/context";

export interface CountryFilterSelectProps {
  value: string[];
  onChange: (countryCodes: string[], selectedOptions: CatalogCountryOption[]) => void;
  multiple?: boolean;
  acceptsFirstYear?: boolean;
  acceptsTransfer?: boolean;
  acceptsInternational?: boolean;
  label?: string;
  placeholder?: string;
  showHeader?: boolean;
  showChips?: boolean;
  disabled?: boolean;
  onCountriesLoaded?: (countries: CatalogCountryOption[]) => void;
  className?: string;
}

export function CountryFilterSelect({
  value,
  onChange,
  multiple = true,
  acceptsFirstYear,
  acceptsTransfer,
  acceptsInternational,
  label,
  placeholder,
  showHeader = true,
  showChips = true,
  disabled = false,
  onCountriesLoaded,
  className = "",
}: CountryFilterSelectProps) {
  const { t, language, formatNumber } = useI18n();
  const listboxId = useId();
  const containerRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [countries, setCountries] = useState<CatalogCountryOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [activeIndex, setActiveIndex] = useState<number>(-1);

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

  const loadCountries = useCallback(async () => {
    setLoading(true);
    setFetchError(null);
    try {
      const list = await fetchCatalogCountries({
        accepts_first_year: acceptsFirstYear,
        accepts_transfer: acceptsTransfer,
        accepts_international: acceptsInternational,
      });
      setCountries(list);
      onCountriesLoaded?.(list);
    } catch {
      setFetchError(
        t("filter.fetch_error", "Could not reach the university catalog service. Please retry.")
      );
    } finally {
      setLoading(false);
    }
  }, [acceptsFirstYear, acceptsTransfer, acceptsInternational, onCountriesLoaded, t]);

  useEffect(() => {
    loadCountries();
  }, [loadCountries]);

  // Close popover on outside click
  useEffect(() => {
    const onDocClick = (ev: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(ev.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const normalizedSelected = useMemo(
    () => Array.from(new Set((value || []).map((c) => c.trim().toUpperCase()).filter(Boolean))),
    [value]
  );
  const selectedSet = useMemo(() => new Set(normalizedSelected), [normalizedSelected]);

  const countryByCode = useMemo(
    () => Object.fromEntries(countries.map((c) => [c.code.toUpperCase(), c])),
    [countries]
  );

  const filteredCountries = useMemo(() => {
    if (!query.trim()) return countries;
    return countries.filter((c) =>
      matchesCatalogCountryQuery(c, query, displayCountryName(c.code, c.name))
    );
  }, [countries, query, displayCountryName]);

  const selectedCountTotal = useMemo(() => {
    if (normalizedSelected.length === 0) {
      return countries.reduce((acc, c) => acc + (c.count || 0), 0);
    }
    return normalizedSelected.reduce((acc, code) => acc + (countryByCode[code]?.count || 0), 0);
  }, [normalizedSelected, countries, countryByCode]);

  const emitChange = (nextCodes: string[]) => {
    const opts = nextCodes.map((c) => countryByCode[c]).filter(Boolean) as CatalogCountryOption[];
    onChange(nextCodes, opts);
  };

  const toggleCode = (rawCode: string) => {
    const code = rawCode.trim().toUpperCase();
    if (!multiple) {
      const next = selectedSet.has(code) ? [] : [code];
      emitChange(next);
      setIsOpen(false);
      setQuery("");
      return;
    }
    const next = selectedSet.has(code)
      ? normalizedSelected.filter((c) => c !== code)
      : [...normalizedSelected, code];
    emitChange(next);
  };

  const clearAllCountries = (e?: React.MouseEvent) => {
    e?.stopPropagation();
    emitChange([]);
    setQuery("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (!isOpen) {
      if (e.key === "ArrowDown" || e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        setIsOpen(true);
        setTimeout(() => searchInputRef.current?.focus(), 15);
      }
      return;
    }
    if (e.key === "Escape") {
      e.preventDefault();
      setIsOpen(false);
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) =>
        filteredCountries.length === 0 ? -1 : (prev + 1) % filteredCountries.length
      );
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) =>
        filteredCountries.length === 0
          ? -1
          : (prev - 1 + filteredCountries.length) % filteredCountries.length
      );
    } else if (e.key === "Enter" && activeIndex >= 0 && activeIndex < filteredCountries.length) {
      e.preventDefault();
      toggleCode(filteredCountries[activeIndex].code);
    }
  };

  return (
    <div ref={containerRef} data-testid="country-filter" className={`relative ${className}`}>
      {showHeader && (
        <div className="flex items-center justify-between gap-2 mb-1.5">
          <label className="inline-flex items-center gap-1.5 text-xs font-bold text-zinc-800">
            <Globe2 className="h-3.5 w-3.5 text-indigo-600" />
            <span>{label || t("filter.country_label", "Country")}</span>
            {countries.length > 0 && (
              <span className="rounded-full bg-zinc-100 border border-zinc-200 px-2 py-0.5 text-[10px] font-semibold text-zinc-600">
                {normalizedSelected.length > 0
                  ? `${normalizedSelected.length} ${t("filter.selected", "selected")} • ${formatNumber(selectedCountTotal)}`
                  : `${formatNumber(countries.length)} ${t("filter.countries_available", "countries")}`}
              </span>
            )}
          </label>
          {normalizedSelected.length > 0 && (
            <button
              type="button"
              data-testid="country-filter-clear"
              onClick={clearAllCountries}
              className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 hover:underline"
            >
              {t("filter.clear", "Clear")}
            </button>
          )}
        </div>
      )}

      {/* Trigger button */}
      <button
        type="button"
        disabled={disabled}
        data-testid="country-filter-trigger"
        aria-label={label || t("filter.country_label", "Country")}
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        onClick={() => {
          const nextOpen = !isOpen;
          setIsOpen(nextOpen);
          if (nextOpen) {
            setActiveIndex(filteredCountries.length > 0 ? 0 : -1);
            setTimeout(() => searchInputRef.current?.focus(), 15);
          }
        }}
        onKeyDown={handleKeyDown}
        className={`w-full flex items-center justify-between gap-2 rounded-xl border bg-white px-3 py-2.5 text-left text-xs transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50 ${
          isOpen
            ? "border-indigo-500 ring-2 ring-indigo-500/15"
            : normalizedSelected.length > 0
              ? "border-indigo-300 bg-indigo-50/30"
              : "border-zinc-300 hover:border-zinc-400"
        }`}
      >
        {normalizedSelected.length > 0 ? (
          <span className="flex items-center gap-1.5 min-w-0 truncate font-semibold text-zinc-900">
            <span className="truncate">
              {normalizedSelected
                .slice(0, 3)
                .map(
                  (cc) =>
                    `${countryCodeToFlag(cc)} ${displayCountryName(cc, countryByCode[cc]?.name)}`
                )
                .join(", ")}
              {normalizedSelected.length > 3 ? ` +${normalizedSelected.length - 3}` : ""}
            </span>
            <span className="text-[11px] font-medium text-indigo-700 shrink-0">
              ({formatNumber(selectedCountTotal)})
            </span>
          </span>
        ) : (
          <span className="flex items-center gap-2 text-zinc-500 truncate">
            <Search className="h-3.5 w-3.5 shrink-0 text-zinc-400" />
            <span className="truncate">
              {placeholder ||
                t(
                  "filter.country_placeholder",
                  "All catalog countries — search or select countries..."
                )}
            </span>
          </span>
        )}
        <div className="flex items-center gap-1.5 shrink-0">
          {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />}
          <ChevronDown
            className={`h-3.5 w-3.5 text-zinc-400 transition-transform ${isOpen ? "rotate-180" : ""}`}
          />
        </div>
      </button>

      {/* Selected Country Chips */}
      {showChips && normalizedSelected.length > 0 && (
        <div data-testid="country-selected-chips" className="mt-2 flex flex-wrap items-center gap-1.5">
          {normalizedSelected.map((cc) => {
            const meta = countryByCode[cc];
            const countLabel = meta ? ` (${formatNumber(meta.count)})` : "";
            return (
              <span
                key={cc}
                data-testid={`country-chip-${cc}`}
                className="inline-flex items-center gap-1 rounded-full bg-indigo-50 border border-indigo-200 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-900"
              >
                <span aria-hidden="true">{countryCodeToFlag(cc)}</span>
                <span>
                  {displayCountryName(cc, meta?.name)} · {cc}
                  {countLabel}
                </span>
                <button
                  type="button"
                  data-testid={`remove-country-${cc}`}
                  aria-label={`Remove ${displayCountryName(cc, meta?.name)}`}
                  onClick={() => toggleCode(cc)}
                  className="ml-0.5 rounded-full p-0.5 text-indigo-700 hover:bg-indigo-100 hover:text-red-700"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            );
          })}
        </div>
      )}

      {/* Searchable Dropdown Popover */}
      {isOpen && (
        <div
          data-testid="country-filter-popover"
          className="absolute z-50 mt-1.5 w-full min-w-[290px] sm:min-w-[340px] rounded-xl border border-zinc-200 bg-white shadow-xl overflow-hidden"
        >
          {/* Search input inside popover */}
          <div className="p-2.5 border-b border-zinc-100 bg-zinc-50/70">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-zinc-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                ref={searchInputRef}
                type="text"
                data-testid="country-filter-search-input"
                aria-label={t(
                  "filter.country_search_placeholder",
                  "Search country name or ISO code (FR, CA, HT, UK, US)..."
                )}
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setActiveIndex(0);
                }}
                onKeyDown={handleKeyDown}
                placeholder={t(
                  "filter.country_search_placeholder",
                  "Search country name or ISO code (FR, CA, HT, UK, US)..."
                )}
                className="w-full rounded-lg border border-zinc-300 bg-white pl-8 pr-7 py-1.5 text-xs text-zinc-900 placeholder:text-zinc-400 focus:border-indigo-500 focus:outline-none"
              />
              {query && (
                <button
                  type="button"
                  aria-label={t("filter.clear", "Clear")}
                  onClick={() => {
                    setQuery("");
                    searchInputRef.current?.focus();
                  }}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-700"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
            <div className="mt-1.5 flex items-center justify-between text-[11px] text-zinc-500 px-0.5">
              <span>
                {formatNumber(filteredCountries.length)}{" "}
                {t("filter.countries_available", "countries")}
              </span>
              {normalizedSelected.length > 0 && (
                <button
                  type="button"
                  onClick={clearAllCountries}
                  className="font-semibold text-indigo-600 hover:underline"
                >
                  {t("filter.clear_countries", "Clear countries")}
                </button>
              )}
            </div>
          </div>

          {/* Options List */}
          <div
            id={listboxId}
            role="listbox"
            aria-multiselectable={multiple}
            className="max-h-72 overflow-y-auto divide-y divide-zinc-100"
          >
            {fetchError ? (
              <div data-testid="country-filter-error" className="p-4 text-center space-y-2">
                <AlertCircle className="h-5 w-5 text-red-600 mx-auto" />
                <p className="text-xs font-semibold text-red-900">{fetchError}</p>
                <button
                  type="button"
                  onClick={loadCountries}
                  className="inline-flex items-center gap-1 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800"
                >
                  <RefreshCw className="h-3 w-3" />
                  {t("common.retry", "Retry")}
                </button>
              </div>
            ) : loading && countries.length === 0 ? (
              <div className="p-6 text-center text-xs text-zinc-500 flex items-center justify-center gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                <span>{t("ac.searching", "Searching global catalog...")}</span>
              </div>
            ) : filteredCountries.length === 0 ? (
              <div data-testid="country-filter-empty" className="p-6 text-center space-y-1">
                <Globe2 className="h-5 w-5 text-zinc-400 mx-auto" />
                <p className="text-xs font-semibold text-zinc-700">
                  {t("filter.country_empty", "No catalog countries match your search.")}
                </p>
              </div>
            ) : (
              filteredCountries.map((country, idx) => {
                const code = country.code.toUpperCase();
                const isSelected = selectedSet.has(code);
                const isActive = idx === activeIndex;
                const localizedName = displayCountryName(code, country.name);

                return (
                  <div
                    key={code}
                    role="option"
                    aria-selected={isSelected}
                    data-testid={`country-option-${code}`}
                    onMouseEnter={() => setActiveIndex(idx)}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      toggleCode(code);
                    }}
                    className={`px-3 py-2 cursor-pointer flex items-center justify-between gap-2 text-xs transition-colors ${
                      isActive
                        ? "bg-indigo-50/80"
                        : isSelected
                          ? "bg-indigo-50/40"
                          : "hover:bg-zinc-50"
                    }`}
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className={`h-4 w-4 rounded border flex items-center justify-center shrink-0 ${
                          isSelected
                            ? "bg-indigo-600 border-indigo-600 text-white"
                            : "border-zinc-300 bg-white"
                        }`}
                      >
                        {isSelected && <Check className="h-3 w-3" />}
                      </span>
                      <span aria-hidden="true" className="text-sm shrink-0">
                        {countryCodeToFlag(code)}
                      </span>
                      <span className="font-semibold text-zinc-900 truncate">{localizedName}</span>
                      <span className="rounded bg-zinc-100 px-1.5 py-0.2 font-mono text-[10px] text-zinc-600 shrink-0">
                        {code}
                        {country.iso3 ? ` · ${country.iso3}` : ""}
                      </span>
                    </div>
                    <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] font-semibold text-zinc-700 shrink-0">
                      {formatNumber(country.count)}
                    </span>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
