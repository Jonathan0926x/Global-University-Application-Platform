/**
 * Pure URL Query, Country Search, and Composable Country + University Filter Helpers.
 * Kept free of React/Next imports so Node's built-in test runner can unit-test directly.
 */

export interface CatalogCountryLike {
  code: string;
  iso3?: string | null;
  name: string;
  name_local?: string | null;
  region?: string | null;
  aliases?: string[];
  count: number;
}

export interface SelectedInstitutionLike {
  id: string;
  official_name: string;
  country_code: string;
}

const CLIENT_SHORT_CODE_ALIASES: Record<string, string> = {
  UK: "GB",
  GBR: "GB",
  USA: "US",
  FRA: "FR",
  CAN: "CA",
  HTI: "HT",
  DEU: "DE",
  CHE: "CH",
  BEL: "BE",
  LUX: "LU",
  MCO: "MC",
  NLD: "NL",
  SWE: "SE",
  DNK: "DK",
  AUT: "AT",
  FIN: "FI",
  NOR: "NO",
  ITA: "IT",
  ESP: "ES",
  PRT: "PT",
  IRL: "IE",
  POL: "PL",
  AUS: "AU",
  IND: "IN",
  CHN: "CN",
  HKG: "HK",
  TWN: "TW",
  JPN: "JP",
  KOR: "KR",
  SGP: "SG",
  MYS: "MY",
  THA: "TH",
  IDN: "ID",
  UAE: "AE",
  ARE: "AE",
  SAU: "SA",
  QAT: "QA",
  ISR: "IL",
  ZAF: "ZA",
  MAR: "MA",
  EGY: "EG",
  NGA: "NG",
  GHA: "GH",
  TUN: "TN",
  UGA: "UG",
  MWI: "MW",
  ETH: "ET",
  BRA: "BR",
  MEX: "MX",
};

export function normalizeAscii(value?: string | null): string {
  if (!value) return "";
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/['’`\-_.,()/]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function normalizeCountryTokenClient(token: string): string {
  const clean = token.trim().toUpperCase().replace(/\./g, "");
  if (!clean) return "";
  if (CLIENT_SHORT_CODE_ALIASES[clean]) return CLIENT_SHORT_CODE_ALIASES[clean];
  return clean;
}

export function matchesCatalogCountryQuery(
  country: CatalogCountryLike,
  rawQuery: string,
  localizedDisplayName?: string
): boolean {
  const trimmed = (rawQuery || "").trim();
  if (!trimmed) return true;

  const codeUpper = (country.code || "").trim().toUpperCase();
  const iso3Upper = (country.iso3 || "").trim().toUpperCase();
  const mappedCode = normalizeCountryTokenClient(trimmed);
  if (mappedCode === codeUpper || (iso3Upper && trimmed.toUpperCase() === iso3Upper)) {
    return true;
  }

  const qNorm = normalizeAscii(trimmed);
  if (!qNorm) return true;

  const haystacks = [
    codeUpper.toLowerCase(),
    iso3Upper.toLowerCase(),
    normalizeAscii(country.name),
    normalizeAscii(country.name_local),
    normalizeAscii(localizedDisplayName),
    ...(country.aliases || []).map((a) => normalizeAscii(a)),
  ].filter(Boolean);

  return haystacks.some((h) => h.includes(qNorm));
}

export function detectCountryUniversityConflict(
  selectedCountries: string[],
  selectedInstitutions: SelectedInstitutionLike[],
  formatCountry?: (code: string) => string
): {
  conflict: boolean;
  conflictingInstitutions: SelectedInstitutionLike[];
  message: string | null;
} {
  const cleanCountries = Array.from(
    new Set(
      (selectedCountries || [])
        .map((c) => normalizeCountryTokenClient(c))
        .filter((c) => c.length === 2)
    )
  );
  if (cleanCountries.length === 0 || !selectedInstitutions || selectedInstitutions.length === 0) {
    return { conflict: false, conflictingInstitutions: [], message: null };
  }

  const countrySet = new Set(cleanCountries);
  const conflicting = selectedInstitutions.filter(
    (inst) => !countrySet.has((inst.country_code || "").trim().toUpperCase())
  );
  if (conflicting.length === 0) {
    return { conflict: false, conflictingInstitutions: [], message: null };
  }

  const renderCountry = (code: string) =>
    formatCountry ? `${formatCountry(code)} (${code})` : code;

  const allConflict = conflicting.length === selectedInstitutions.length;
  if (!allConflict) {
    // At least one selected institution satisfies the country filter; still report partial mismatch note if desired,
    // or only flag total conflict when zero institutions match.
    const names = conflicting
      .map((i) => `${i.official_name} (${(i.country_code || "").trim().toUpperCase()})`)
      .join(", ");
    const countriesLabel = cleanCountries.map(renderCountry).join(", ");
    return {
      conflict: false,
      conflictingInstitutions: conflicting,
      message: `Note: ${names} is outside the selected Country filter (${countriesLabel}) and is excluded from results.`,
    };
  }

  const names = conflicting
    .map((i) => `${i.official_name} (${renderCountry((i.country_code || "").trim().toUpperCase())})`)
    .join(", ");
  const countriesLabel = cleanCountries.map(renderCountry).join(", ");
  return {
    conflict: true,
    conflictingInstitutions: conflicting,
    message: `Filter conflict: ${names} does not belong to the selected Country filter (${countriesLabel}). Showing 0 matching institutions.`,
  };
}

export function splitCsvUnique(raw?: string | null): string[] {
  if (!raw) return [];
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of raw.split(",")) {
    const clean = part.trim();
    if (clean && !seen.has(clean)) {
      seen.add(clean);
      out.push(clean);
    }
  }
  return out;
}

