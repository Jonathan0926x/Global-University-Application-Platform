"use client";

import React, { useCallback, useMemo, useState } from "react";
import { AlertTriangle, RotateCcw, SlidersHorizontal } from "lucide-react";
import {
  CatalogCountryOption,
  InstitutionAutocompleteItem,
} from "@/lib/api-client";
import { detectCountryUniversityConflict } from "@/lib/filter-state";
import { useI18n } from "@/lib/i18n/context";
import { CountryFilterSelect } from "./CountryFilterSelect";
import { UniversityFilterSelect } from "./UniversityFilterSelect";

export interface CountryUniversityFilterBarProps {
  countryCodes: string[];
  onCountryCodesChange: (codes: string[], options: CatalogCountryOption[]) => void;
  institutionIds: string[];
  onInstitutionIdsChange: (ids: string[], items: InstitutionAutocompleteItem[]) => void;
  multipleCountries?: boolean;
  multipleUniversities?: boolean;
  acceptsFirstYear?: boolean;
  acceptsTransfer?: boolean;
  acceptsInternational?: boolean;
  totalMatchingOverride?: number;
  extraActiveFiltersCount?: number;
  serverConflictDetected?: boolean;
  serverConflictMessage?: string | null;
  onSelectedUniversitiesChange?: (items: InstitutionAutocompleteItem[]) => void;
  onClearAll?: () => void;
  layout?: "two-column" | "stacked";
  className?: string;
}

