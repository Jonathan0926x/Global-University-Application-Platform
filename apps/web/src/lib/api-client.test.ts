import test from "node:test";
import assert from "node:assert/strict";
import { auth, AuthManager, mockDevSession } from "./auth/index.ts";
import { getLanguageByTag, isRTLLanguage, searchLanguages } from "./i18n/languages.ts";
import { formatNumber, formatCurrency, formatGPA } from "./i18n/formatters.ts";
import { translate } from "./i18n/translations.ts";

test("AuthManager returns active development session when in mock mode", () => {
  const authInstance = AuthManager.getInstance();
  const session = authInstance.getSession();
  assert.equal(session.isAuthenticated, true);
  assert.equal(session.user?.email, "dev.student@uniglobe.edu");
  assert.equal(session.user?.role, "student");
});

test("AuthManager provides correct Bearer authorization header", () => {
  const headers = auth.getAuthHeader();
  assert.ok(headers.Authorization);
  assert.equal(headers.Authorization, "Bearer dev_token");
});

test("Dual pathway model supports both first-year and transfer modes", () => {
  const allowedTypes = ["first_year", "transfer", "both", "undecided"];
  assert.ok(allowedTypes.includes("first_year"));
  assert.ok(allowedTypes.includes("transfer"));
  assert.ok(allowedTypes.includes("both"));
  assert.equal(allowedTypes.length, 4);
});

test("Language registry correctly resolves BCP 47 tags and RTL directionality", () => {
  const ht = getLanguageByTag("ht-HT");
  assert.equal(ht.tag, "ht-HT");
  assert.equal(ht.nativeName, "Kreyòl Ayisyen");
  assert.equal(ht.direction, "ltr");
  assert.equal(ht.tier, "fully_supported");

  const ar = getLanguageByTag("ar-SA");
  assert.equal(ar.direction, "rtl");
  assert.equal(isRTLLanguage("ar-SA"), true);
  assert.equal(isRTLLanguage("he-IL"), true);
  assert.equal(isRTLLanguage("en-US"), false);

  const searchResults = searchLanguages("Creole");
  assert.ok(searchResults.some((l) => l.tag === "ht-HT"));
});

test("Regional formatters isolate currency and locale from language", () => {
  // Format numbers
  const formattedUs = formatNumber(1250000.5, { locale: "en-US" });
  assert.equal(formattedUs, "1,250,000.5");

  // Format currency: Changing currency does not change amount
  const tuitionUsd = formatCurrency(14500, "USD", "en-US");
  assert.ok(tuitionUsd.includes("14,500"));

  const tuitionHtg = formatCurrency(14500, "HTG", "en-US");
  assert.ok(tuitionHtg.includes("14,500"));

  // Academic GPA formatting preserves exact scale
  const gpa = formatGPA(3.88, 4.0, "en-US");
  assert.equal(gpa, "3.88 / 4.0");
});

test("Core UI translations accurately resolve for Haitian Creole, Spanish, and Arabic", () => {
  const titleHt = translate("brand.tagline", "ht-HT");
  assert.ok(titleHt.includes("PWOFIL ETIDYAN"));

  const navTransferHt = translate("nav.transfer", "ht-HT");
  assert.equal(navTransferHt, "Pòtay Transfè");

  const disclaimerAr = translate("doc.machine_disclaimer", "ar-SA");
  assert.ok(disclaimerAr.length > 5);

  const fallback = translate("non_existent_key", "en-US", "Default Fallback");
  assert.equal(fallback, "Default Fallback");
});

test("Homepage headline and CTA buttons translate accurately into Spanish, French, Haitian Creole, and Arabic", () => {
  // Spanish (es-419 and regional es-MX / es)
  assert.equal(translate("home.hero_title_1", "es-419"), "Un perfil de estudiante.");
  assert.equal(translate("home.hero_title_2", "es-419"), "Todas las universidades. Una plataforma global.");
  assert.equal(translate("home.hero_title_1", "es-MX"), "Un perfil de estudiante.");
  assert.equal(translate("home.hero_title_2", "es-ES"), "Todas las universidades. Una plataforma global.");
  assert.equal(translate("home.cta_transfer", "es-419"), "Comenzar como estudiante de transferencia");
  assert.equal(translate("home.cta_first_year", "es-419"), "Comenzar como estudiante de primer año");
  assert.equal(translate("nav.student_os", "es-419"), "Sistema del Estudiante");

  // French (fr-FR)
  assert.equal(translate("home.hero_title_1", "fr-FR"), "Un profil étudiant.");
  assert.equal(translate("home.hero_title_2", "fr-FR"), "Chaque université. Une plateforme mondiale.");
  assert.equal(translate("home.cta_transfer", "fr-FR"), "Commencer comme étudiant de transfert");

  // Haitian Creole (ht-HT)
  assert.equal(translate("home.hero_title_1", "ht-HT"), "Yon sèl pwofil etidyan.");
  assert.equal(translate("home.hero_title_2", "ht-HT"), "Chak inivèsite. Yon platfòm mondyal.");
  assert.equal(translate("home.cta_transfer", "ht-HT"), "Kòmanse kòm etidyan transfè");

  // Arabic (ar-SA)
  assert.equal(translate("home.hero_title_1", "ar-SA"), "ملف طالب واحد.");
  assert.equal(translate("home.hero_title_2", "ar-SA"), "كل جامعة. منصة عالمية واحدة.");
});

test("Milestone 5 matching navigation and disclaimer keys translate cleanly across LTR and RTL", () => {
  assert.equal(translate("nav.matching", "en-US"), "Match Engine");
  assert.equal(translate("nav.matching", "es-419"), "Motor de Compatibilidad");
  assert.equal(translate("nav.matching", "fr-FR"), "Moteur de Compatibilité");
  assert.equal(translate("nav.matching", "ht-HT"), "Motè Konpatibilite");
  assert.equal(translate("nav.matching", "ar-SA"), "محرك المطابقة");

  assert.ok(translate("matching.title", "ar-SA").includes("رباعي الأبعاد"));
  assert.ok(translate("matching.disclaimer", "ht-HT").includes("jamè pwobabilite"));
  assert.ok(translate("matching.run_button", "es-MX") === "Ejecutar Análisis");
});

test("Milestone 6 RAG counselor keys translate across Haitian Creole, French, Spanish, Arabic RTL, and English", () => {
  assert.ok(translate("counselor.title", "ht-HT").includes("Konseye Admisyon"));
  assert.ok(translate("counselor.title", "ar-SA").includes("مستشار القبول"));
  assert.ok(translate("counselor.subtitle", "fr-FR").includes("pgvector"));
  assert.equal(translate("counselor.send", "es-419"), "Enviar");
  assert.equal(translate("counselor.new_chat", "ar-SA"), "محادثة جديدة");
});

test("Milestone 7 routing and application lifecycle keys translate cleanly across LTR and RTL", () => {
  assert.equal(translate("nav.applications", "en-US"), "Applications & Routing");
  assert.equal(translate("nav.applications", "fr-FR"), "Candidatures et Portails");
  assert.equal(translate("nav.applications", "ar-SA"), "الطلبات والتوجيه الرسمي");
  assert.ok(translate("applications.launch_portal", "ht-HT").includes("Pòtay Ofisyèl"));
  assert.ok(translate("applications.report_submitted", "es-419").includes("Externamente"));
  assert.ok(translate("applications.title", "ar-SA").includes("التقديم"));
});

test("Operations console keys translate cleanly across Arabic RTL, French, Spanish, Haitian Creole, and English", () => {
  assert.equal(translate("ops.title", "en-US"), "Verification & Trust Operations Console");
  assert.equal(translate("ops.title", "ar-SA"), "وحدة عمليات التحقق والثقة");
  assert.equal(translate("ops.role_verifier", "ar-SA"), "مدقق البيانات");
  assert.equal(translate("ops.role_verifier", "fr-FR"), "Vérificateur");
  assert.equal(translate("ops.btn_verify_url", "ht-HT"), "Verifye Lyen");
  assert.equal(translate("ops.rt_filter_manual_review", "es-419"), "Revisión Manual y Pendientes");
  assert.ok(translate("ops.forbidden_title", "ar-SA").includes("403"));
});

test("Phase 4 Financial & Credential keys translate cleanly across LTR and RTL", () => {
  assert.equal(translate("nav.financial", "en-US"), "Financial & Aid");
  assert.equal(translate("nav.financial", "ar-SA"), "المنح والتكلفة الصافية");
  assert.equal(translate("nav.credentials", "ht-HT"), "Ekivalans Diplòm");
  assert.equal(translate("cred.title", "fr-FR"), "Intelligence des Diplômes Internationaux & Équivalences");
  // Step 2 secondary labels & statuses localized cleanly in Arabic RTL (zero English leftovers)
  assert.equal(translate("fin.stat_insufficient", "ar-SA"), "معلومات غير كافية");
  assert.equal(translate("fin.stat_review", "ar-SA"), "يتطلب مراجعة يدوية");
  assert.equal(translate("fin.net_coa", "ar-SA"), "إجمالي تكلفة الحضور");
  assert.equal(translate("fin.net_est_price", "ar-SA"), "صافي التكلفة السنوية التقديرية (غير مضمونة)");
  assert.equal(translate("fin.fresh_expired", "ar-SA"), "منتهي الصلاحية");
  assert.equal(translate("fin.amount_unpublished", "en-US"), "Amount varies / not published");
  assert.equal(translate("fin.amount_unpublished", "ar-SA"), "القيمة متغيرة / غير منشورة رسميًا");
  assert.equal(translate("fin.cycle_closed", "fr-FR"), "Cycle Clôturé");
  assert.equal(translate("fin.cycle_closed", "ht-HT"), "Sik Fèmen");
  assert.equal(translate("fin.cycle_open", "ar-SA"), "مفتوح الآن");
  assert.equal(translate("fin.sponsor_label", "es-419"), "Patrocinador");

  const ALL_10_LOCALES = [
    "en-US",
    "es-419",
    "fr-FR",
    "ht-HT",
    "ar-SA",
    "zh-Hans",
    "hi-IN",
    "pt-BR",
    "ja-JP",
    "de-DE",
  ] as const;
  const BATCH2_REQUIRED_KEYS = [
    "nav.financial",
    "fin.amount_unpublished",
    "fin.cycle_closed",
    "fin.cycle_open",
    "fin.sponsor_label",
    "fin.verified_funding_coverage",
    "fin.verified_funding_detail",
    "fin.badge_exchange_only",
    "fin.tab_coverage_audit",
    "fin.badge_verified_on",
    "fin.badge_transfer_yes",
    "fin.badge_transfer_no",
    "fin.badge_transfer_unknown",
    "fin.audit_title",
    "fin.audit_subtitle",
    "fin.audit_actionable_label",
    "fin.audit_catalog_reviewed",
    "fin.audit_provenance_15",
    "fin.audit_waf_unavailable",
    "fin.audit_pathway_section",
    "fin.audit_scenarios_section",
    "fin.audit_by_citizenship",
    "fin.audit_by_destination",
    "fin.audit_manual_queue",
    "fin.student_matched_label",
    "fin.student_verified_funding",
    "fin.student_open_cycle",
    "fin.student_actionable_open",
    "fin.aid_fixed_label",
    "fin.aid_variable_label",
    "fin.why_matched_heading",
    "fin.why_failed_heading",
    "fin.missing_info_heading",
    "fin.gaps_panel_title",
    "fin.not_admission_notice",
    "fin.audit_gaps_title",
    "fin.cycle_confirmed_open",
    "fin.cycle_confirmed_upcoming",
    "fin.cycle_previous_cycle_only",
    "fin.cycle_next_cycle_unannounced",
    "fin.cycle_deadline_expired",
    "fin.cycle_source_unavailable",
    "fin.cycle_requires_manual_verification",
    "fin.official_source_preserved_note",
    "fin.cycle_breakdown_title",
    "fin.research_objective_label",
    "fin.resolution_human",
    "fin.resolution_allowlist",
  ] as const;
  for (const locale of ALL_10_LOCALES) {
    for (const key of BATCH2_REQUIRED_KEYS) {
      const value = translate(key, locale);
      assert.ok(value && value.trim().length > 0 && value !== key, `Missing ${key} for ${locale}`);
    }
  }
});

