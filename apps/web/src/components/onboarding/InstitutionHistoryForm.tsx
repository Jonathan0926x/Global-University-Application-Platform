"use client";

import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Edit2,
  Loader2,
  Plus,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  CountryItem,
  countryCodeToFlag,
  InstitutionAutocompleteItem,
  StudentProfile,
} from "@/lib/api-client";
import { UniversityAutocomplete } from "@/components/universities/UniversityAutocomplete";
import { useI18n } from "@/lib/i18n/context";

type EnrollmentItem = NonNullable<StudentProfile["enrollments"]>[number];

interface InstitutionHistoryFormProps {
  enrollments: EnrollmentItem[];
  countries: CountryItem[];
  validationError?: string | null;
  onAdd: (payload: {
    institution_id?: string;
    institution_name_manual: string;
    institution_country: string;
    institution_city?: string;
    enrollment_type: string;
    enrollment_status: string;
    start_date?: string;
    end_date?: string;
    degree_type?: string;
    major?: string;
    is_current_institution: boolean;
  }) => Promise<void>;
  onUpdate: (
    enrollmentId: string,
    payload: Record<string, unknown>
  ) => Promise<void>;
  onDelete: (enrollmentId: string) => Promise<void>;
}

const FALLBACK_COUNTRIES: Array<{ code: string; name: string }> = [
  { code: "HT", name: "Haiti" },
  { code: "US", name: "United States" },
  { code: "CA", name: "Canada" },
  { code: "FR", name: "France" },
  { code: "GB", name: "United Kingdom" },
  { code: "BE", name: "Belgium" },
  { code: "CH", name: "Switzerland" },
  { code: "DE", name: "Germany" },
  { code: "DO", name: "Dominican Republic" },
  { code: "BR", name: "Brazil" },
];

const INSTITUTION_TYPES = [
  { value: "community_college", key: "onb.inst.type_cc", fallback: "Community College / Junior College" },
  { value: "undergraduate", key: "onb.inst.type_uni", fallback: "University / Four-Year College" },
  { value: "technical_college", key: "onb.inst.type_tech", fallback: "Technical / Polytechnic Institute" },
  { value: "university", key: "onb.inst.type_public_uni", fallback: "National / State University" },
] as const;

