"use client";

import React, { useState } from "react";
import { X } from "lucide-react";
import { countryCodeToFlag, InstitutionAutocompleteItem } from "@/lib/api-client";
import { UniversityAutocomplete } from "@/components/universities/UniversityAutocomplete";
import { StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

export interface PreferredUniversityRef {
  institution_id?: string | null;
  official_name: string;
  country_code?: string | null;
}

export interface AcademicInterestsValues {
  intendedMajor: string;
  isMajorUndecided: boolean;
  secondaryInterest: string;
  intendedDegreeLevel: string;
  preferredCountries: string[];
  preferredUniversities: PreferredUniversityRef[];
  intendedEntryYear: string;
  intendedEntryTerm: string;
  preferredInstructionLanguage: string;
  desiredTransferableCredits?: string;
}

interface AcademicInterestsFormProps {
  pathway: StudentPathway;
  values: AcademicInterestsValues;
  fieldErrors: Record<string, string>;
  onChange: (patch: Partial<AcademicInterestsValues>) => void;
}

const DESTINATION_COUNTRIES = [
  "CA",
  "FR",
  "US",
  "GB",
  "BE",
  "CH",
  "DE",
  "NL",
  "ES",
  "IT",
  "HT",
  "JP",
  "KR",
  "AU",
  "ZA",
];

export function AcademicInterestsForm({
  pathway,
  values,
  fieldErrors,
  onChange,
}: AcademicInterestsFormProps) {
  const { t, language } = useI18n();
  const [pickerInstId, setPickerInstId] = useState("");
  const isTransfer = pathway === "transfer";

  const countryLabel = (code: string) => {
    try {
      return new Intl.DisplayNames([language.tag], { type: "region" }).of(code) || code;
    } catch {
      return code;
    }
  };

  const toggleCountry = (cc: string) => {
    const exists = values.preferredCountries.includes(cc);
    const next = exists
      ? values.preferredCountries.filter((x) => x !== cc)
      : [...values.preferredCountries, cc];
    onChange({ preferredCountries: next });
  };

  const handleSelectPreferredUniv = (instId: string, item?: InstitutionAutocompleteItem) => {
    setPickerInstId("");
    if (!instId || !item) return;
    if (values.preferredUniversities.some((u) => u.institution_id === instId)) return;
    onChange({
      preferredUniversities: [
        ...values.preferredUniversities,
        {
          institution_id: instId,
          official_name: item.official_name,
          country_code: item.country_code,
        },
      ],
    });
  };

  return (
    <div
      className="space-y-5"
      data-testid={isTransfer ? "onboarding-tr-intended-form" : "onboarding-fy-interests-form"}
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="sm:col-span-2 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label htmlFor="onb-intended-major" className="text-xs font-bold text-zinc-700">
              {isTransfer
                ? t("onb.field.tr_intended_major", "Intended Transfer Major")
                : t("onb.field.intended_major", "Intended Major / Field of Study")}{" "}
              *
            </label>
            <label className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-700 cursor-pointer">
              <input
                type="checkbox"
                data-testid="onb-major-undecided-checkbox"
                checked={values.isMajorUndecided}
                onChange={(e) =>
                  onChange({
                    isMajorUndecided: e.target.checked,
                    intendedMajor: e.target.checked ? "" : values.intendedMajor,
                  })
                }
                className="rounded border-zinc-300 text-indigo-600"
              />
              <span>{t("onb.field.undecided_major", "I am currently undecided / exploratory")}</span>
            </label>
          </div>
          <input
            id="onb-intended-major"
            type="text"
            disabled={values.isMajorUndecided}
            placeholder={t("onb.placeholder.major", "e.g., Computer Science, Civil Engineering, Economics")}
            value={values.intendedMajor}
            onChange={(e) => onChange({ intendedMajor: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm disabled:bg-zinc-50 disabled:text-zinc-400"
          />
          {fieldErrors.intendedMajor && (
            <p className="text-xs font-medium text-red-600">
              {t(fieldErrors.intendedMajor, "Please enter an intended major or select Undecided.")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="onb-secondary-interest" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.secondary_interest", "Secondary Academic Interest (Optional)")}
          </label>
          <input
            id="onb-secondary-interest"
            type="text"
            placeholder="e.g., Data Science, Public Policy"
            value={values.secondaryInterest}
            onChange={(e) => onChange({ secondaryInterest: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label htmlFor="onb-degree-level" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.intended_degree", "Intended Degree")} *
          </label>
          <select
            id="onb-degree-level"
            value={values.intendedDegreeLevel}
            onChange={(e) => onChange({ intendedDegreeLevel: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
          >
            <option value="bachelors">{t("onb.degree.bachelors", "Bachelor's Degree / Licence")}</option>
            <option value="associate">{t("onb.degree.associate", "Associate Degree / DEC / BTS")}</option>
            <option value="engineering_diploma">
              {t("onb.degree.engineering", "Engineering Degree / Diplôme d'Ingénieur")}
            </option>
          </select>
        </div>

        <div>
          <label htmlFor="onb-entry-year" className="mb-1 block text-xs font-bold text-zinc-700">
            {isTransfer
              ? t("onb.field.tr_entry_year", "Desired Transfer Entry Year")
              : t("onb.field.entry_year", "Intended Entry Year")}{" "}
            *
          </label>
          <select
            id="onb-entry-year"
            value={values.intendedEntryYear}
            onChange={(e) => onChange({ intendedEntryYear: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
          >
            <option value="2027">2027</option>
            <option value="2028">2028</option>
            <option value="2029">2029</option>
            <option value="2030">2030</option>
          </select>
        </div>

        <div>
          <label htmlFor="onb-entry-term" className="mb-1 block text-xs font-bold text-zinc-700">
            {isTransfer
              ? t("onb.field.tr_entry_term", "Desired Entry Term")
              : t("onb.field.entry_term", "Intended Entry Term")}{" "}
            *
          </label>
          <select
            id="onb-entry-term"
            value={values.intendedEntryTerm}
            onChange={(e) => onChange({ intendedEntryTerm: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
          >
            <option value="Fall 2027">{t("term.fall_2027", "Fall 2027")}</option>
            <option value="Spring 2028">{t("term.spring_2028", "Spring / Winter 2028")}</option>
            <option value="Fall 2028">{t("term.fall_2028", "Fall 2028")}</option>
          </select>
        </div>

        <div>
          <label htmlFor="onb-instruction-lang" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.instruction_lang", "Preferred Language of Instruction")}
          </label>
          <select
            id="onb-instruction-lang"
            value={values.preferredInstructionLanguage}
            onChange={(e) => onChange({ preferredInstructionLanguage: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
          >
            <option value="en">{t("onb.lang.english", "English")}</option>
            <option value="fr">{t("onb.lang.french", "French")}</option>
            <option value="bilingual_en_fr">{t("onb.lang.bilingual", "English or French")}</option>
            <option value="any">{t("onb.lang.any", "Open to any language")}</option>
          </select>
        </div>

        {isTransfer && (
          <div>
            <label htmlFor="onb-desired-credits" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.field.desired_transfer_credits", "Desired Number of Transferable Credits")}
            </label>
            <input
              id="onb-desired-credits"
              type="number"
              min={0}
              step="0.5"
              placeholder="e.g., 60"
              value={values.desiredTransferableCredits || ""}
              onChange={(e) => onChange({ desiredTransferableCredits: e.target.value })}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>
        )}
      </div>

      {/* Preferred Destination Countries */}
      <div className="space-y-2">
        <label className="block text-xs font-bold text-zinc-700">
          {t("onb.field.preferred_countries", "Preferred Destination Countries")} *
        </label>
        <div className="flex flex-wrap gap-2">
          {DESTINATION_COUNTRIES.map((cc) => {
            const active = values.preferredCountries.includes(cc);
            return (
              <button
                key={cc}
                type="button"
                data-testid={`pref-country-pill-${cc}`}
                onClick={() => toggleCountry(cc)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors ${
                  active
                    ? isTransfer
                      ? "border-sky-600 bg-sky-50 text-sky-900"
                      : "border-indigo-600 bg-indigo-50 text-indigo-900"
                    : "border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-50"
                }`}
              >
                <span>{countryCodeToFlag(cc)}</span>
                <span>{countryLabel(cc)}</span>
              </button>
            );
          })}
        </div>
        {fieldErrors.preferredCountries && (
          <p className="text-xs font-medium text-red-600">
            {t(fieldErrors.preferredCountries, "Select at least one preferred destination country.")}
          </p>
        )}
      </div>

      {/* Preferred Universities (Optional Shortlist) */}
      <div className="space-y-2">
        <label className="block text-xs font-bold text-zinc-700">
          {t("onb.field.preferred_universities", "Preferred Universities (Optional)")}
        </label>
        <UniversityAutocomplete
          value={pickerInstId}
          onChange={handleSelectPreferredUniv}
          acceptsFirstYear={!isTransfer ? true : undefined}
          acceptsTransfer={isTransfer ? true : undefined}
          placeholder={t("onb.placeholder.pref_univ", "Search and add universities you are interested in...")}
          ariaLabel={t("onb.field.preferred_universities", "Preferred Universities")}
        />
        {values.preferredUniversities.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            {values.preferredUniversities.map((u, idx) => (
              <span
                key={`${u.institution_id || u.official_name}-${idx}`}
                className="inline-flex items-center gap-1.5 rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1 text-xs font-semibold text-zinc-800"
              >
                <span>{countryCodeToFlag(u.country_code || "")}</span>
                <span>{u.official_name}</span>
                <button
                  type="button"
                  aria-label={`${t("common.remove", "Remove")} ${u.official_name}`}
                  onClick={() =>
                    onChange({
                      preferredUniversities: values.preferredUniversities.filter((_, i) => i !== idx),
                    })
                  }
                  className="text-zinc-400 hover:text-zinc-700"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