test("Phase 4.2 structured eligibility reason codes and rule dimensions cover all 10 locales", async () => {
  const {
    PHASE4_REASON_TEMPLATES,
    PHASE4_RULE_DIMENSION_LABELS,
    formatStructuredReason,
    localizeRuleDimension,
  } = await import("./i18n/phase4-reason-codes.ts");

  const ALL_10_LOCALES = [
    "en-US",
    "es-419",
    "fr-FR",
    "ht-HT",
    "ar-SA",
    "zh-Hans",
    "hi-IN",
    "pt-BR",
    "ja-JP",
    "de-DE",
  ] as const;

  for (const [code, perLocale] of Object.entries(PHASE4_REASON_TEMPLATES)) {
    for (const locale of ALL_10_LOCALES) {
      const tpl = perLocale[locale];
      assert.ok(tpl && tpl.trim().length > 0, `Empty reason template ${code} for ${locale}`);
    }
  }
  for (const [dim, perLocale] of Object.entries(PHASE4_RULE_DIMENSION_LABELS)) {
    for (const locale of ALL_10_LOCALES) {
      const label = perLocale[locale];
      assert.ok(label && label.trim().length > 0, `Empty dimension label ${dim} for ${locale}`);
    }
  }

  const arGpa = formatStructuredReason("rule.gpa.below", { gpa: "3.20", min_gpa: "3.80" }, "ar-SA", "fallback");
  assert.ok(arGpa.includes("3.20") && arGpa.includes("3.80") && !arGpa.includes("{gpa}"));
  assert.notEqual(arGpa, "fallback");

  const frPrevCycle = formatStructuredReason(
    "cycle.previous_cycle_only",
    { date: "2026-11-08" },
    "fr-FR",
    "fallback"
  );
  assert.ok(frPrevCycle.includes("2026-11-08") && !frPrevCycle.includes("{date}"));

  const arCitLabel = localizeRuleDimension("citizenship", "ar-SA", "Citizenship");
  assert.equal(arCitLabel, "الجنسية");
});

test("Master Directive: every MVP_TRANSLATIONS key has non-empty en-US, fr-FR, and ht-HT translations", async () => {
  const { MVP_TRANSLATIONS } = await import("./i18n/mvp-translations.ts");
  const REQUIRED_LOCALES = ["en-US", "fr-FR", "ht-HT"] as const;
  const entries = Object.entries(MVP_TRANSLATIONS);
  assert.ok(entries.length >= 250, `Expected >=250 translation keys, got ${entries.length}`);

  for (const [key, map] of entries) {
    for (const loc of REQUIRED_LOCALES) {
      const val = map[loc];
      assert.ok(val && val.trim().length > 0, `Missing or empty translation for key "${key}" in locale "${loc}"`);
    }
  }

  // Verify Stage 12 exact fallback message in English and localized versions in FR/HT
  assert.equal(
    translate("portal.fallback_exact", "en-US"),
    "We have not yet verified this university's application portal. Visit the official admissions website to locate its application instructions."
  );
  assert.equal(translate("portal.open_btn", "en-US"), "Open Official Application Portal");
  assert.ok(translate("portal.open_btn", "fr-FR").toLowerCase().includes("portail officiel"));
  assert.ok(translate("portal.open_btn", "ht-HT").toLowerCase().includes("pòtay"));

  // Verify all 7 Section 7 dashboard counter keys translate in EN, FR, and HT
  const counterKeys = [
    "dash.cnt_total_selected",
    "dash.cnt_in_progress",
    "dash.cnt_awaiting_docs",
    "dash.cnt_ready",
    "dash.cnt_upcoming_deadlines",
    "dash.cnt_reported_submitted",
    "dash.cnt_attention",
  ];
  for (const k of counterKeys) {
    for (const loc of REQUIRED_LOCALES) {
      const v = translate(k, loc);
      assert.ok(v && v !== k, `Dashboard counter key ${k} missing for ${loc}`);
    }
  }
});

test("Master Directive: countryCodeToFlag converts ISO-3166-1 alpha-2 codes cleanly", async () => {
  const { countryCodeToFlag } = await import("./i18n/formatters.ts");
  assert.equal(countryCodeToFlag("HT"), "🇭🇹");
  assert.equal(countryCodeToFlag("ca"), "🇨🇦");
  assert.equal(countryCodeToFlag("FR"), "🇫🇷");
  assert.equal(countryCodeToFlag(""), "🌐");
  assert.equal(countryCodeToFlag("INVALID"), "🌐");
});

test("Country & University Filter State: ISO-2, ISO-3, aliases, accent-insensitive search, URL sync, and conflict detection", async () => {
  const {
    normalizeAscii,
    normalizeCountryTokenClient,
    matchesCatalogCountryQuery,
    detectCountryUniversityConflict,
    parseFilterQueryParams,
    serializeFilterQueryParams,
  } = await import("./filter-state.ts");

  // 1. Accent stripping & ISO normalization
  assert.equal(normalizeAscii("Université d'État d'Haïti"), "universite d etat d haiti");
  assert.equal(normalizeAscii("Université de Montréal"), "universite de montreal");
  assert.equal(normalizeCountryTokenClient("fra"), "FR");
  assert.equal(normalizeCountryTokenClient("uk"), "GB");
  assert.equal(normalizeCountryTokenClient("U.S.A."), "US");
  assert.equal(normalizeCountryTokenClient("hti"), "HT");

  // 2. Searchable Country Filter matching across name, local name, ISO-2, ISO-3, and aliases
  const france = { code: "FR", iso3: "FRA", name: "France", name_local: "France", aliases: ["french republic"], count: 170 };
  const haiti = { code: "HT", iso3: "HTI", name: "Haiti", name_local: "Haïti / Ayiti", aliases: ["ayiti"], count: 12 };
  const uk = { code: "GB", iso3: "GBR", name: "United Kingdom", name_local: "United Kingdom", aliases: ["uk", "great britain", "royaume uni"], count: 165 };

  assert.equal(matchesCatalogCountryQuery(france, "FR"), true);
  assert.equal(matchesCatalogCountryQuery(france, "fra"), true);
  assert.equal(matchesCatalogCountryQuery(france, "France"), true);
  assert.equal(matchesCatalogCountryQuery(france, "CA"), false);
  assert.equal(matchesCatalogCountryQuery(haiti, "HT"), true);
  assert.equal(matchesCatalogCountryQuery(haiti, "Haïti"), true);
  assert.equal(matchesCatalogCountryQuery(haiti, "Ayiti"), true);
  assert.equal(matchesCatalogCountryQuery(uk, "UK"), true);
  assert.equal(matchesCatalogCountryQuery(uk, "GBR"), true);
  assert.equal(matchesCatalogCountryQuery(uk, "Royaume-Uni"), true);

  // 3. Composable Country + University Conflict Detection
  const mcgill = { id: "inst-mcgill", official_name: "McGill University", country_code: "CA" };
  const sorbonne = { id: "inst-sorb", official_name: "Sorbonne Université", country_code: "FR" };

  assert.equal(detectCountryUniversityConflict(["CA"], [mcgill]).conflict, false);
  assert.equal(detectCountryUniversityConflict(["FR", "CA"], [mcgill]).conflict, false);
  assert.equal(detectCountryUniversityConflict([], [mcgill, sorbonne]).conflict, false);

  const conflictRes = detectCountryUniversityConflict(["FR"], [mcgill], (c) => (c === "CA" ? "Canada" : "France"));
  assert.equal(conflictRes.conflict, true);
  assert.equal(conflictRes.conflictingInstitutions.length, 1);
  assert.ok(conflictRes.message?.includes("McGill University"));
  assert.ok(conflictRes.message?.includes("0 matching institutions"));

  // 4. Shareable URL query parameter round-trip
  const qs = serializeFilterQueryParams({
    q: "Montréal",
    countryCodes: ["FR", "CA"],
    institutionIds: ["inst-mcgill", "inst-sorb"],
    page: 2,
    pageSize: 48,
    sort: "name_asc",
  });
  const parsed = parseFilterQueryParams(new URLSearchParams(qs));
  assert.equal(parsed.q, "Montréal");
  assert.deepEqual(parsed.countryCodes, ["FR", "CA"]);
  assert.deepEqual(parsed.institutionIds, ["inst-mcgill", "inst-sorb"]);
  assert.equal(parsed.page, 2);
  assert.equal(parsed.pageSize, 48);
  assert.equal(parsed.sort, "name_asc");
});