export function CountryUniversityFilterBar({
  countryCodes,
  onCountryCodesChange,
  institutionIds,
  onInstitutionIdsChange,
  multipleCountries = true,
  multipleUniversities = true,
  acceptsFirstYear,
  acceptsTransfer,
  acceptsInternational,
  totalMatchingOverride,
  extraActiveFiltersCount = 0,
  serverConflictDetected = false,
  serverConflictMessage = null,
  onSelectedUniversitiesChange,
  onClearAll,
  layout = "two-column",
  className = "",
}: CountryUniversityFilterBarProps) {
  const { t, language, formatNumber } = useI18n();
  const [selectedUniversities, setSelectedUniversities] = useState<InstitutionAutocompleteItem[]>([]);
  const [catalogCountries, setCatalogCountries] = useState<CatalogCountryOption[]>([]);
  const [autocompleteTotal, setAutocompleteTotal] = useState<number>(0);

  const displayCountryName = useCallback(
    (code: string) => {
      const found = catalogCountries.find((c) => c.code.toUpperCase() === code.toUpperCase());
      try {
        return new Intl.DisplayNames([language.tag], { type: "region" }).of(code.toUpperCase()) || found?.name || code;
      } catch {
        return found?.name || code;
      }
    },
    [language.tag, catalogCountries]
  );

  const clientConflict = useMemo(
    () =>
      detectCountryUniversityConflict(
        countryCodes,
        selectedUniversities,
        (code) => displayCountryName(code)
      ),
    [countryCodes, selectedUniversities, displayCountryName]
  );

  const isConflict = serverConflictDetected || clientConflict.conflict;
  const conflictMessage = serverConflictMessage || clientConflict.message;

  const activeFilterCount =
    countryCodes.length + institutionIds.length + Math.max(0, extraActiveFiltersCount);

  const displayedTotal = useMemo(() => {
    if (isConflict) return 0;
    if (totalMatchingOverride !== undefined) return totalMatchingOverride;
    if (institutionIds.length > 0) {
      if (countryCodes.length === 0) return institutionIds.length;
      const ccSet = new Set(countryCodes.map((c) => c.toUpperCase()));
      const matchingSelected = selectedUniversities.filter((u) =>
        ccSet.has(u.country_code.trim().toUpperCase())
      );
      return matchingSelected.length;
    }
    if (autocompleteTotal > 0) return autocompleteTotal;
    if (catalogCountries.length > 0) {
      if (countryCodes.length === 0) {
        return catalogCountries.reduce((acc, c) => acc + (c.count || 0), 0);
      }
      const ccSet = new Set(countryCodes.map((c) => c.toUpperCase()));
      return catalogCountries
        .filter((c) => ccSet.has(c.code.toUpperCase()))
        .reduce((acc, c) => acc + (c.count || 0), 0);
    }
    return autocompleteTotal;
  }, [
    isConflict,
    totalMatchingOverride,
    institutionIds.length,
    countryCodes,
    selectedUniversities,
    autocompleteTotal,
    catalogCountries,
  ]);

  const handleClearAll = () => {
    if (onClearAll) {
      onClearAll();
      return;
    }
    onCountryCodesChange([], []);
    onInstitutionIdsChange([], []);
  };

  return (
    <div data-testid="country-university-filter-bar" className={`space-y-3 ${className}`}>
      {/* Two Visibly Distinct Filter Controls: Filter A (Country) | Filter B (University) */}
      <div
        className={
          layout === "stacked"
            ? "grid grid-cols-1 gap-3.5"
            : "grid grid-cols-1 md:grid-cols-2 gap-4"
        }
      >
        <div className="rounded-xl border border-zinc-200/90 bg-zinc-50/50 p-3">
          <CountryFilterSelect
            value={countryCodes}
            onChange={onCountryCodesChange}
            multiple={multipleCountries}
            acceptsFirstYear={acceptsFirstYear}
            acceptsTransfer={acceptsTransfer}
            acceptsInternational={acceptsInternational}
            onCountriesLoaded={setCatalogCountries}
          />
        </div>

        <div className="rounded-xl border border-zinc-200/90 bg-zinc-50/50 p-3">
          <UniversityFilterSelect
            value={institutionIds}
            onChange={onInstitutionIdsChange}
            countryCodes={countryCodes}
            multiple={multipleUniversities}
            acceptsFirstYear={acceptsFirstYear}
            acceptsTransfer={acceptsTransfer}
            acceptsInternational={acceptsInternational}
            onTotalMatchingChange={setAutocompleteTotal}
            onSelectedItemsChange={(items) => {
              setSelectedUniversities(items);
              onSelectedUniversitiesChange?.(items);
            }}
          />
        </div>
      </div>

      {/* Active Filter Count, Matching Result Summary & Clear All */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-600 px-0.5">
        <div className="flex flex-wrap items-center gap-2">
          <span
            data-testid="filter-bar-matching-count"
            className="inline-flex items-center gap-1.5 font-medium text-zinc-700"
          >
            <SlidersHorizontal className="h-3.5 w-3.5 text-indigo-600" />
            <strong className="text-zinc-900">{formatNumber(displayedTotal)}</strong>{" "}
            {t("univ.matching_institutions", "matching institutions")}
          </span>
          {activeFilterCount > 0 && (
            <span
              data-testid="active-filter-count"
              className="rounded-full bg-indigo-100 border border-indigo-200 px-2.5 py-0.5 text-[11px] font-bold text-indigo-800"
            >
              {t("filter.active_filters", "Active filters")}: {activeFilterCount}
            </span>
          )}
        </div>

        {activeFilterCount > 0 && (
          <button
            type="button"
            data-testid="clear-all-filters-btn"
            onClick={handleClearAll}
            className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-800 hover:underline"
          >
            <RotateCcw className="h-3 w-3" />
            {t("filter.clear_all", "Clear all filters")}
          </button>
        )}
      </div>

      {/* Explicit Filter Conflict Explanation (0 Results, Never Silently Ignoring Either Filter) */}
      {isConflict && conflictMessage && (
        <div
          role="alert"
          data-testid="filter-conflict-banner"
          className="rounded-xl border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-950 space-y-2"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="font-bold text-amber-950">
                {t(
                  "filter.conflict_title",
                  "Country and University Filters Do Not Overlap (0 Matching Institutions)"
                )}
              </p>
              <p className="text-amber-900 leading-relaxed">{conflictMessage}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 pl-6">
            {multipleCountries &&
              clientConflict.conflictingInstitutions.slice(0, 2).map((inst) => {
                const cc = inst.country_code.trim().toUpperCase();
                return (
                  <button
                    key={cc}
                    type="button"
                    data-testid={`conflict-include-country-${cc}`}
                    onClick={() => {
                      const next = Array.from(new Set([...countryCodes, cc]));
                      onCountryCodesChange(next, []);
                    }}
                    className="rounded-lg border border-amber-400 bg-white px-2.5 py-1 text-[11px] font-semibold text-amber-900 hover:bg-amber-100"
                  >
                    {t("filter.conflict_add_country", "Include {country} in Country filter").replace(
                      "{country}",
                      `${displayCountryName(cc)} (${cc})`
                    )}
                  </button>
                );
              })}
            <button
              type="button"
              data-testid="conflict-clear-country-btn"
              onClick={() => onCountryCodesChange([], [])}
              className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              {t("filter.clear_countries", "Clear countries")}
            </button>
            <button
              type="button"
              data-testid="conflict-clear-university-btn"
              onClick={() => onInstitutionIdsChange([], [])}
              className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              {t("filter.clear_universities", "Clear universities")}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