export function parseFilterQueryParams(searchParams: {
  get(key: string): string | null;
}): {
  q: string;
  countryCodes: string[];
  institutionIds: string[];
  page: number;
  pageSize: number;
  sort: string;
} {
  const q = searchParams.get("q") || "";
  const rawCountry = searchParams.get("country_codes") || searchParams.get("country") || "";
  const countryCodes = Array.from(
    new Set(
      splitCsvUnique(rawCountry)
        .map((c) => normalizeCountryTokenClient(c))
        .filter(Boolean)
    )
  );
  const rawInst =
    searchParams.get("institution_ids") ||
    searchParams.get("institution_id") ||
    searchParams.get("institution") ||
    "";
  const institutionIds = splitCsvUnique(rawInst);
  const rawPage = Number(searchParams.get("page"));
  const page = Number.isFinite(rawPage) && rawPage >= 1 ? Math.floor(rawPage) : 1;
  const rawSize = Number(searchParams.get("page_size") || searchParams.get("limit"));
  const pageSize = Number.isFinite(rawSize) && rawSize >= 1 ? Math.floor(rawSize) : 24;
  const sort = searchParams.get("sort") || "relevance";

  return { q, countryCodes, institutionIds, page, pageSize, sort };
}

export function serializeFilterQueryParams(input: {
  q?: string;
  countryCodes?: string[];
  institutionIds?: string[];
  page?: number;
  pageSize?: number;
  defaultPageSize?: number;
  sort?: string;
  extra?: Record<string, string | undefined | null>;
}): string {
  const qs = new URLSearchParams();
  if (input.q && input.q.trim()) {
    qs.set("q", input.q.trim());
  }
  const cleanCountries = (input.countryCodes || []).map((c) => c.trim().toUpperCase()).filter(Boolean);
  if (cleanCountries.length > 0) {
    qs.set("country_codes", cleanCountries.join(","));
  }
  const cleanInsts = (input.institutionIds || []).map((id) => id.trim()).filter(Boolean);
  if (cleanInsts.length > 0) {
    qs.set("institution_ids", cleanInsts.join(","));
  }
  if (input.extra) {
    for (const [k, v] of Object.entries(input.extra)) {
      if (v !== undefined && v !== null && v !== "") {
        qs.set(k, v);
      }
    }
  }
  if (input.sort && input.sort !== "relevance") {
    qs.set("sort", input.sort);
  }
  if (input.page && input.page > 1) {
    qs.set("page", String(input.page));
  }
  const defSize = input.defaultPageSize ?? 24;
  if (input.pageSize && input.pageSize !== defSize) {
    qs.set("page_size", String(input.pageSize));
  }
  return qs.toString();
}