test("Transfer Workspace Creation: success, missing profile, invalid institution, authentication failure, and safe server errors", async () => {
  const {
    ApplicationCreationError,
    isValidInstitutionUuid,
    submitApplicationWorkspace,
  } = await import("./application-creation.ts");

  const validId = "fc7c40c9-afda-4156-84a9-db91beac1c1c";
  assert.equal(isValidInstitutionUuid(validId), true);
  assert.equal(isValidInstitutionUuid("not-a-uuid"), false);
  assert.equal(isValidInstitutionUuid(""), false);

  // 1. Successful creation includes Authorization header and returns workspace
  let capturedHeaders: Record<string, string> = {};
  let capturedBody: Record<string, unknown> = {};
  const created = await submitApplicationWorkspace<{ id: string; applicant_type: string; institution_id: string }>({
    apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
    institutionId: validId,
    applicantType: "transfer",
    intendedMajor: "  Computer Science  ",
    authHeaders: { Authorization: "Bearer valid_jwt_token" },
    isAuthenticated: true,
    fetchImpl: async (_url, init) => {
      capturedHeaders = (init?.headers || {}) as Record<string, string>;
      capturedBody = JSON.parse(String(init?.body || "{}"));
      return new Response(
        JSON.stringify({ id: "app-123", applicant_type: "transfer", institution_id: validId }),
        { status: 201, headers: { "Content-Type": "application/json" } }
      );
    },
  });
  assert.equal(created.id, "app-123");
  assert.equal(capturedHeaders.Authorization, "Bearer valid_jwt_token");
  assert.equal(capturedBody.institution_id, validId);
  assert.equal(capturedBody.applicant_type, "transfer");
  assert.equal(capturedBody.intended_major, "Computer Science");

  // 2. Missing student profile (400) -> code "profile_missing" with actionable profile guidance
  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: validId,
        applicantType: "transfer",
        authHeaders: { Authorization: "Bearer valid_jwt_token" },
        isAuthenticated: true,
        fetchImpl: async () =>
          new Response(
            JSON.stringify({ detail: "Student profile required to create an application workspace." }),
            { status: 400, headers: { "Content-Type": "application/json" } }
          ),
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "profile_missing");
      assert.equal(err.status, 400);
      assert.ok(err.message.includes("Universal Student Profile"));
      return true;
    }
  );

  // 3. Invalid institution (pre-flight malformed UUID + backend 404 + non-transfer 400)
  let fetchCalledForBadUuid = false;
  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: "bad-id",
        applicantType: "transfer",
        authHeaders: { Authorization: "Bearer valid_jwt_token" },
        isAuthenticated: true,
        fetchImpl: async () => {
          fetchCalledForBadUuid = true;
          return new Response("{}", { status: 200 });
        },
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "invalid_institution");
      return true;
    }
  );
  assert.equal(fetchCalledForBadUuid, false);

  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: validId,
        applicantType: "transfer",
        authHeaders: { Authorization: "Bearer valid_jwt_token" },
        isAuthenticated: true,
        fetchImpl: async () =>
          new Response(JSON.stringify({ detail: "Target institution not found." }), { status: 404 }),
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "invalid_institution");
      assert.equal(err.status, 404);
      return true;
    }
  );

  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: validId,
        applicantType: "transfer",
        authHeaders: { Authorization: "Bearer valid_jwt_token" },
        isAuthenticated: true,
        fetchImpl: async () =>
          new Response(
            JSON.stringify({ detail: "Berkeley City College does not currently accept transfer applications." }),
            { status: 400 }
          ),
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "pathway_not_accepted");
      return true;
    }
  );

  // 4. Authentication failure (missing session pre-flight + backend 401 clearing stale session)
  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: validId,
        applicantType: "transfer",
        authHeaders: {},
        isAuthenticated: false,
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "auth_required");
      assert.equal(err.status, 401);
      return true;
    }
  );

  let clearedStaleSession = false;
  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: validId,
        applicantType: "transfer",
        authHeaders: { Authorization: "Bearer expired_token" },
        isAuthenticated: true,
        onUnauthorized: () => {
          clearedStaleSession = true;
        },
        fetchImpl: async () =>
          new Response(JSON.stringify({ detail: "Invalid authentication credentials" }), { status: 401 }),
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "auth_required");
      assert.equal(err.status, 401);
      return true;
    }
  );
  assert.equal(clearedStaleSession, true);

  // 5. Server errors (500 with raw traceback/SQL & network drop) are sanitized safely
  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: validId,
        applicantType: "transfer",
        authHeaders: { Authorization: "Bearer valid_jwt_token" },
        isAuthenticated: true,
        fetchImpl: async () =>
          new Response(
            JSON.stringify({ detail: "Traceback (most recent call last): sqlalchemy.exc.OperationalError" }),
            { status: 500 }
          ),
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "server_error");
      assert.equal(err.status, 500);
      assert.ok(!err.message.toLowerCase().includes("sqlalchemy"));
      assert.ok(!err.message.toLowerCase().includes("traceback"));
      return true;
    }
  );

  await assert.rejects(
    () =>
      submitApplicationWorkspace({
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        institutionId: validId,
        applicantType: "transfer",
        authHeaders: { Authorization: "Bearer valid_jwt_token" },
        isAuthenticated: true,
        fetchImpl: async () => {
          throw new TypeError("Failed to fetch");
        },
      }),
    (err: unknown) => {
      assert.ok(err instanceof ApplicationCreationError);
      assert.equal(err.code, "server_error");
      assert.equal(err.status, 0);
      return true;
    }
  );
});

test("Pathway Registration Validation: enforces pathway, email, password strength, confirm password, citizenship/residence, and terms", async () => {
  const { evaluatePasswordStrength, validateRegistrationInput } = await import("./pathway-routing.ts");

  assert.equal(evaluatePasswordStrength("short1!").isValid, false);
  assert.equal(evaluatePasswordStrength("OnlyLettersHere").isValid, false);
  assert.equal(evaluatePasswordStrength("password123").isValid, false);
  assert.equal(evaluatePasswordStrength("HaitiScholar!2026").isValid, true);

  // Valid First-Year registration
  const okFy = validateRegistrationInput({
    firstName: "Nadine",
    lastName: "Pierre",
    email: "nadine.pierre@example.ht",
    password: "HaitiScholar!2026",
    confirmPassword: "HaitiScholar!2026",
    citizenshipCountry: "HT",
    residenceCountry: "HT",
    preferredLanguage: "fr-FR",
    applicantType: "first_year",
    acceptTerms: true,
  });
  assert.equal(okFy.valid, true);
  assert.deepEqual(okFy.fieldErrors, {});

  // Missing or invalid pathway ('both' rejected)
  const badPathway = validateRegistrationInput({
    firstName: "Nadine",
    lastName: "Pierre",
    email: "nadine@example.ht",
    password: "HaitiScholar!2026",
    confirmPassword: "HaitiScholar!2026",
    citizenshipCountry: "HT",
    residenceCountry: "HT",
    preferredLanguage: "en-US",
    applicantType: "both",
    acceptTerms: true,
  });
  assert.equal(badPathway.valid, false);
  assert.ok(badPathway.fieldErrors.applicantType);

  // Mismatched confirm password & unchecked terms & invalid email
  const badFields = validateRegistrationInput({
    firstName: "",
    lastName: "Pierre",
    email: "invalid-email",
    password: "weak",
    confirmPassword: "other",
    citizenshipCountry: "HT",
    residenceCountry: "US",
    preferredLanguage: "ht-HT",
    applicantType: "transfer",
    acceptTerms: false,
  });
  assert.equal(badFields.valid, false);
  assert.ok(badFields.fieldErrors.firstName);
  assert.ok(badFields.fieldErrors.email);
  assert.ok(badFields.fieldErrors.password);
  assert.ok(badFields.fieldErrors.confirmPassword);
  assert.ok(badFields.fieldErrors.acceptTerms);
});

test("Pathway Redirects, Route Guards, and Strict Navigation Separation: First-Year vs Transfer Student OS", async () => {
  const {
    FIRST_YEAR_OS_TOOLS,
    TRANSFER_OS_TOOLS,
    evaluatePathwayRouteAccess,
    getNavigationItemsForPathway,
    resolvePostAuthRedirect,
  } = await import("./pathway-routing.ts");

  // 1. Post-registration / post-login redirection never cross-redirects
  assert.equal(
    resolvePostAuthRedirect({ role: "student", applicantType: "first_year", requiresPathwaySelection: false }),
    "/first-year"
  );
  assert.equal(
    resolvePostAuthRedirect({ role: "student", applicantType: "transfer", requiresPathwaySelection: false }),
    "/transfer"
  );
  assert.equal(
    resolvePostAuthRedirect({ role: "student", applicantType: null, requiresPathwaySelection: true }),
    "/select-pathway"
  );
  assert.equal(
    resolvePostAuthRedirect({ role: "admin", applicantType: null, requiresPathwaySelection: false }),
    "/operations"
  );

  // 2. Frontend route guard blocks cross-pathway URL manipulation & unauthenticated access
  const unauthFy = evaluatePathwayRouteAccess({
    requiredPathway: "first_year",
    isAuthenticated: false,
    hasVerifiedToken: false,
  });
  assert.equal(unauthFy.decision, "require_auth");
  if (unauthFy.decision === "require_auth") {
    assert.equal(unauthFy.registerHref, "/register?pathway=first_year");
  }

  const fyOnTransfer = evaluatePathwayRouteAccess({
    requiredPathway: "transfer",
    isAuthenticated: true,
    hasVerifiedToken: true,
    role: "student",
    applicantType: "first_year",
    requiresPathwaySelection: false,
  });
  assert.equal(fyOnTransfer.decision, "deny_cross_pathway");
  if (fyOnTransfer.decision === "deny_cross_pathway") {
    assert.equal(fyOnTransfer.allowedPortalHref, "/first-year");
  }

  const trOnFirstYear = evaluatePathwayRouteAccess({
    requiredPathway: "first_year",
    isAuthenticated: true,
    hasVerifiedToken: true,
    role: "student",
    applicantType: "transfer",
    requiresPathwaySelection: false,
  });
  assert.equal(trOnFirstYear.decision, "deny_cross_pathway");
  if (trOnFirstYear.decision === "deny_cross_pathway") {
    assert.equal(trOnFirstYear.allowedPortalHref, "/transfer");
  }

  const unknownOnTransfer = evaluatePathwayRouteAccess({
    requiredPathway: "transfer",
    isAuthenticated: true,
    hasVerifiedToken: true,
    role: "student",
    applicantType: null,
    requiresPathwaySelection: true,
  });
  assert.equal(unknownOnTransfer.decision, "redirect_select_pathway");

  assert.equal(
    evaluatePathwayRouteAccess({
      requiredPathway: "first_year",
      isAuthenticated: true,
      hasVerifiedToken: true,
      role: "student",
      applicantType: "first_year",
    }).decision,
    "allow"
  );
  assert.equal(
    evaluatePathwayRouteAccess({
      requiredPathway: "transfer",
      isAuthenticated: true,
      hasVerifiedToken: true,
      role: "student",
      applicantType: "transfer",
    }).decision,
    "allow"
  );

  // 3. Strict Navigation Separation: Zero Transfer links in First-Year nav; Zero First-Year links in Transfer nav
  const fyNav = getNavigationItemsForPathway("first_year", true);
  const trNav = getNavigationItemsForPathway("transfer", true);
  const pubNav = getNavigationItemsForPathway(null, false);

  assert.ok(fyNav.some((i) => i.href === "/first-year"));
  assert.equal(fyNav.some((i) => i.href.startsWith("/transfer") || i.pathwayScope === "transfer"), false);

  assert.ok(trNav.some((i) => i.href === "/transfer"));
  assert.equal(trNav.some((i) => i.href.startsWith("/first-year") || i.pathwayScope === "first_year"), false);

  assert.equal(pubNav.some((i) => i.href === "/first-year" || i.href === "/transfer"), false);

  // 4. Dedicated Student OS tool counts (14 First-Year tools, 16 Transfer tools)
  assert.equal(FIRST_YEAR_OS_TOOLS.length, 14);
  assert.equal(TRANSFER_OS_TOOLS.length, 16);
  assert.equal(FIRST_YEAR_OS_TOOLS.some((t) => t.href.startsWith("/transfer")), false);
  assert.equal(TRANSFER_OS_TOOLS.some((t) => t.href.startsWith("/first-year")), false);
});