export function InstitutionHistoryForm({
  enrollments,
  countries,
  validationError,
  onAdd,
  onUpdate,
  onDelete,
}: InstitutionHistoryFormProps) {
  const { t, language } = useI18n();

  const collegeEnrollments = useMemo(
    () => enrollments.filter((e) => e.enrollment_type !== "secondary" && e.enrollment_type !== "high_school"),
    [enrollments]
  );

  const [manualMode, setManualMode] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedCatalogId, setSelectedCatalogId] = useState("");
  const [institutionName, setInstitutionName] = useState("");
  const [institutionCountry, setInstitutionCountry] = useState("US");
  const [institutionCity, setInstitutionCity] = useState("");
  const [enrollmentType, setEnrollmentType] = useState("community_college");
  const [enrollmentStatus, setEnrollmentStatus] = useState("currently_enrolled");
  const [startDate, setStartDate] = useState("2025-09-01");
  const [endDate, setEndDate] = useState("");
  const [degreePursued, setDegreePursued] = useState("Associate of Science (A.S.)");
  const [fieldOfStudy, setFieldOfStudy] = useState("");
  const [isCurrent, setIsCurrent] = useState(true);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const displayCountryName = (code: string, fallback: string) => {
    try {
      return new Intl.DisplayNames([language.tag], { type: "region" }).of(code.toUpperCase()) || fallback;
    } catch {
      return fallback;
    }
  };

  const countryList = useMemo(() => {
    const base =
      countries.length > 0
        ? countries.map((c) => ({ code: c.code, name: c.name }))
        : FALLBACK_COUNTRIES;
    const ht = base.find((c) => c.code === "HT") || { code: "HT", name: "Haiti" };
    const others = base
      .filter((c) => c.code !== "HT")
      .sort((a, b) =>
        displayCountryName(a.code, a.name).localeCompare(displayCountryName(b.code, b.name))
      );
    return [ht, ...others];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [countries, language.tag]);

  const resetForm = () => {
    setEditingId(null);
    setSelectedCatalogId("");
    setInstitutionName("");
    setInstitutionCity("");
    setEnrollmentType("community_college");
    setEnrollmentStatus("currently_enrolled");
    setStartDate("2025-09-01");
    setEndDate("");
    setDegreePursued("Associate of Science (A.S.)");
    setFieldOfStudy("");
    setIsCurrent(true);
    setFormError(null);
  };

  const startEditing = (item: EnrollmentItem) => {
    setEditingId(item.id);
    setManualMode(!item.institution_id);
    setSelectedCatalogId(item.institution_id || "");
    setInstitutionName(item.institution_name_manual || "");
    setInstitutionCountry(item.institution_country || "US");
    setInstitutionCity(item.institution_city || "");
    setEnrollmentType(item.enrollment_type || "community_college");
    setEnrollmentStatus(item.enrollment_status || (item.is_current_institution ? "currently_enrolled" : "previously_attended"));
    setStartDate(item.start_date || "");
    setEndDate(item.end_date || "");
    setDegreePursued(item.degree_type || "");
    setFieldOfStudy(item.major || "");
    setIsCurrent(Boolean(item.is_current_institution));
    setFormError(null);
  };

  const handleSelectCatalogInstitution = (id: string, item?: InstitutionAutocompleteItem) => {
    setSelectedCatalogId(id);
    if (item) {
      setInstitutionName(item.official_name);
      if (item.country_code) setInstitutionCountry(item.country_code);
      if (item.city) setInstitutionCity(item.city);
      if (item.institution_type?.toLowerCase().includes("community")) {
        setEnrollmentType("community_college");
      } else {
        setEnrollmentType("undergraduate");
      }
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (!institutionName.trim()) {
      setFormError(
        t("onb.inst.err_name_req", "Please select an institution from the catalog or enter its official name.")
      );
      return;
    }
    if (!institutionCountry || institutionCountry.length !== 2) {
      setFormError(t("onb.inst.err_country_req", "Please select the institution country."));
      return;
    }

    setBusy(true);
    try {
      const payload = {
        institution_id: !manualMode && selectedCatalogId ? selectedCatalogId : undefined,
        institution_name_manual: institutionName.trim(),
        institution_country: institutionCountry,
        institution_city: institutionCity.trim() || undefined,
        enrollment_type: enrollmentType,
        enrollment_status: enrollmentStatus,
        start_date: startDate || undefined,
        end_date: !isCurrent && endDate ? endDate : undefined,
        degree_type: degreePursued.trim() || undefined,
        major: fieldOfStudy.trim() || undefined,
        is_current_institution: isCurrent,
      };
      if (editingId) {
        await onUpdate(editingId, {
          ...payload,
          institution_id: !manualMode && selectedCatalogId ? selectedCatalogId : null,
        });
      } else {
        await onAdd(payload);
      }
      resetForm();
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not save institution record.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6" data-testid="transfer-institutions-form">
      {validationError && (
        <div
          role="alert"
          data-testid="institutions-step-error"
          className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs font-medium text-amber-950"
        >
          {t(validationError, "Please add at least one current or previous college or university.")}
        </div>
      )}

      {/* Existing Recorded Institutions */}
      {collegeEnrollments.length > 0 && (
        <div className="space-y-3" data-testid="recorded-institutions-list">
          <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-500">
            {t("onb.inst.recorded_heading", "Your College & University History")} ({collegeEnrollments.length})
          </h3>
          {collegeEnrollments.map((item) => {
            const isVerifiedCatalog = Boolean(item.institution_id);
            return (
              <div
                key={item.id}
                data-testid={`enrollment-card-${item.id}`}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border border-zinc-200 bg-zinc-50/70 p-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-extrabold text-zinc-950">
                      {item.institution_country ? `${countryCodeToFlag(item.institution_country)} ` : ""}
                      {item.institution_name_manual || "Institution"}
                    </span>
                    {isVerifiedCatalog ? (
                      <span
                        data-testid="enrollment-verified-catalog-badge"
                        className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800"
                      >
                        <ShieldCheck className="h-3 w-3 text-emerald-600" />
                        {t("onb.inst.verified_catalog", "Verified Catalog Institution")}
                      </span>
                    ) : (
                      <span
                        data-testid="enrollment-unverified-manual-badge"
                        className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-bold text-amber-900"
                      >
                        <AlertTriangle className="h-3 w-3 text-amber-600" />
                        {t("onb.inst.manual_unverified", "Manual Entry — Unverified Institution")}
                      </span>
                    )}
                    {item.is_current_institution && (
                      <span className="rounded-full bg-sky-100 px-2 py-0.5 text-[10px] font-bold text-sky-900">
                        {t("onb.inst.current_badge", "Current")}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-zinc-600">
                    {[
                      item.institution_city,
                      item.institution_country
                        ? displayCountryName(item.institution_country, item.institution_country)
                        : null,
                      item.degree_type,
                      item.major,
                    ]
                      .filter(Boolean)
                      .join(" • ")}
                  </p>
                  {(item.start_date || item.end_date) && (
                    <p className="text-[11px] text-zinc-500">
                      {item.start_date || "—"} →{" "}
                      {item.is_current_institution
                        ? t("onb.inst.present", "Present")
                        : item.end_date || "—"}
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    data-testid={`edit-enrollment-${item.id}`}
                    onClick={() => startEditing(item)}
                    className="inline-flex items-center gap-1 rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-xs font-bold text-zinc-800 hover:bg-zinc-100"
                  >
                    <Edit2 className="h-3 w-3" />
                    <span>{t("common.edit", "Edit")}</span>
                  </button>
                  <button
                    type="button"
                    data-testid={`delete-enrollment-${item.id}`}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await onDelete(item.id);
                        if (editingId === item.id) resetForm();
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-white px-3 py-1.5 text-xs font-bold text-red-700 hover:bg-red-50"
                  >
                    <Trash2 className="h-3 w-3" />
                    <span>{t("common.remove", "Remove")}</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Add / Edit College Form */}
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-zinc-200 bg-white p-4 sm:p-5 space-y-4"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-sky-700" />
            <h3 className="text-sm font-bold text-zinc-900">
              {editingId
                ? t("onb.inst.edit_title", "Edit College / University Record")
                : t("onb.inst.add_title", "Add Current or Previous College / University")}
            </h3>
          </div>

          <button
            type="button"
            data-testid="toggle-manual-institution-btn"
            onClick={() => {
              setManualMode((prev) => !prev);
              setSelectedCatalogId("");
            }}
            className="text-xs font-bold text-sky-700 hover:underline text-left sm:text-right"
          >
            {manualMode
              ? t("onb.inst.switch_to_catalog", "Search UniGlobe 7,400+ institution catalog instead")
              : t("onb.inst.not_listed_manual", "My institution is not listed — enter manually")}
          </button>
        </div>

        {formError && (
          <div
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800"
          >
            {formError}
          </div>
        )}

        {!manualMode ? (
          <div className="space-y-1.5">
            <label className="block text-xs font-bold text-zinc-800">
              {t("onb.inst.search_catalog_label", "Search Official College / University Catalog")} *
            </label>
            <UniversityAutocomplete
              value={selectedCatalogId}
              onChange={handleSelectCatalogInstitution}
              placeholder={t(
                "onb.inst.search_placeholder",
                "Search e.g. Miami Dade College, Université d'État d'Haïti, McGill..."
              )}
            />
            {selectedCatalogId && (
              <p className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" />
                {t("onb.inst.matched_label", "Matched to catalog")}: {institutionName}
              </p>
            )}
          </div>
        ) : (
          <div className="space-y-1.5">
            <label htmlFor="manual-inst-name" className="block text-xs font-bold text-zinc-800">
              {t("onb.inst.manual_name_label", "Official Institution Name (Manual Entry)")} *
            </label>
            <input
              id="manual-inst-name"
              data-testid="manual-institution-name-input"
              type="text"
              value={institutionName}
              onChange={(e) => setInstitutionName(e.target.value)}
              placeholder="e.g. Institut Supérieur Technique d'Haïti"
              className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
            />
            <p className="text-[11px] text-amber-800">
              {t(
                "onb.inst.manual_notice",
                "Manually entered institutions are saved with an explicit Unverified indicator so admissions records stay transparent."
              )}
            </p>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label htmlFor="inst-country" className="block text-xs font-bold text-zinc-800 mb-1">
              {t("onb.inst.country_label", "Country")} *
            </label>
            <select
              id="inst-country"
              data-testid="inst-country-select"
              value={institutionCountry}
              onChange={(e) => setInstitutionCountry(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2.5 text-sm text-zinc-900"
            >
              {countryList.map((c) => (
                <option key={c.code} value={c.code}>
                  {countryCodeToFlag(c.code)} {displayCountryName(c.code, c.name)} ({c.code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="inst-city" className="block text-xs font-bold text-zinc-800 mb-1">
              {t("onb.inst.city_label", "City")}
            </label>
            <input
              id="inst-city"
              data-testid="inst-city-input"
              type="text"
              value={institutionCity}
              onChange={(e) => setInstitutionCity(e.target.value)}
              placeholder="e.g. Miami / Port-au-Prince / Montréal"
              className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
            />
          </div>

          <div>
            <label htmlFor="inst-type" className="block text-xs font-bold text-zinc-800 mb-1">
              {t("onb.inst.type_label", "Institution Type")} *
            </label>
            <select
              id="inst-type"
              data-testid="inst-type-select"
              value={enrollmentType}
              onChange={(e) => setEnrollmentType(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2.5 text-sm text-zinc-900"
            >
              {INSTITUTION_TYPES.map((it) => (
                <option key={it.value} value={it.value}>
                  {t(it.key, it.fallback)}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="inst-degree" className="block text-xs font-bold text-zinc-800 mb-1">
              {t("onb.inst.degree_pursued", "Degree / Diploma Pursued")}
            </label>
            <input
              id="inst-degree"
              data-testid="inst-degree-input"
              type="text"
              value={degreePursued}
              onChange={(e) => setDegreePursued(e.target.value)}
              placeholder="e.g. Associate of Science, Licence (L1/L2), DEC"
              className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
            />
          </div>

          <div>
            <label htmlFor="inst-major" className="block text-xs font-bold text-zinc-800 mb-1">
              {t("onb.inst.field_of_study", "Major / Field of Study")}
            </label>
            <input
              id="inst-major"
              data-testid="inst-major-input"
              type="text"
              value={fieldOfStudy}
              onChange={(e) => setFieldOfStudy(e.target.value)}
              placeholder="e.g. Computer Science"
              className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
          <div>
            <label htmlFor="inst-status" className="block text-xs font-bold text-zinc-800 mb-1">
              {t("onb.inst.status_label", "Enrollment Status")}
            </label>
            <select
              id="inst-status"
              value={enrollmentStatus}
              onChange={(e) => {
                const val = e.target.value;
                setEnrollmentStatus(val);
                setIsCurrent(val === "currently_enrolled");
              }}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2.5 text-sm text-zinc-900"
            >
              <option value="currently_enrolled">
                {t("onb.inst.status_current", "Currently Enrolled")}
              </option>
              <option value="previously_attended">
                {t("onb.inst.status_previous", "Previously Attended")}
              </option>
              <option value="degree_completed">
                {t("onb.inst.status_completed", "Associate / Diploma Completed")}
              </option>
            </select>
          </div>

          <div>
            <label htmlFor="inst-start" className="block text-xs font-bold text-zinc-800 mb-1">
              {t("onb.inst.start_date", "Start Date")}
            </label>
            <input
              id="inst-start"
              data-testid="inst-start-date-input"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
            />
          </div>

          <div>
            <label htmlFor="inst-end" className="block text-xs font-bold text-zinc-800 mb-1">
              {isCurrent
                ? t("onb.inst.currently_attending", "Currently Attending")
                : t("onb.inst.end_date", "End Date")}
            </label>
            <input
              id="inst-end"
              type="date"
              disabled={isCurrent}
              value={isCurrent ? "" : endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900 disabled:bg-zinc-100"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
          {editingId && (
            <button
              type="button"
              onClick={resetForm}
              className="rounded-xl border border-zinc-200 bg-white px-4 py-2 text-xs font-bold text-zinc-700 hover:bg-zinc-50"
            >
              {t("common.cancel", "Cancel")}
            </button>
          )}
          <button
            type="submit"
            disabled={busy}
            data-testid="save-institution-record-btn"
            className="inline-flex items-center gap-1.5 rounded-xl bg-sky-600 px-4 py-2.5 text-xs font-bold text-white shadow-xs hover:bg-sky-700 disabled:opacity-50"
          >
            {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
            <span>
              {editingId
                ? t("onb.inst.update_btn", "Update Institution")
                : t("onb.inst.add_btn", "Save Institution to Profile")}
            </span>
          </button>
        </div>
      </form>
    </div>
  );
}
