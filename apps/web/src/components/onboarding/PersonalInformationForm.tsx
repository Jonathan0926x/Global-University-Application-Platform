"use client";

import React from "react";
import { CountryItem } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

export interface PersonalInfoFormValues {
  firstName: string;
  middleName: string;
  lastName: string;
  preferredFirstName: string;
  dateOfBirth: string;
  email: string;
  phoneNumber: string;
  citizenshipCountry: string;
  residenceCountry: string;
  city: string;
  preferredLanguage: string;
}

interface PersonalInformationFormProps {
  values: PersonalInfoFormValues;
  countries: CountryItem[];
  fieldErrors: Record<string, string>;
  onChange: (patch: Partial<PersonalInfoFormValues>) => void;
}

const FALLBACK_COUNTRIES: Array<{ code: string; name: string }> = [
  { code: "HT", name: "Haiti" },
  { code: "CA", name: "Canada" },
  { code: "FR", name: "France" },
  { code: "US", name: "United States" },
  { code: "GB", name: "United Kingdom" },
  { code: "BE", name: "Belgium" },
  { code: "CH", name: "Switzerland" },
  { code: "DE", name: "Germany" },
  { code: "DO", name: "Dominican Republic" },
  { code: "BR", name: "Brazil" },
  { code: "SN", name: "Senegal" },
  { code: "MA", name: "Morocco" },
];

export function PersonalInformationForm({
  values,
  countries,
  fieldErrors,
  onChange,
}: PersonalInformationFormProps) {
  const { t } = useI18n();
  const countryOptions = countries.length > 0 ? countries : FALLBACK_COUNTRIES;

  return (
    <div className="space-y-5" data-testid="onboarding-personal-info-form">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label htmlFor="onb-first-name" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.first_name", "Legal First Name")} *
          </label>
          <input
            id="onb-first-name"
            type="text"
            value={values.firstName}
            onChange={(e) => onChange({ firstName: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
          {fieldErrors.firstName && (
            <p className="mt-1 text-xs font-medium text-red-600">{t(fieldErrors.firstName, "Legal first name is required.")}</p>
          )}
        </div>

        <div>
          <label htmlFor="onb-middle-name" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.middle_name", "Middle Name (Optional)")}
          </label>
          <input
            id="onb-middle-name"
            type="text"
            value={values.middleName}
            onChange={(e) => onChange({ middleName: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="onb-last-name" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.last_name", "Legal Last Name")} *
          </label>
          <input
            id="onb-last-name"
            type="text"
            value={values.lastName}
            onChange={(e) => onChange({ lastName: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
          {fieldErrors.lastName && (
            <p className="mt-1 text-xs font-medium text-red-600">{t(fieldErrors.lastName, "Legal last name is required.")}</p>
          )}
        </div>

        <div>
          <label htmlFor="onb-pref-name" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.preferred_name", "Preferred Name (Optional)")}
          </label>
          <input
            id="onb-pref-name"
            type="text"
            value={values.preferredFirstName}
            onChange={(e) => onChange({ preferredFirstName: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="onb-dob" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.dob", "Date of Birth")} *
          </label>
          <input
            id="onb-dob"
            type="date"
            value={values.dateOfBirth}
            onChange={(e) => onChange({ dateOfBirth: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
          {fieldErrors.dateOfBirth && (
            <p className="mt-1 text-xs font-medium text-red-600">
              {t(fieldErrors.dateOfBirth, "Please enter a valid date of birth.")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="onb-email" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("auth.email", "Email Address")} *
          </label>
          <input
            id="onb-email"
            type="email"
            readOnly
            value={values.email}
            className="w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-sm text-zinc-700"
          />
        </div>

        <div>
          <label htmlFor="onb-phone" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.phone", "Phone Number")}
          </label>
          <input
            id="onb-phone"
            type="tel"
            placeholder="+509 3700 0000"
            value={values.phoneNumber}
            onChange={(e) => onChange({ phoneNumber: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="onb-pref-lang" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.pref_comm_lang", "Preferred Communication Language")}
          </label>
          <select
            id="onb-pref-lang"
            value={values.preferredLanguage}
            onChange={(e) => onChange({ preferredLanguage: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            <option value="en-US">English (en-US)</option>
            <option value="fr-FR">Français (fr-FR)</option>
            <option value="ht-HT">Kreyòl Ayisyen (ht-HT)</option>
          </select>
        </div>

        <div>
          <label htmlFor="onb-citizenship" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.citizenship", "Country of Citizenship")} *
          </label>
          <select
            id="onb-citizenship"
            value={values.citizenshipCountry}
            onChange={(e) => onChange({ citizenshipCountry: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            {countryOptions.map((c) => (
              <option key={c.code} value={c.code}>
                {c.name} ({c.code})
              </option>
            ))}
          </select>
          {fieldErrors.citizenshipCountry && (
            <p className="mt-1 text-xs font-medium text-red-600">
              {t(fieldErrors.citizenshipCountry, "Country of citizenship is required.")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="onb-residence" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.residence_country", "Country of Residence / Current Country")} *
          </label>
          <select
            id="onb-residence"
            value={values.residenceCountry}
            onChange={(e) => onChange({ residenceCountry: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            {countryOptions.map((c) => (
              <option key={c.code} value={c.code}>
                {c.name} ({c.code})
              </option>
            ))}
          </select>
          {fieldErrors.residenceCountry && (
            <p className="mt-1 text-xs font-medium text-red-600">
              {t(fieldErrors.residenceCountry, "Country of residence is required.")}
            </p>
          )}
        </div>

        <div className="sm:col-span-2">
          <label htmlFor="onb-city" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.current_city", "Current City")} *
          </label>
          <input
            id="onb-city"
            type="text"
            placeholder={t("onb.placeholder.city", "e.g., Port-au-Prince, Montréal, Paris")}
            value={values.city}
            onChange={(e) => onChange({ city: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
          {fieldErrors.city && (
            <p className="mt-1 text-xs font-medium text-red-600">{t(fieldErrors.city, "Current city is required.")}</p>
          )}
        </div>
      </div>
    </div>
  );
}