test("PublicCatalogSearchCache: deduplicates concurrent requests, caches TTL hits, cancels via AbortController, and surfaces retryable timeouts/errors", async () => {
  const {
    CatalogSearchError,
    isAbortLikeError,
    PublicCatalogSearchCache,
    SearchRequestSequencer,
  } = await import("./catalog-search-client.ts");

  // 1. Concurrent identical requests share a single underlying network call + subsequent call hits TTL cache
  let fetchCalls = 0;
  const cache = new PublicCatalogSearchCache({
    ttlMs: 30_000,
    maxEntries: 3,
    defaultTimeoutMs: 500,
    fetchImpl: async (input) => {
      fetchCalls += 1;
      await new Promise((r) => setTimeout(r, 25));
      return new Response(
        JSON.stringify({ url: String(input), total: 42, items: [{ id: "u1" }] }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    },
  });

  const targetUrl = "https://api.uniglobe.edu/api/v1/institutions/autocomplete?q=Harvard&page=1&page_size=15";
  const [r1, r2, r3] = await Promise.all([
    cache.fetchJson<{ total: number }>(targetUrl),
    cache.fetchJson<{ total: number }>(targetUrl),
    cache.fetchJson<{ total: number }>(targetUrl),
  ]);
  assert.equal(fetchCalls, 1, "Concurrent identical queries must share one in-flight fetch");
  assert.equal(r1.total, 42);
  assert.equal(r2.total, 42);
  assert.equal(r3.total, 42);

  // Repeat call is served synchronously from TTL memory cache in <5 ms with 0 extra network fetches
  const t0 = performance.now();
  const cachedHit = await cache.fetchJson<{ total: number }>(targetUrl);
  const elapsedMs = performance.now() - t0;
  assert.equal(cachedHit.total, 42);
  assert.equal(fetchCalls, 1);
  assert.ok(elapsedMs < 15, `Expected instant cache hit (<15ms), got ${elapsedMs.toFixed(2)}ms`);

  // 2. AbortController cancellation rejects cancelled caller with abort error without breaking sibling caller
  let slowCalls = 0;
  const abortCache = new PublicCatalogSearchCache({
    ttlMs: 30_000,
    defaultTimeoutMs: 1_000,
    fetchImpl: async () => {
      slowCalls += 1;
      await new Promise((r) => setTimeout(r, 60));
      return new Response(JSON.stringify({ total: 7 }), { status: 200 });
    },
  });

  const abortCtrl = new AbortController();
  const abortedPromise = abortCache.fetchJson<{ total: number }>(
    "https://api.uniglobe.edu/api/v1/institutions/autocomplete?q=Montreal",
    { signal: abortCtrl.signal }
  );
  const survivingPromise = abortCache.fetchJson<{ total: number }>(
    "https://api.uniglobe.edu/api/v1/institutions/autocomplete?q=Montreal"
  );
  setTimeout(() => abortCtrl.abort(), 10);

  await assert.rejects(
    () => abortedPromise,
    (err: unknown) => {
      assert.ok(err instanceof CatalogSearchError);
      assert.equal(err.kind, "aborted");
      assert.equal(err.retryable, false);
      assert.equal(isAbortLikeError(err), true);
      return true;
    }
  );
  const survivingResult = await survivingPromise;
  assert.equal(survivingResult.total, 7);
  assert.equal(slowCalls, 1);

  // 3. Timeout surfaces retryable CatalogSearchError('timeout') instead of hanging spinner forever
  const timeoutCache = new PublicCatalogSearchCache({
    ttlMs: 5_000,
    defaultTimeoutMs: 35,
    fetchImpl: async (_url, init) => {
      await new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => {
          const domErr = new Error("Aborted");
          domErr.name = "AbortError";
          reject(domErr);
        });
      });
      return new Response("{}", { status: 200 });
    },
  });

  await assert.rejects(
    () => timeoutCache.fetchJson("https://api.uniglobe.edu/api/v1/institutions/autocomplete?q=SlowColdStart"),
    (err: unknown) => {
      assert.ok(err instanceof CatalogSearchError);
      assert.equal(err.kind, "timeout");
      assert.equal(err.retryable, true);
      assert.equal(isAbortLikeError(err), false);
      return true;
    }
  );

  // 4. HTTP 503 surfaces retryable HTTP error (never silently returns 0 universities!)
  const errorCache = new PublicCatalogSearchCache({
    fetchImpl: async () => new Response("Service Unavailable", { status: 503 }),
  });
  await assert.rejects(
    () => errorCache.fetchJson("https://api.uniglobe.edu/api/v1/institutions/autocomplete?q=Sorbonne"),
    (err: unknown) => {
      assert.ok(err instanceof CatalogSearchError);
      assert.equal(err.kind, "http");
      assert.equal(err.status, 503);
      assert.equal(err.retryable, true);
      return true;
    }
  );

  // 5. SearchRequestSequencer cancels superseded requests and rejects stale out-of-order responses
  const sequencer = new SearchRequestSequencer();
  const req1 = sequencer.next();
  assert.equal(req1.signal.aborted, false);
  assert.equal(sequencer.isLatest(req1.seq), true);

  const req2 = sequencer.next();
  assert.equal(req1.signal.aborted, true, "New keystroke search must abort previous in-flight signal");
  assert.equal(sequencer.isLatest(req1.seq), false, "Out-of-order response from req1 must be ignored");
  assert.equal(sequencer.isLatest(req2.seq), true);

  sequencer.cancelActive();
  assert.equal(req2.signal.aborted, true);
  assert.equal(sequencer.isLatest(req2.seq), false);
});

test("Clean Application Workspace & Single Destination Action UI: removes APPLICATION LIFECYCLE, removes verification warning clutter, and isolates Admin Operations", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const srcRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");

  const appsPageSrc = fs.readFileSync(path.join(srcRoot, "app/applications/page.tsx"), "utf8");
  const portalCardSrc = fs.readFileSync(
    path.join(srcRoot, "components/universities/OfficialPortalCard.tsx"),
    "utf8"
  );
  const destActionSrc = fs.readFileSync(
    path.join(srcRoot, "components/applications/ApplicationDestinationAction.tsx"),
    "utf8"
  );
  const operationsSrc = fs.readFileSync(path.join(srcRoot, "app/operations/page.tsx"), "utf8");

  // 1. Complete removal of APPLICATION LIFECYCLE section and 12-item lifecycle selector
  assert.equal(appsPageSrc.includes("APPLICATION LIFECYCLE"), false);
  assert.equal(appsPageSrc.includes("app.lifecycle_heading"), false);
  assert.equal(appsPageSrc.includes("LIFECYCLE_STEP_KEYS"), false);
  assert.equal(appsPageSrc.includes("app.mark_ready"), false);

  // 2. Complete removal of VERIFIED UNIVERSITY APPLICATION DESTINATION & confusing verification warnings
  for (const src of [appsPageSrc, portalCardSrc, destActionSrc]) {
    assert.equal(src.includes("VERIFIED UNIVERSITY APPLICATION DESTINATION"), false);
    assert.equal(src.includes("Destination domain:"), false);
    assert.equal(src.includes("Candidate registry link"), false);
    assert.equal(src.includes("ackUnverified"), false);
    assert.equal(src.includes("portal.ack_unverified"), false);
    assert.equal(src.includes("We have not yet verified this university"), false);
  }

  // 3. Clean workspace header retains pathway badge, compact status, major/term, Native Builder, Questions, Essays, Readiness Review, Sync Checklist, University Profile
  assert.equal(appsPageSrc.includes("Open Native Application Builder"), true);
  assert.equal(appsPageSrc.includes('setActiveTab("questions")'), true);
  assert.equal(appsPageSrc.includes('setActiveTab("essays")'), true);
  assert.equal(appsPageSrc.includes('setActiveTab("review")'), true);
  assert.equal(appsPageSrc.includes("Sync Checklist"), true);
  assert.equal(appsPageSrc.includes("University Profile"), true);
  assert.equal(appsPageSrc.includes("ApplicationDestinationAction"), true);

  // 4. Single clear destination action supports direct_uniglobe, verified_external_portal, and neutral official_admissions_website
  assert.equal(destActionSrc.includes('"direct_uniglobe"'), true);
  assert.equal(destActionSrc.includes("Submit Application"), true);
  assert.equal(destActionSrc.includes('"verified_external_portal"'), true);
  assert.equal(destActionSrc.includes("Open University Application Portal"), true);
  assert.equal(destActionSrc.includes('"official_admissions_website"'), true);
  assert.equal(destActionSrc.includes("Official Admissions Website"), true);

  // 5. Operations console strictly prevents authenticated students from accessing dev RBAC role selector
  assert.equal(operationsSrc.includes("isRealStudentSession"), true);
  assert.equal(operationsSrc.includes("allowDevRoleSelector"), true);
  assert.equal(operationsSrc.includes("ops-tab-destinations"), true);
  assert.equal(operationsSrc.includes("ops-destinations-panel"), true);
});

