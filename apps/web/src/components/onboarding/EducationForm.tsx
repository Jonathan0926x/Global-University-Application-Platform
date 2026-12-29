"use client";

import React from "react";
import { CountryItem } from "@/lib/api-client";
import { GRADING_SCALE_OPTIONS } from "@/lib/onboarding-engine";
import { useI18n } from "@/lib/i18n/context";

export interface FirstYearEducationValues {
  schoolName: string;
  schoolCountry: string;
  schoolCity: string;
  graduationStatus: string;
  expectedGraduationDate: string;
  actualGraduationDate: string;
  educationSystem: string;
  curriculum: string;
  gradingScaleType: string;
  gradingScaleLabel: string;
  reportedGradeValue: string;
  canadianProvince?: string;
  honorsMention?: string;
  classRank: string;
  classSize: string;
  transcriptAvailability: string;
}

interface EducationFormProps {
  values: FirstYearEducationValues;
  countries: CountryItem[];
  fieldErrors: Record<string, string>;
  onChange: (patch: Partial<FirstYearEducationValues>) => void;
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
];

export function EducationForm({
  values,
  countries,
  fieldErrors,
  onChange,
}: EducationFormProps) {
  const { t } = useI18n();
  const countryOptions = countries.length > 0 ? countries : FALLBACK_COUNTRIES;

  return (
    <div className="space-y-5" data-testid="onboarding-fy-education-form">
      <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-3.5 text-xs text-zinc-700">
        {t(
          "onb.fy.original_scale_notice",
          "Enter your grades on your school's original grading scale (e.g., 0–20 Baccalauréat, 4.0 GPA, Percentage, or Letter Grades). UniGlobe preserves your exact reported scale without silent conversions."
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="sm:col-span-2">
          <label htmlFor="fy-school-name" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.school_name", "Current or Most Recent High School Name")} *
          </label>
          <input
            id="fy-school-name"
            type="text"
            placeholder="e.g., Institution Saint-Louis de Gonzague"
            value={values.schoolName}
            onChange={(e) => onChange({ schoolName: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
          {fieldErrors.schoolName && (
            <p className="mt-1 text-xs font-medium text-red-600">
              {t(fieldErrors.schoolName, "High school name is required.")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="fy-school-country" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.school_country", "School Country")} *
          </label>
          <select
            id="fy-school-country"
            value={values.schoolCountry}
            onChange={(e) => onChange({ schoolCountry: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            {countryOptions.map((c) => (
              <option key={c.code} value={c.code}>
                {c.name} ({c.code})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="fy-school-city" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.school_city", "School City")}
          </label>
          <input
            id="fy-school-city"
            type="text"
            value={values.schoolCity}
            onChange={(e) => onChange({ schoolCity: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="fy-grad-status" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.grad_status", "Graduation Status")} *
          </label>
          <select
            id="fy-grad-status"
            value={values.graduationStatus}
            onChange={(e) => onChange({ graduationStatus: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            <option value="currently_enrolled">
              {t("onb.grad.currently_enrolled", "Currently completing secondary school")}
            </option>
            <option value="graduated">
              {t("onb.grad.graduated", "Already graduated from secondary school")}
            </option>
            <option value="gap_year">{t("onb.grad.gap_year", "Graduated (on gap year)")}</option>
          </select>
        </div>

        {values.graduationStatus === "graduated" || values.graduationStatus === "gap_year" ? (
          <div>
            <label htmlFor="fy-actual-grad-date" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.field.actual_grad_date", "Actual Graduation Date")} *
            </label>
            <input
              id="fy-actual-grad-date"
              type="date"
              value={values.actualGraduationDate}
              onChange={(e) => onChange({ actualGraduationDate: e.target.value })}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
            />
            {fieldErrors.graduationDate && (
              <p className="mt-1 text-xs font-medium text-red-600">
                {t(fieldErrors.graduationDate, "Graduation date is required.")}
              </p>
            )}
          </div>
        ) : (
          <div>
            <label htmlFor="fy-exp-grad-date" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.field.exp_grad_date", "Expected Graduation Date")} *
            </label>
            <input
              id="fy-exp-grad-date"
              type="date"
              value={values.expectedGraduationDate}
              onChange={(e) => onChange({ expectedGraduationDate: e.target.value })}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
            />
            {fieldErrors.graduationDate && (
              <p className="mt-1 text-xs font-medium text-red-600">
                {t(fieldErrors.graduationDate, "Expected graduation date is required.")}
              </p>
            )}
          </div>
        )}

        <div>
          <label htmlFor="fy-edu-system" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.edu_system", "Education / Examination System")}
          </label>
          <input
            id="fy-edu-system"
            type="text"
            placeholder="e.g., MENFP Haiti, French Ministry, IB, Cambridge, US High School"
            value={values.educationSystem}
            onChange={(e) => onChange({ educationSystem: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="fy-curriculum" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.curriculum", "Curriculum / Diploma")} *
          </label>
          <select
            id="fy-curriculum"
            value={values.curriculum}
            onChange={(e) => onChange({ curriculum: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            <option value="Haitian Baccalauréat (NSIV / Philo)">Haitian Baccalauréat (NSIV / Philo)</option>
            <option value="French Baccalauréat">French Baccalauréat</option>
            <option value="International Baccalaureate (IB)">International Baccalaureate (IB)</option>
            <option value="US High School Diploma">US High School Diploma</option>
            <option value="Canadian Provincial Secondary Diploma">Canadian Provincial Secondary Diploma</option>
            <option value="Cambridge A-Levels / IGCSE">Cambridge A-Levels / IGCSE</option>
            <option value="Other National Secondary Diploma">Other National Secondary Diploma</option>
          </select>
          {fieldErrors.curriculum && (
            <p className="mt-1 text-xs font-medium text-red-600">
              {t(fieldErrors.curriculum, "Curriculum is required.")}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="fy-scale-type" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.grading_scale", "Original Grading Scale")} *
          </label>
          <select
            id="fy-scale-type"
            value={values.gradingScaleType}
            onChange={(e) => onChange({ gradingScaleType: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            {GRADING_SCALE_OPTIONS.map((sc) => (
              <option key={sc.value} value={sc.value}>
                {t(sc.labelKey, sc.fallback)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="fy-reported-grade" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.reported_grade", "GPA or Academic Average (Original Scale)")} *
          </label>
          <input
            id="fy-reported-grade"
            type="text"
            placeholder={
              values.gradingScaleType === "scale_20"
                ? "e.g., 16.4 or 16.4/20"
                : values.gradingScaleType === "scale_4"
                  ? "e.g., 3.875"
                  : values.gradingScaleType === "ib_diploma_45"
                    ? "e.g., 38 (0–45 integer)"
                    : values.gradingScaleType === "ib_subject_1_7"
                      ? "e.g., 6 (1–7 integer)"
                      : values.gradingScaleType === "alevel"
                        ? "e.g., A*AA or A*, A, B"
                        : values.gradingScaleType === "canadian_provincial"
                          ? "e.g., 91.5% or A"
                          : values.gradingScaleType === "percentage"
                            ? "e.g., 94.75"
                            : "e.g., A / First Class / Très Bien"
            }
            value={values.reportedGradeValue}
            onChange={(e) => onChange({ reportedGradeValue: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          />
          {fieldErrors.reportedGradeValue && (
            <p className="mt-1 text-xs font-medium text-red-600" data-testid="fy-grade-error">
              {t(fieldErrors.reportedGradeValue, "Please enter a valid result on the selected grading scale.")}
            </p>
          )}
        </div>

        {values.gradingScaleType === "canadian_provincial" && (
          <div>
            <label htmlFor="fy-canadian-prov" className="mb-1 block text-xs font-bold text-zinc-700">
              Canadian Province / Territory
            </label>
            <select
              id="fy-canadian-prov"
              value={values.canadianProvince || "ON"}
              onChange={(e) => onChange({ canadianProvince: e.target.value })}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
            >
              {["ON", "QC", "BC", "AB", "MB", "NB", "NL", "NS", "PE", "SK", "NT", "NU", "YT"].map((pv) => (
                <option key={pv} value={pv}>
                  {pv}
                </option>
              ))}
            </select>
          </div>
        )}

        {values.gradingScaleType === "other" && (
          <div className="sm:col-span-2">
            <label htmlFor="fy-scale-label" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.field.scale_description", "Institution-Defined Scale Description")} *
            </label>
            <input
              id="fy-scale-label"
              data-testid="fy-scale-label-input"
              type="text"
              placeholder="e.g., Swiss 1.0–6.0 Scale or German 1.0–6.0 Abitur Scale"
              value={values.gradingScaleLabel}
              onChange={(e) => onChange({ gradingScaleLabel: e.target.value })}
              className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
            />
            {fieldErrors.gradingScaleLabel && (
              <p className="mt-1 text-xs font-medium text-red-600" data-testid="fy-scale-label-error">
                {t(
                  fieldErrors.gradingScaleLabel,
                  "Describe your institution's grading scale so your grade can be interpreted accurately."
                )}
              </p>
            )}
          </div>
        )}

        <div>
          <label htmlFor="fy-class-rank" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.class_rank", "Class Rank (Optional)")}
          </label>
          <div className="flex items-center gap-2">
            <input
              id="fy-class-rank"
              type="number"
              min={1}
              placeholder={t("onb.placeholder.rank", "Rank (e.g., 3)")}
              value={values.classRank}
              onChange={(e) => onChange({ classRank: e.target.value })}
              className="w-1/2 rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
            <span className="text-xs text-zinc-500">/</span>
            <input
              aria-label={t("onb.field.class_size", "Class Size")}
              type="number"
              min={1}
              placeholder={t("onb.placeholder.class_size", "Size (e.g., 120)")}
              value={values.classSize}
              onChange={(e) => onChange({ classSize: e.target.value })}
              className="w-1/2 rounded-xl border border-zinc-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label htmlFor="fy-transcript-avail" className="mb-1 block text-xs font-bold text-zinc-700">
            {t("onb.field.transcript_avail", "Academic Transcript Availability")}
          </label>
          <select
            id="fy-transcript-avail"
            value={values.transcriptAvailability}
            onChange={(e) => onChange({ transcriptAvailability: e.target.value })}
            className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm focus:border-zinc-900 focus:outline-none"
          >
            <option value="official_ready">{t("onb.tr_avail.official", "Official transcript ready")}</option>
            <option value="unofficial_ready">{t("onb.tr_avail.unofficial", "Unofficial copy ready")}</option>
            <option value="requested">{t("onb.tr_avail.requested", "Requested from school")}</option>
            <option value="not_yet_available">{t("onb.tr_avail.not_yet", "Not yet issued")}</option>
          </select>
        </div>
      </div>
    </div>
  );
}