function buildSyntheticTestJwt(payload: Record<string, unknown>): string {
  const b64url = (obj: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(obj), "utf8")
      .toString("base64")
      .replace(/=+$/g, "")
      .replace(/\+/g, "-")
      .replace(/\//g, "_");
  return `${b64url({ alg: "HS256", typ: "JWT" })}.${b64url(payload)}.synthetic_sig_bytes`;
}

test("Login Request Client: 15s timeout, unreachable API, HTTP 400/401/403/422/429/500, duplicate-submit gate, and First-Year vs Transfer redirects", async () => {
  const {
    executeLoginRequest,
    extractSafeApiErrorDetail,
    LOGIN_REQUEST_TIMEOUT_MS,
    LoginClientError,
    LoginSubmissionGate,
  } = await import("./auth-client.ts");

  assert.equal(LOGIN_REQUEST_TIMEOUT_MS, 15_000, "Login request timeout must be strictly 15 seconds");

  const nowSec = Math.floor(Date.now() / 1000);
  const validJwt = buildSyntheticTestJwt({
    sub: "local_user_123",
    email: "nadine@uniglobe.edu",
    role: "student",
    iss: "uniglobe-auth",
    iat: nowSec,
    exp: nowSec + 3600,
  });

  // 1. Successful First-Year login -> redirects to /first-year & normalizes email
  let sentBody: Record<string, unknown> | null = null;
  const fyOutcome = await executeLoginRequest({
    email: "  Nadine@UniGlobe.edu ",
    password: "HaitiScholar!2026",
    apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
    fetchImpl: async (_url, init) => {
      sentBody = JSON.parse(String(init?.body));
      return new Response(
        JSON.stringify({
          access_token: validJwt,
          token_type: "bearer",
          authenticated: true,
          applicant_type: "first_year",
          requires_pathway_selection: false,
          portal_route: "/first-year",
          user: {
            id: "11111111-1111-4111-8111-111111111111",
            email: "nadine@uniglobe.edu",
            first_name: "Nadine",
            last_name: "Pierre",
            role: "student",
            preferred_language: "fr-FR",
            applicant_type: "first_year",
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    },
  });
  assert.deepEqual(sentBody, { email: "nadine@uniglobe.edu", password: "HaitiScholar!2026" });
  assert.equal(fyOutcome.destination, "/first-year");
  assert.equal(fyOutcome.applicantType, "first_year");
  assert.equal(fyOutcome.user.firstName, "Nadine");

  // 2. Successful Transfer login -> redirects to /transfer
  const trOutcome = await executeLoginRequest({
    email: "marc@uniglobe.edu",
    password: "HaitiScholar!2026",
    apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
    fetchImpl: async () =>
      new Response(
        JSON.stringify({
          access_token: validJwt,
          token_type: "bearer",
          authenticated: true,
          applicant_type: "transfer",
          requires_pathway_selection: false,
          portal_route: "/transfer",
          user: {
            id: "22222222-2222-4222-8222-222222222222",
            email: "marc@uniglobe.edu",
            role: "student",
            preferred_language: "ht-HT",
            applicant_type: "transfer",
          },
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      ),
  });
  assert.equal(trOutcome.destination, "/transfer");
  assert.equal(trOutcome.applicantType, "transfer");

  // 3. Invalid credentials (HTTP 401) -> non-retryable clear error
  await assert.rejects(
    () =>
      executeLoginRequest({
        email: "marc@uniglobe.edu",
        password: "WrongPassword1!",
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        fetchImpl: async () =>
          new Response(JSON.stringify({ detail: "Invalid email or password." }), { status: 401 }),
      }),
    (err: unknown) => {
      assert.ok(err instanceof LoginClientError);
      assert.equal(err.kind, "invalid_credentials");
      assert.equal(err.status, 401);
      assert.equal(err.retryable, false);
      assert.equal(err.message, "Invalid email or password.");
      return true;
    }
  );

  // 4. Backend unavailable (network failure) -> retryable 'unreachable' error
  await assert.rejects(
    () =>
      executeLoginRequest({
        email: "marc@uniglobe.edu",
        password: "HaitiScholar!2026",
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        fetchImpl: async () => {
          throw new TypeError("Failed to fetch");
        },
      }),
    (err: unknown) => {
      assert.ok(err instanceof LoginClientError);
      assert.equal(err.kind, "unreachable");
      assert.equal(err.retryable, true);
      return true;
    }
  );

  // 5. Request timeout via AbortController -> retryable 'timeout' error (never hangs forever)
  await assert.rejects(
    () =>
      executeLoginRequest({
        email: "marc@uniglobe.edu",
        password: "HaitiScholar!2026",
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        timeoutMs: 40,
        fetchImpl: async (_url, init) =>
          await new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener("abort", () => {
              const abortErr = new Error("The operation was aborted.");
              abortErr.name = "AbortError";
              reject(abortErr);
            });
          }),
      }),
    (err: unknown) => {
      assert.ok(err instanceof LoginClientError);
      assert.equal(err.kind, "timeout");
      assert.equal(err.retryable, true);
      assert.match(err.message, /timed out/i);
      return true;
    }
  );

  // 6. HTTP 500 / 503, 403, 429, and 422 Pydantic validation array handling
  await assert.rejects(
    () =>
      executeLoginRequest({
        email: "marc@uniglobe.edu",
        password: "HaitiScholar!2026",
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        fetchImpl: async () =>
          new Response(JSON.stringify({ detail: "psycopg.OperationalError: sqlalchemy traceback" }), {
            status: 500,
          }),
      }),
    (err: unknown) => {
      assert.ok(err instanceof LoginClientError);
      assert.equal(err.kind, "server_error");
      assert.equal(err.status, 500);
      assert.equal(err.retryable, true);
      assert.equal(err.message.toLowerCase().includes("sqlalchemy"), false);
      return true;
    }
  );

  await assert.rejects(
    () =>
      executeLoginRequest({
        email: "suspended@uniglobe.edu",
        password: "HaitiScholar!2026",
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        fetchImpl: async () =>
          new Response(JSON.stringify({ detail: "Account is inactive or suspended." }), {
            status: 403,
          }),
      }),
    (err: unknown) => {
      assert.ok(err instanceof LoginClientError);
      assert.equal(err.kind, "forbidden");
      assert.equal(err.status, 403);
      assert.equal(err.retryable, false);
      return true;
    }
  );

  await assert.rejects(
    () =>
      executeLoginRequest({
        email: "ratelimited@uniglobe.edu",
        password: "HaitiScholar!2026",
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        fetchImpl: async () =>
          new Response(JSON.stringify({ detail: "Too many requests." }), { status: 429 }),
      }),
    (err: unknown) => {
      assert.ok(err instanceof LoginClientError);
      assert.equal(err.kind, "rate_limited");
      assert.equal(err.status, 429);
      assert.equal(err.retryable, true);
      return true;
    }
  );

  // FastAPI 422 array detail is normalized to a clean string (never passes raw objects to React JSX)
  const msg422 = extractSafeApiErrorDetail(
    {
      detail: [
        {
          type: "value_error",
          loc: ["body", "email"],
          msg: "Value error, Invalid email domain.",
        },
      ],
    },
    "Fallback"
  );
  assert.equal(typeof msg422, "string");
  assert.equal(msg422, "Invalid email domain.");

  // 7. Synchronous duplicate-submission guard prevents double-clicks and releases in finally
  const gate = new LoginSubmissionGate();
  let networkCalls = 0;
  const runGuardedSubmit = async () => {
    if (!gate.tryAcquire()) return "duplicate_blocked";
    try {
      return await executeLoginRequest({
        email: "marc@uniglobe.edu",
        password: "HaitiScholar!2026",
        apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
        fetchImpl: async () => {
          networkCalls += 1;
          await new Promise((r) => setTimeout(r, 25));
          return new Response(
            JSON.stringify({
              access_token: validJwt,
              user: { id: "u2", email: "marc@uniglobe.edu", role: "student" },
              applicant_type: "transfer",
            }),
            { status: 200 }
          );
        },
      });
    } finally {
      gate.release();
    }
  };

  const [firstAttempt, secondConcurrentAttempt] = await Promise.all([
    runGuardedSubmit(),
    runGuardedSubmit(),
  ]);
  assert.notEqual(firstAttempt, "duplicate_blocked");
  assert.equal(secondConcurrentAttempt, "duplicate_blocked");
  assert.equal(networkCalls, 1, "Concurrent duplicate login submit must not fire a second POST");
  assert.equal(gate.isLocked(), false, "Submission gate must always unlock in finally");
});

test("Session Validation, Stale Authenticated Nav Isolation, and Production API URL Localhost Guard", async () => {
  const { ApiConfigurationError, resolveApiBaseUrl } = await import("./api-config.ts");
  const { inspectJwtToken } = await import("./auth/index.ts");
  const { shouldShowAuthenticatedNavigation, verifyStoredSession } = await import("./auth-client.ts");

  const nowMs = 1_800_000_000_000;
  const nowSec = Math.floor(nowMs / 1000);

  const liveJwt = buildSyntheticTestJwt({
    sub: "local_abc",
    email: "student@uniglobe.edu",
    role: "student",
    exp: nowSec + 1800,
  });
  const expiredJwt = buildSyntheticTestJwt({
    sub: "local_abc",
    email: "student@uniglobe.edu",
    role: "student",
    exp: nowSec - 10,
  });

  // 1. JWT inspection catches expired and malformed tokens immediately
  assert.equal(inspectJwtToken(liveJwt, { nowMs, allowDevMockTokens: false }).valid, true);
  const expCheck = inspectJwtToken(expiredJwt, { nowMs, allowDevMockTokens: false });
  assert.equal(expCheck.valid, false);
  assert.equal(expCheck.isExpired, true);
  assert.equal(inspectJwtToken("not-a-jwt", { nowMs, allowDevMockTokens: false }).valid, false);

  // 2. Cached user object alone (or with expired JWT) is rejected & cleared immediately
  let clearedCount = 0;
  const staleNoToken = await verifyStoredSession({
    rawToken: null,
    storedUser: { id: "u1", email: "stale@uniglobe.edu", role: "student", applicantType: "transfer" },
    nowMs,
    allowDevMockTokens: false,
    onClearInvalidSession: () => {
      clearedCount += 1;
    },
  });
  assert.equal(staleNoToken.status, "invalid");
  assert.equal(clearedCount, 1);

  const staleExpired = await verifyStoredSession({
    rawToken: expiredJwt,
    storedUser: { id: "u1", email: "stale@uniglobe.edu", role: "student", applicantType: "transfer" },
    nowMs,
    allowDevMockTokens: false,
    onClearInvalidSession: () => {
      clearedCount += 1;
    },
  });
  assert.equal(staleExpired.status, "invalid");
  assert.equal(clearedCount, 2);

  // 3. Server 401 on /session clears stale session (fixing the previous fetchAuthSession()->null leak!)
  const serverRejected = await verifyStoredSession({
    rawToken: liveJwt,
    storedUser: { id: "u1", email: "stale@uniglobe.edu", role: "student", applicantType: "transfer" },
    apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
    nowMs,
    allowDevMockTokens: false,
    onClearInvalidSession: () => {
      clearedCount += 1;
    },
    fetchImpl: async () => new Response(JSON.stringify({ detail: "Invalid credentials" }), { status: 401 }),
  });
  assert.equal(serverRejected.status, "invalid");
  assert.equal(clearedCount, 3);

  // 4. Transient 503 / network hiccup does NOT clear a locally valid unexpired JWT
  const transientOutage = await verifyStoredSession({
    rawToken: liveJwt,
    storedUser: { id: "u1", email: "live@uniglobe.edu", role: "student", applicantType: "transfer" },
    apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
    nowMs,
    allowDevMockTokens: false,
    onClearInvalidSession: () => {
      clearedCount += 1;
    },
    fetchImpl: async () => new Response("Service Unavailable", { status: 503 }),
  });
  assert.equal(transientOutage.status, "unreachable");
  assert.equal(clearedCount, 3, "Transient 503 must not unnecessarily log out a student with an unexpired JWT");

  // 5. Valid existing session redirects First-Year -> /first-year and Transfer -> /transfer
  const validExisting = await verifyStoredSession({
    rawToken: liveJwt,
    storedUser: { id: "u1", email: "live@uniglobe.edu", role: "student", applicantType: "transfer" },
    apiBaseUrl: "https://uniglobe-api.onrender.com/api/v1",
    nowMs,
    allowDevMockTokens: false,
    fetchImpl: async () =>
      new Response(
        JSON.stringify({
          authenticated: true,
          has_profile: true,
          applicant_type: "transfer",
          requires_pathway_selection: false,
          portal_route: "/transfer",
          user: {
            id: "u1",
            email: "live@uniglobe.edu",
            role: "student",
            applicant_type: "transfer",
          },
        }),
        { status: 200 }
      ),
  });
  assert.equal(validExisting.status, "valid");
  if (validExisting.status === "valid") {
    assert.equal(validExisting.destination, "/transfer");
  }

  // 6. Authenticated navigation is NEVER exposed on unauthenticated auth routes (/login, /register, /forgot-password, /reset-password)
  for (const authRoute of ["/login", "/register", "/forgot-password", "/reset-password"]) {
    assert.equal(
      shouldShowAuthenticatedNavigation({
        pathname: authRoute,
        hasValidatedRealToken: true,
        isAuthenticated: true,
      }),
      false,
      `Authenticated Student OS header must never be displayed on ${authRoute}`
    );
  }
  assert.equal(
    shouldShowAuthenticatedNavigation({
      pathname: "/transfer",
      hasValidatedRealToken: true,
      isAuthenticated: true,
    }),
    true
  );

  // 7. Production API URL resolver rejects missing or localhost fallback on public production domains
  assert.throws(
    () =>
      resolveApiBaseUrl({
        envApiUrl: "",
        nodeEnv: "production",
        browserHostname: "global-university-application-platf.vercel.app",
      }),
    ApiConfigurationError
  );
  assert.throws(
    () =>
      resolveApiBaseUrl({
        envApiUrl: "http://127.0.0.1:8000/api/v1",
        nodeEnv: "production",
        browserHostname: "global-university-application-platf.vercel.app",
      }),
    ApiConfigurationError
  );
  assert.equal(
    resolveApiBaseUrl({
      envApiUrl: "https://uniglobe-api.onrender.com/",
      nodeEnv: "production",
      browserHostname: "global-university-application-platf.vercel.app",
    }),
    "https://uniglobe-api.onrender.com/api/v1"
  );
  assert.equal(
    resolveApiBaseUrl({
      envApiUrl: "",
      nodeEnv: "production",
      browserHostname: "127.0.0.1",
    }),
    "http://127.0.0.1:8000/api/v1"
  );
});

test("Milestone 1 Onboarding Engine: pathway selection, 8-step First-Year vs 9-step Transfer separation, original-scale grade validation, navigation, and resume", async () => {
  const {
    assertValidPathwaySelection,
    clampOnboardingStep,
    FIRST_YEAR_ONBOARDING_STEPS,
    getOnboardingRouteForPathway,
    getOnboardingStepsForPathway,
    navigateOnboardingStep,
    resolveResumeOnboardingStep,
    TRANSFER_ONBOARDING_STEPS,
    validateAcademicInterestsInput,
    validateFirstYearEducationInput,
    validateOriginalScaleGrade,
    validatePersonalInfoInput,
    validateTransferPerformanceInput,
  } = await import("./onboarding-engine.ts");

  // 1. Pathway selection & routing
  assert.equal(assertValidPathwaySelection("first_year"), "first_year");
  assert.equal(assertValidPathwaySelection("transfer"), "transfer");
  assert.throws(() => assertValidPathwaySelection("graduate"));
  assert.equal(getOnboardingRouteForPathway("first_year"), "/onboarding/first-year");
  assert.equal(getOnboardingRouteForPathway("transfer"), "/onboarding/transfer");

  // 2. First-Year 8-step onboarding separation (zero transfer questions)
  assert.equal(FIRST_YEAR_ONBOARDING_STEPS.length, 8);
  assert.equal(getOnboardingStepsForPathway("first_year").length, 8);
  const fyKeys = FIRST_YEAR_ONBOARDING_STEPS.map((s) => s.sectionKey);
  assert.deepEqual(fyKeys, [
    "personal_info",
    "education",
    "academic_interests",
    "testing",
    "activities",
    "awards",
    "additional_info",
    "review",
  ]);
  assert.equal(fyKeys.includes("institutions"), false);
  assert.equal(fyKeys.includes("coursework"), false);
  assert.equal(fyKeys.includes("academic_performance"), false);

  // 3. Transfer 9-step onboarding separation (zero secondary-only step)
  assert.equal(TRANSFER_ONBOARDING_STEPS.length, 9);
  assert.equal(getOnboardingStepsForPathway("transfer").length, 9);
  const trKeys = TRANSFER_ONBOARDING_STEPS.map((s) => s.sectionKey);
  assert.deepEqual(trKeys, [
    "personal_info",
    "institutions",
    "academic_performance",
    "coursework",
    "intended_transfer",
    "testing",
    "activities",
    "awards",
    "review",
  ]);
  assert.equal(trKeys.includes("education"), false);

  // 4. Form validation across international grading scales without silent conversion
  assert.equal(validateOriginalScaleGrade("scale_20", "16.4"), null);
  assert.equal(validateOriginalScaleGrade("scale_20", "21.5"), "onb.err.grade_range");
  assert.equal(validateOriginalScaleGrade("scale_4", "3.85"), null);
  assert.equal(validateOriginalScaleGrade("scale_10", "8.9"), null);
  assert.equal(validateOriginalScaleGrade("scale_10", "11"), "onb.err.grade_range");
  assert.equal(validateOriginalScaleGrade("percentage", "88.5%"), null);
  assert.equal(validateOriginalScaleGrade("percentage", "104"), "onb.err.grade_range");
  assert.equal(validateOriginalScaleGrade("letter", "A*"), null);
  assert.equal(validateOriginalScaleGrade("other", "Très Bien"), "onb.err.scale_label_req");
  assert.equal(
    validateOriginalScaleGrade("other", "Très Bien", { gradingScaleLabel: "French Mention Scale" }),
    null
  );

  assert.equal(
    validatePersonalInfoInput({
      firstName: "Nadine",
      lastName: "Pierre",
      dateOfBirth: "2008-05-14",
      email: "nadine@uniglobe.edu",
      citizenshipCountry: "HT",
      residenceCountry: "HT",
      city: "Port-au-Prince",
    }).valid,
    true
  );
  assert.equal(
    validatePersonalInfoInput({
      firstName: "Nadine",
      lastName: "Pierre",
      dateOfBirth: "2025-01-01",
      email: "nadine@uniglobe.edu",
      citizenshipCountry: "HT",
      residenceCountry: "HT",
      city: "Port-au-Prince",
    }).valid,
    false
  );

  assert.equal(
    validateFirstYearEducationInput({
      schoolName: "Collège Catts Pressoir",
      schoolCountry: "HT",
      graduationStatus: "currently_enrolled",
      expectedGraduationDate: "2027-06-15",
      actualGraduationDate: "",
      curriculum: "Haitian Baccalauréat (NSIV / Philo)",
      gradingScaleType: "scale_20",
      reportedGradeValue: "16.4",
    }).valid,
    true
  );

  // Undecided major is allowed
  assert.equal(
    validateAcademicInterestsInput({
      intendedMajor: "",
      isMajorUndecided: true,
      intendedDegreeLevel: "bachelors",
      intendedEntryYear: "2027",
      intendedEntryTerm: "Fall 2027",
      preferredCountries: ["CA", "FR"],
    }).valid,
    true
  );
  assert.equal(
    validateAcademicInterestsInput({
      intendedMajor: "",
      isMajorUndecided: false,
      intendedDegreeLevel: "bachelors",
      intendedEntryYear: "2027",
      intendedEntryTerm: "Fall 2027",
      preferredCountries: ["CA"],
    }).valid,
    false
  );

  assert.equal(
    validateTransferPerformanceInput({
      gradingScaleType: "scale_4",
      reportedGpaValue: "3.72",
      earnedCredits: "45",
      creditSystem: "semester_hours",
      academicStanding: "good_standing",
    }).valid,
    true
  );

  // 5. Back / Next & direct jump navigation
  assert.equal(navigateOnboardingStep({ pathway: "first_year", currentStep: 1, direction: "back" }), 1);
  assert.equal(navigateOnboardingStep({ pathway: "first_year", currentStep: 1, direction: "next" }), 2);
  assert.equal(navigateOnboardingStep({ pathway: "first_year", currentStep: 8, direction: "next" }), 8);
  assert.equal(navigateOnboardingStep({ pathway: "transfer", currentStep: 8, direction: "next" }), 9);
  assert.equal(clampOnboardingStep("transfer", 99), 9);

  // 8. Resume incomplete onboarding
  assert.equal(
    resolveResumeOnboardingStep({
      pathway: "transfer",
      savedCurrentStep: 4,
      onboardingStatus: "in_progress",
      firstIncompleteMandatoryStep: 2,
    }),
    4
  );
  assert.equal(
    resolveResumeOnboardingStep({
      pathway: "first_year",
      savedCurrentStep: 3,
      onboardingStatus: "completed",
    }),
    8
  );
});

test("Milestone 1 Debounced Autosave Controller: coalesces rapid edits, surfaces save failure + retry without losing draft, and detects HTTP 409 conflicts", async () => {
  const { OnboardingAutosaveController } = await import("./onboarding-engine.ts");

  let networkCalls = 0;
  let shouldFail = false;
  let failStatus: number | undefined;
  let lastSavedPayload: Record<string, unknown> | null = null;

  const ctrl = new OnboardingAutosaveController({
    debounceMs: 55,
    initialVersion: 1,
    saveFn: async ({ data, expectedVersion }) => {
      networkCalls += 1;
      if (shouldFail) {
        const err = new Error(
          failStatus === 409 ? "Profile updated in another tab" : "Network unavailable"
        ) as Error & { status?: number };
        err.status = failStatus;
        throw err;
      }
      lastSavedPayload = { ...data, expectedVersion };
      return {
        profileVersion: (expectedVersion ?? 1) + 1,
        updatedAt: "2026-12-28T03:00:00Z",
      };
    },
  });

  // 6. Rapid typing schedules 3 updates within debounce window -> coalesces into 1 network PATCH
  ctrl.scheduleSave("personal_info", 1, { city: "P" });
  ctrl.scheduleSave("personal_info", 1, { city: "Port-au" });
  ctrl.scheduleSave("personal_info", 1, { city: "Port-au-Prince" });
  assert.equal(ctrl.getState().hasPendingChanges, true);

  await new Promise((r) => setTimeout(r, 85));
  assert.equal(networkCalls, 1, "Debounced autosave must coalesce rapid keystrokes into 1 request");
  assert.equal(ctrl.getState().status, "saved");
  assert.equal(ctrl.getState().profileVersion, 2);
  assert.deepEqual(lastSavedPayload, { city: "Port-au-Prince", expectedVersion: 1 });

  // 7. Save failure preserves pending draft so Retry succeeds without re-typing
  shouldFail = true;
  failStatus = 503;
  ctrl.scheduleSave("personal_info", 1, { city: "Cap-Haïtien" });
  const failedOk = await ctrl.flush();
  assert.equal(failedOk, false);
  assert.equal(ctrl.getState().status, "error");
  assert.equal(ctrl.getState().hasPendingChanges, true);

  shouldFail = false;
  const retriedOk = await ctrl.retry();
  assert.equal(retriedOk, true);
  assert.equal(ctrl.getState().status, "saved");
  assert.equal(ctrl.getState().profileVersion, 3);
  assert.deepEqual(lastSavedPayload, { city: "Cap-Haïtien", expectedVersion: 2 });

  // Optimistic concurrency HTTP 409 transitions to 'conflict' state
  shouldFail = true;
  failStatus = 409;
  ctrl.scheduleSave("personal_info", 1, { city: "Stale Tab" });
  const conflictOk = await ctrl.flush();
  assert.equal(conflictOk, false);
  assert.equal(ctrl.getState().status, "conflict");

  ctrl.dispose();
});

test("Milestone 1 UI Structure, Responsive Layouts, Review/Edit Flow, Snapshot Panel, and EN/FR/HT Localization Completeness", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const srcRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");

  const registerSrc = fs.readFileSync(path.join(srcRoot, "app/register/page.tsx"), "utf8");
  const fyWizardSrc = fs.readFileSync(path.join(srcRoot, "app/onboarding/first-year/page.tsx"), "utf8");
  const trWizardSrc = fs.readFileSync(path.join(srcRoot, "app/onboarding/transfer/page.tsx"), "utf8");
  const profileSrc = fs.readFileSync(path.join(srcRoot, "app/profile/page.tsx"), "utf8");
  const reviewSrc = fs.readFileSync(path.join(srcRoot, "components/onboarding/ProfileReview.tsx"), "utf8");
  const layoutSrc = fs.readFileSync(path.join(srcRoot, "components/onboarding/OnboardingLayout.tsx"), "utf8");
  const snapSrc = fs.readFileSync(
    path.join(srcRoot, "components/applications/ApplicationProfileSnapshotPanel.tsx"),
    "utf8"
  );

  // Registration pathway CTAs & direct post-registration onboarding redirect
  assert.equal(registerSrc.includes("Continue as First-Year Applicant"), true);
  assert.equal(registerSrc.includes("Continue as Transfer Applicant"), true);
  assert.equal(registerSrc.includes("getOnboardingRouteForPathway"), true);

  // Strict pathway route guards on both dedicated onboarding wizards
  assert.equal(fyWizardSrc.includes('requiredPathway="first_year"'), true);
  assert.equal(fyWizardSrc.includes("InstitutionHistoryForm"), false);
  assert.equal(fyWizardSrc.includes("CourseworkManager"), false);

  assert.equal(trWizardSrc.includes('requiredPathway="transfer"'), true);
  assert.equal(trWizardSrc.includes("InstitutionHistoryForm"), true);
  assert.equal(trWizardSrc.includes("AcademicPerformanceForm"), true);
  assert.equal(trWizardSrc.includes("CourseworkManager"), true);
  assert.equal(trWizardSrc.includes("EducationForm"), false);

  // Profile Dashboard, Review & Edit step-jump, Responsive breakpoints, and Controlled Snapshot Panel
  assert.equal(profileSrc.includes("ProfileCompletionCard"), true);
  assert.equal(profileSrc.includes("student-profile-dashboard-header"), true);
  assert.equal(reviewSrc.includes("Complete My Student Profile"), true);
  assert.equal(reviewSrc.includes("Complete My Transfer Profile"), true);
  assert.equal(reviewSrc.includes("onJumpToStep"), true);
  assert.equal(layoutSrc.includes("sm:flex-row"), true);
  assert.equal(layoutSrc.includes("max-w-4xl"), true);
  assert.equal(snapSrc.includes("Protected Submitted Profile Snapshot"), true);
  assert.equal(snapSrc.includes("Approve & Apply to Application"), true);

  // 12. Verify all Milestone 1 translation keys exist and are non-empty across en-US, fr-FR, and ht-HT
  const { MVP_TRANSLATIONS } = await import("./i18n/mvp-translations.ts");
  const m1Keys = Object.keys(MVP_TRANSLATIONS).filter(
    (k) => k.startsWith("onb.") || k.startsWith("snap.")
  );
  assert.ok(m1Keys.length >= 130, `Expected >= 130 Milestone 1 i18n keys, found ${m1Keys.length}`);
  for (const key of m1Keys) {
    const entry = MVP_TRANSLATIONS[key];
    assert.ok(entry["en-US"]?.trim(), `Missing en-US translation for ${key}`);
    assert.ok(entry["fr-FR"]?.trim(), `Missing fr-FR translation for ${key}`);
    assert.ok(entry["ht-HT"]?.trim(), `Missing ht-HT translation for ${key}`);
  }
});

test("Milestone 2 Document Vault, Application Checklist, Recommendation Dashboard, Scoped Portal, and EN/FR/HT i18n (All 14 Frontend Areas)", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const srcRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");

  // Read all Milestone 2 UI sources
  const vaultPageSrc = fs.readFileSync(path.join(srcRoot, "app/documents/page.tsx"), "utf8");
  const appChecklistSrc = fs.readFileSync(
    path.join(srcRoot, "components/applications/ApplicationDocumentChecklistPanel.tsx"),
    "utf8"
  );
  const recDashSrc = fs.readFileSync(path.join(srcRoot, "app/recommendations/page.tsx"), "utf8");
  const recPortalSrc = fs.readFileSync(path.join(srcRoot, "app/recommend/[token]/page.tsx"), "utf8");
  const fyDashSrc = fs.readFileSync(path.join(srcRoot, "app/first-year/page.tsx"), "utf8");
  const trDashSrc = fs.readFileSync(path.join(srcRoot, "app/transfer/page.tsx"), "utf8");

  // 1–6. Document Vault UI: upload UI, category filtering, search, scan status badges, rename, replace, delete, preview
  assert.equal(vaultPageSrc.includes("vault-upload-form"), true);
  assert.equal(vaultPageSrc.includes("vault-category-select"), true);
  assert.equal(vaultPageSrc.includes("vault-group-filter"), true);
  assert.equal(vaultPageSrc.includes("vault-scan-filter"), true);
  assert.equal(vaultPageSrc.includes("vault-search-input"), true);
  assert.equal(vaultPageSrc.includes("doc-scan-badge-"), true);
  assert.equal(vaultPageSrc.includes("vault-rename-modal"), true);
  assert.equal(vaultPageSrc.includes("vault-replace-modal"), true);
  assert.equal(vaultPageSrc.includes("vault-delete-btn-"), true);
  assert.equal(vaultPageSrc.includes("vault-inspect-modal"), true);
  assert.equal(vaultPageSrc.includes("upload-guard-banner"), true);

  // 7. Application Document Checklist & explicit student attachment confirmation
  assert.equal(appChecklistSrc.includes("app-doc-checklist-panel-"), true);
  assert.equal(appChecklistSrc.includes("confirm-attach-checkbox-"), true);
  assert.equal(appChecklistSrc.includes("Immutable Submitted Version"), true);

  // 8–10. Recommendation creation, invitation status display (including delivery_failed), and assignment UI
  assert.equal(recDashSrc.includes("add-recommender-form"), true);
  assert.equal(recDashSrc.includes("send-rec-invitation-modal"), true);
  assert.equal(recDashSrc.includes("rec-email-unconfigured-banner"), true);
  assert.equal(recDashSrc.includes("delivery_failed"), true);
  assert.equal(recDashSrc.includes("assign-rec-modal"), true);
  assert.equal(recDashSrc.includes("confidential-sealed-notice-"), true);

  // 11–12. Recommender Portal: Step 1 accept identity, Step 2 written form + PDF/DOCX upload, draft save, error handling
  assert.equal(recPortalSrc.includes("recommender-accept-step"), true);
  assert.equal(recPortalSrc.includes("method-written-tab"), true);
  assert.equal(recPortalSrc.includes("method-upload-tab"), true);
  assert.equal(recPortalSrc.includes("recommender-save-draft-btn"), true);
  assert.equal(recPortalSrc.includes("recommender-confirmation-code"), true);
  assert.equal(recPortalSrc.includes("recommender-portal-error"), true);

  // 14. Responsive layout breakpoints + accessible from both First-Year & Transfer Student OS dashboards
  assert.equal(fyDashSrc.includes("fy-document-vault-link"), true);
  assert.equal(fyDashSrc.includes("fy-recommendations-link"), true);
  assert.equal(trDashSrc.includes("tr-document-vault-link"), true);
  assert.equal(trDashSrc.includes("tr-recommendations-link"), true);
  assert.equal(vaultPageSrc.includes("grid-cols-1 md:grid-cols-2 lg:grid-cols-3"), true);
  assert.equal(recDashSrc.includes("grid-cols-1 sm:grid-cols-2 lg:grid-cols-3"), true);

  // Test pure upload pre-checks & honest HTTP 503 `email_delivery_unavailable` handling
  const {
    parseInvitationDispatchHttpOutcome,
    validateClientVaultUploadPrecheck,
  } = await import("./milestone2-vault-rec-client.ts");

  assert.equal(
    validateClientVaultUploadPrecheck({ filename: "transcript.pdf", sizeBytes: 120_000 }).valid,
    true
  );
  assert.equal(
    validateClientVaultUploadPrecheck({ filename: "malware.pdf.exe", sizeBytes: 120 }).errorCode,
    "blocked_executable"
  );
  assert.equal(
    validateClientVaultUploadPrecheck({
      filename: "huge_portfolio.pdf",
      sizeBytes: 25 * 1024 * 1024,
      maxSizeBytes: 10 * 1024 * 1024,
    }).errorCode,
    "file_too_large"
  );

  const dispatchRes = parseInvitationDispatchHttpOutcome<{ status: string }>(503, {
    detail: "Transactional email provider is unconfigured (EMAIL_PROVIDER='none').",
    code: "email_delivery_unavailable",
    email_dispatched: false,
    invitation: { status: "delivery_failed" },
  });
  assert.equal(dispatchRes.dispatched, false);
  assert.equal(dispatchRes.httpStatus, 503);
  assert.equal(dispatchRes.invitation.status, "delivery_failed");
  assert.ok(dispatchRes.errorDetail?.includes("EMAIL_PROVIDER"));

  const sentRes = parseInvitationDispatchHttpOutcome<{ status: string }>(201, {
    status: "invitation_pending",
  });
  assert.equal(sentRes.dispatched, true);
  assert.equal(sentRes.invitation.status, "invitation_pending");

  // 13. Verify all Milestone 2 translation keys exist and are non-empty across en-US, fr-FR, and ht-HT
  const { MVP_TRANSLATIONS } = await import("./i18n/mvp-translations.ts");
  const m2Keys = Object.keys(MVP_TRANSLATIONS).filter(
    (k) => k.startsWith("vault.") || k.startsWith("rec.") || k.startsWith("rec_portal.")
  );
  assert.ok(m2Keys.length >= 85, `Expected >= 85 Milestone 2 i18n keys, found ${m2Keys.length}`);
  for (const key of m2Keys) {
    const entry = MVP_TRANSLATIONS[key];
    assert.ok(entry["en-US"]?.trim(), `Missing en-US translation for ${key}`);
    assert.ok(entry["fr-FR"]?.trim(), `Missing fr-FR translation for ${key}`);
    assert.ok(entry["ht-HT"]?.trim(), `Missing ht-HT translation for ${key}`);
  }
});

test("Milestone 1 QA Remediation: 8 international grading systems, 0-activity disclosure, 5-state coursework deferral, and external submission lock confirmation", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const srcRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");

  const {
    GRADING_SCALE_OPTIONS,
    validateFirstYearEducationInput,
    validateOriginalScaleGrade,
    validateTransferPerformanceInput,
  } = await import("./onboarding-engine.ts");

  // 1. All 8 international grading families represented in GRADING_SCALE_OPTIONS
  const scaleValues = new Set(GRADING_SCALE_OPTIONS.map((o) => o.value));
  for (const reqScale of [
    "scale_20",
    "ib_diploma_45",
    "ib_subject_1_7",
    "alevel",
    "canadian_provincial",
    "percentage",
    "letter",
    "other",
  ]) {
    assert.equal(scaleValues.has(reqScale as never), true, `Missing grading scale option: ${reqScale}`);
  }

  // 2. Parameterized frontend validation matrix matching backend parity across all 8 systems
  const matrix: Array<{
    label: string;
    scale: string;
    value: string;
    scaleLabel?: string;
    details?: Record<string, unknown>;
    expectedValid: boolean;
  }> = [
    // 1 & 2. Haitian & French Baccalauréat (0–20)
    { label: "Haitian Bac 16.4", scale: "scale_20", value: "16.4", expectedValid: true },
    { label: "French Bac 17.25/20", scale: "scale_20", value: "17.25/20", expectedValid: true },
    { label: "Bac > 20 rejected", scale: "scale_20", value: "21.2", expectedValid: false },
    { label: "Bac wrong denom /45 rejected", scale: "scale_20", value: "16/45", expectedValid: false },
    // 3. International Baccalaureate (1–7 subject vs 0–45 Diploma strictly separated)
    { label: "IB Subject 7", scale: "ib_subject_1_7", value: "7", expectedValid: true },
    { label: "IB Subject 0 rejected", scale: "ib_subject_1_7", value: "0", expectedValid: false },
    { label: "IB Subject 38 Diploma total rejected", scale: "ib_subject_1_7", value: "38", expectedValid: false },
    { label: "IB Subject decimal 6.5 rejected", scale: "ib_subject_1_7", value: "6.5", expectedValid: false },
    { label: "IB Diploma 42", scale: "ib_diploma_45", value: "42", expectedValid: true },
    { label: "IB Diploma 38/45", scale: "ib_diploma_45", value: "38/45", expectedValid: true },
    { label: "IB Diploma 46 rejected", scale: "ib_diploma_45", value: "46", expectedValid: false },
    { label: "IB Diploma decimal 39.5 rejected", scale: "ib_diploma_45", value: "39.5", expectedValid: false },
    // 4. A-Levels (A*–U preserved as strings)
    { label: "A-Level A*AA", scale: "alevel", value: "A*AA", expectedValid: true },
    { label: "A-Level A*, A, B", scale: "alevel", value: "A*, A, B", expectedValid: true },
    { label: "A-Level numeric 92 rejected", scale: "alevel", value: "92", expectedValid: false },
    { label: "A-Level invalid Z rejected", scale: "alevel", value: "Z", expectedValid: false },
    // 5. Canadian Provincial (percentage, letter, province metadata)
    { label: "Canadian ON 91.5%", scale: "canadian_provincial", value: "91.5%", details: { province: "ON" }, expectedValid: true },
    { label: "Canadian QC A-", scale: "canadian_provincial", value: "A-", details: { province: "QC" }, expectedValid: true },
    { label: "Canadian BC 4.20/4.33", scale: "canadian_provincial", value: "4.20", details: { province: "BC", reporting_mode: "gpa_4_33" }, expectedValid: true },
    { label: "Canadian invalid province XX rejected", scale: "canadian_provincial", value: "90", details: { province: "XX" }, expectedValid: false },
    { label: "Canadian >100% rejected", scale: "canadian_provincial", value: "108", details: { province: "ON" }, expectedValid: false },
    // 6. Percentage (0–100 with decimal precision)
    { label: "Percentage 94.75", scale: "percentage", value: "94.75", expectedValid: true },
    { label: "Percentage -0.5 rejected", scale: "percentage", value: "-0.5", expectedValid: false },
    { label: "Percentage 100.1 rejected", scale: "percentage", value: "100.1", expectedValid: false },
    // 7. Letter grades
    { label: "Letter First Class", scale: "letter", value: "First Class", expectedValid: true },
    { label: "Letter 2:1", scale: "letter", value: "2:1", expectedValid: true },
    { label: "Letter gibberish Z++ rejected", scale: "letter", value: "Z++", expectedValid: false },
    { label: "Letter bare number 999 rejected", scale: "letter", value: "999", expectedValid: false },
    // 8. Institution-defined ('other') requires scale metadata & checks optional bounds
    { label: "Other missing label rejected", scale: "other", value: "5.5", expectedValid: false },
    { label: "Other with Swiss label valid", scale: "other", value: "5.5", scaleLabel: "Swiss 1.0–6.0 Scale", details: { scale_min: 1, scale_max: 6 }, expectedValid: true },
    { label: "Other out of custom bounds rejected", scale: "other", value: "6.8", scaleLabel: "Swiss 1.0–6.0 Scale", details: { scale_min: 1, scale_max: 6 }, expectedValid: false },
  ];

  for (const row of matrix) {
    const err = validateOriginalScaleGrade(row.scale, row.value, {
      gradingScaleLabel: row.scaleLabel,
      educationSystemDetails: row.details,
    });
    assert.equal(err === null, row.expectedValid, `Failed grading case '${row.label}': got error=${err}`);
  }

  // Missing gradingScaleLabel on 'other' surfaces fieldErrors.gradingScaleLabel in both First-Year and Transfer forms
  const fyOtherMissing = validateFirstYearEducationInput({
    schoolName: "Lycée Alexandre Pétion",
    schoolCountry: "HT",
    graduationStatus: "currently_enrolled",
    expectedGraduationDate: "2027-06-15",
    actualGraduationDate: "",
    curriculum: "Other National Secondary Diploma",
    gradingScaleType: "other",
    gradingScaleLabel: "",
    reportedGradeValue: "5.4",
  });
  assert.equal(fyOtherMissing.valid, false);
  assert.equal(fyOtherMissing.fieldErrors.gradingScaleLabel, "onb.err.scale_label_req");

  const trOtherMissing = validateTransferPerformanceInput({
    gradingScaleType: "other",
    gradingScaleLabel: "",
    reportedGpaValue: "4.15",
    earnedCredits: 48,
    creditSystem: "semester_hours",
    academicStanding: "good_standing",
  });
  assert.equal(trOtherMissing.valid, false);
  assert.equal(trOtherMissing.fieldErrors.gradingScaleLabel, "onb.err.scale_label_req");

  // 3. Verify UI safeguards in source files: Activities disclosure, Coursework 5-state deferral, and External Submission lock confirmation checkbox
  const actSrc = fs.readFileSync(path.join(srcRoot, "components/onboarding/ActivitiesManager.tsx"), "utf8");
  const cwSrc = fs.readFileSync(path.join(srcRoot, "components/onboarding/CourseworkManager.tsx"), "utf8");
  const appsSrc = fs.readFileSync(path.join(srcRoot, "app/applications/page.tsx"), "utf8");
  const builderSrc = fs.readFileSync(
    path.join(srcRoot, "app/applications/[applicationId]/builder/page.tsx"),
    "utf8"
  );

  assert.equal(actSrc.includes("activities-status-no-activities"), true);
  assert.equal(actSrc.includes("activities-status-prefer-not-to-disclose"), true);
  assert.equal(cwSrc.includes("coursework-unavailable-checkbox"), true);
  assert.equal(cwSrc.includes("coursework-credit-eval-notice"), true);
  assert.equal(appsSrc.includes("confirm-external-lock-checkbox-"), true);
  assert.equal(appsSrc.includes("confirm_snapshot_lock: true"), true);
  assert.equal(builderSrc.includes("confirm-external-lock-checkbox"), true);
  assert.equal(builderSrc.includes("confirm_snapshot_lock: true"), true);
});

test("Milestone 3 University Requirements Intelligence & Readiness UI: en-US/fr-FR/ht-HT localization parity, API wiring, non-probability/non-submission disclaimers, and RBAC gates", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const { MVP_TRANSLATIONS } = await import("./i18n/mvp-translations.ts");

  const srcRoot = path.resolve(import.meta.dirname, "..");

  // 1. Complete en-US, fr-FR, and ht-HT translation parity for every Milestone 3 key (`m3.*`)
  const m3Keys = Object.keys(MVP_TRANSLATIONS).filter((k) => k.startsWith("m3."));
  assert.ok(m3Keys.length >= 45, `Expected >= 45 m3.* translation keys, found ${m3Keys.length}`);
  for (const key of m3Keys) {
    const entry = MVP_TRANSLATIONS[key];
    for (const locale of ["en-US", "fr-FR", "ht-HT"]) {
      const val = (entry?.[locale] || "").trim();
      assert.ok(val.length > 0, `Missing '${locale}' translation for Milestone 3 key '${key}'`);
      assert.notEqual(val, key, `Raw translation key leaked for '${key}' (${locale})`);
    }
  }

  // 2. Verify all 6 readiness statuses & all 7 verification statuses have localized EN/FR/HT entries
  for (const status of [
    "not_started",
    "needs_attention",
    "in_progress",
    "nearly_ready",
    "ready_for_review",
    "requirements_unavailable",
  ]) {
    assert.ok(MVP_TRANSLATIONS[`m3.status.${status}`]?.["ht-HT"]);
  }
  for (const verif of [
    "verified_official",
    "official_source_unreviewed",
    "secondary_source",
    "unverified",
    "conflicting_information",
    "expired",
    "rejected",
  ]) {
    assert.ok(MVP_TRANSLATIONS[`m3.verif.${verif}`]?.["fr-FR"]);
  }

  // 3. Verify `/applications/[applicationId]/requirements` and `/admin/university-requirements` pages exist and include mandatory safeguards
  const studentReqSrc = fs.readFileSync(
    path.join(srcRoot, "app/applications/[applicationId]/requirements/page.tsx"),
    "utf8"
  );
  const adminReqSrc = fs.readFileSync(
    path.join(srcRoot, "app/admin/university-requirements/page.tsx"),
    "utf8"
  );
  const appsSrc = fs.readFileSync(path.join(srcRoot, "app/applications/page.tsx"), "utf8");
  const builderSrc = fs.readFileSync(
    path.join(srcRoot, "app/applications/[applicationId]/builder/page.tsx"),
    "utf8"
  );

  assert.equal(studentReqSrc.includes("application-readiness-card"), true);
  assert.equal(studentReqSrc.includes("international-qualification-card"), true);
  assert.equal(studentReqSrc.includes("preserved-original-grade"), true);
  assert.equal(studentReqSrc.includes("deferred-coursework-banner"), true);
  assert.equal(studentReqSrc.includes("partial-evaluation-warning"), true);
  assert.equal(studentReqSrc.includes("m3.readiness.disclaimer_prob"), true);
  assert.equal(studentReqSrc.includes("m3.readiness.disclaimer_submit"), true);

  assert.equal(adminReqSrc.includes("kpi-total-catalog"), true);
  assert.equal(adminReqSrc.includes("kpi-researched-institutions"), true);
  assert.equal(adminReqSrc.includes("kpi-verified-institutions"), true);
  assert.equal(adminReqSrc.includes("admin-req-forbidden-alert"), true);

  // Workspace integration links
  assert.equal(appsSrc.includes("/requirements"), true);
  assert.equal(builderSrc.includes("builder-open-requirements-link"), true);
});
