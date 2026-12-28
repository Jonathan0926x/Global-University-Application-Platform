"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Award,
  BookOpen,
  Building2,
  CheckCircle2,
  Coins,
  FileText,
  GraduationCap,
  Layers,
  Plus,
  Save,
  Sparkles,
  Trash2,
  User,
} from "lucide-react";
import {
  AccountPathwayStatus,
  addCourse,
  addEnrollment,
  addProfileActivity,
  addProfileTest,
  CountryItem,
  countryCodeToFlag,
  createOrUpdateProfile,
  deleteCourse,
  deleteEnrollment,
  deleteProfileActivity,
  deleteProfileTest,
  fetchAccountPathwayStatus,
  fetchCountries,
  fetchProfile,
  requestPathwayChange,
  StudentProfile,
} from "@/lib/api-client";
import { auth } from "@/lib/auth";
import { isStudentPathway, StudentPathway } from "@/lib/pathway-routing";
import { getOnboardingRouteForPathway } from "@/lib/onboarding-engine";
import { ProfileCompletionCard } from "@/components/onboarding/ProfileCompletionCard";
import { UniversityAutocomplete } from "@/components/universities/UniversityAutocomplete";
import { useI18n } from "@/lib/i18n/context";

const ACTIVITY_CATEGORIES = [
  { id: "clubs", key: "prof.act_clubs", fallback: "Student Clubs & Organizations" },
  { id: "leadership", key: "prof.act_leadership", fallback: "Leadership Positions" },
  { id: "volunteer", key: "prof.act_volunteer", fallback: "Volunteering & Service" },
  { id: "work", key: "prof.act_work", fallback: "Employment / Internships" },
  { id: "research", key: "prof.act_research", fallback: "Academic Research" },
  { id: "competitions", key: "prof.act_competitions", fallback: "Olympiads & Competitions" },
  { id: "awards", key: "prof.act_awards", fallback: "Honors & Awards" },
  { id: "projects", key: "prof.act_projects", fallback: "Personal & Technical Projects" },
  { id: "community", key: "prof.act_community", fallback: "Community Involvement" },
] as const;

const POPULAR_DESTINATIONS = ["CA", "FR", "US", "GB", "BE", "CH", "DE", "NL", "ES", "IT", "KR", "TW", "JP", "ZA", "MA"];

export default function ProfilePage() {
  const { t, formatNumber, language } = useI18n();
  const localizeTerm = (term?: string | null) => {
    if (!term) return t("common.tbd", "TBD");
    const slug = term.toLowerCase().replace(/\s+/g, "_");
    return t(`term.${slug}`, term);
  };
  const displayCountryName = (code: string, fallback: string) => {
    try {
      return new Intl.DisplayNames([language.tag], { type: "region" }).of(code.toUpperCase()) || fallback;
    } catch {
      return fallback;
    }
  };

  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [countries, setCountries] = useState<CountryItem[]>([]);
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<
    "general" | "academic" | "pathway" | "activities_financial" | "settings"
  >("general");

  // Section 9: Account Settings & Formal Pathway Migration state
  const [pathwayStatus, setPathwayStatus] = useState<AccountPathwayStatus | null>(null);
  const [confirmPathwayImpact, setConfirmPathwayImpact] = useState(false);
  const [pathwayChangeReason, setPathwayChangeReason] = useState("");
  const [changingPathway, setChangingPathway] = useState(false);
  const [pathwayChangeNotice, setPathwayChangeNotice] = useState<{
    kind: "success" | "error";
    text: string;
    newPortal?: string;
  } | null>(null);

  // Stage 2.1: Personal & Contact state
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [preferredName, setPreferredName] = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [addressLine1, setAddressLine1] = useState("");
  const [city, setCity] = useState("");
  const [countryCode, setCountryCode] = useState("HT");
  const [countryResidence, setCountryResidence] = useState("HT");
  const [personalBackground, setPersonalBackground] = useState("");
  const [languagesSpoken, setLanguagesSpoken] = useState<Array<{ code: string; proficiency: string }>>([
    { code: "fr", proficiency: "native" },
    { code: "ht", proficiency: "native" },
  ]);
  const [newLangCode, setNewLangCode] = useState("en");
  const [newLangProf, setNewLangProf] = useState("advanced");

  // Stage 2.3: Academic Interests & Strategy state
  const [applicantType, setApplicantType] = useState<"first_year" | "transfer" | "graduate" | "both">("first_year");
  const [degreeLevel, setDegreeLevel] = useState("bachelors");
  const [intendedMajor, setIntendedMajor] = useState("");
  const [secondaryInterestsInput, setSecondaryInterestsInput] = useState("");
  const [intendedTerm, setIntendedTerm] = useState("Fall 2027");
  const [preferredCountries, setPreferredCountries] = useState<string[]>(["CA", "FR"]);

  // Stage 2.5: Financial Context state
  const [financialAidInterest, setFinancialAidInterest] = useState("need_based_and_merit");
  const [annualBudgetAmount, setAnnualBudgetAmount] = useState("");
  const [annualBudgetCurrency, setAnnualBudgetCurrency] = useState("USD");

  // Stage 2.2: Add Enrollment state
  const [showAddEnrollment, setShowAddEnrollment] = useState(false);
  const [linkedCatalogInstId, setLinkedCatalogInstId] = useState("");
  const [instName, setInstName] = useState("");
  const [instCountry, setInstCountry] = useState("HT");
  const [instType, setInstType] = useState("secondary");
  const [instDegree, setInstDegree] = useState("Baccalauréat (Philo / NSIV)");
  const [instGPA, setInstGPA] = useState("");
  const [instScale, setInstScale] = useState("20");
  const [instCredits, setInstCredits] = useState("0");
  const [instIsCurrent, setInstIsCurrent] = useState(true);

  // Add Course per Enrollment state
  const [openCourseEnrollmentId, setOpenCourseEnrollmentId] = useState<string | null>(null);
  const [courseCode, setCourseCode] = useState("");
  const [courseName, setCourseName] = useState("");
  const [courseGrade, setCourseGrade] = useState("");
  const [courseCredits, setCourseCredits] = useState("3");
  const [courseTerm, setCourseTerm] = useState("Fall 2026");

  // Add Standardized / Language Test state
  const [showAddTest, setShowAddTest] = useState(false);
  const [testType, setTestType] = useState("TOEFL");
  const [testScore, setTestScore] = useState("");
  const [testDate, setTestDate] = useState("");

  // Stage 2.4: Add Extracurricular Activity state
  const [showAddActivity, setShowAddActivity] = useState(false);
  const [actCategory, setActCategory] = useState("leadership");
  const [actName, setActName] = useState("");
  const [actOrg, setActOrg] = useState("");
  const [actRole, setActRole] = useState("");
  const [actDesc, setActDesc] = useState("");
  const [actHours, setActHours] = useState("4");
  const [actWeeks, setActWeeks] = useState("36");

  const hydrateFromProfile = (p: StudentProfile) => {
    setProfile(p);
    setFirstName(p.first_name || "");
    setLastName(p.last_name || "");
    setPreferredName(p.preferred_first_name || "");
    setDateOfBirth(p.date_of_birth || "");
    setPhoneNumber(p.phone_number || "");
    setAddressLine1(p.address_line_1 || "");
    setCity(p.city || "");
    if (p.country_code) setCountryCode(p.country_code);
    if (p.country_of_residence) {
      setCountryResidence(p.country_of_residence);
      setInstCountry(p.country_of_residence);
    }
    setPersonalBackground(p.personal_background || "");
    if (p.languages_spoken && p.languages_spoken.length > 0) {
      setLanguagesSpoken(p.languages_spoken);
    }
    if (p.applicant_type && p.applicant_type !== "undecided") {
      setApplicantType(p.applicant_type as "first_year" | "transfer" | "graduate" | "both");
    }
    if (p.intended_degree_level) setDegreeLevel(p.intended_degree_level);
    if (p.intended_major) setIntendedMajor(p.intended_major);
    if (p.secondary_interests) setSecondaryInterestsInput(p.secondary_interests.join(", "));
    if (p.intended_enrollment_term) setIntendedTerm(p.intended_enrollment_term);
    if (p.preferred_countries && p.preferred_countries.length > 0) {
      setPreferredCountries(p.preferred_countries);
    }
    if (p.financial_aid_interest) setFinancialAidInterest(p.financial_aid_interest);
    if (p.annual_budget_amount !== undefined && p.annual_budget_amount !== null) {
      setAnnualBudgetAmount(String(p.annual_budget_amount));
    }
    if (p.annual_budget_currency) setAnnualBudgetCurrency(p.annual_budget_currency);
  };

  useEffect(() => {
    if (typeof window !== "undefined") {
      const tabParam = new URLSearchParams(window.location.search).get("tab");
      if (
        tabParam === "general" ||
        tabParam === "academic" ||
        tabParam === "pathway" ||
        tabParam === "activities_financial" ||
        tabParam === "settings"
      ) {
        setActiveTab(tabParam);
      }
    }
    async function loadData() {
      try {
        const [p, countryList, pwStatus] = await Promise.all([
          fetchProfile(),
          fetchCountries(),
          fetchAccountPathwayStatus(),
        ]);
        setCountries(countryList);
        if (p) hydrateFromProfile(p);
        if (pwStatus) {
          setPathwayStatus(pwStatus);
          if (isStudentPathway(pwStatus.applicant_type)) {
            setApplicantType(pwStatus.applicant_type);
          }
        } else {
          const sess = auth.getSession();
          if (isStudentPathway(sess.user?.applicantType)) {
            setApplicantType(sess.user.applicantType);
          }
        }
      } catch (err) {
        console.error("Failed to load profile:", err);
      }
    }
    loadData();
  }, []);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveSuccess(false);
    setSaveError(null);
    try {
      const secondaryList = secondaryInterestsInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const parsedBudget = annualBudgetAmount.trim() ? parseFloat(annualBudgetAmount) : null;

      // Note: applicant_type is a permanent account-level pathway managed only via Account Settings
      const payload: Partial<StudentProfile> = {
        first_name: firstName,
        last_name: lastName,
        preferred_first_name: preferredName || undefined,
        date_of_birth: dateOfBirth || undefined,
        phone_number: phoneNumber || undefined,
        address_line_1: addressLine1 || undefined,
        city: city || undefined,
        country_code: countryCode,
        country_of_residence: countryResidence,
        personal_background: personalBackground || undefined,
        languages_spoken: languagesSpoken,
        intended_degree_level: degreeLevel,
        intended_major: intendedMajor || undefined,
        secondary_interests: secondaryList,
        intended_enrollment_term: intendedTerm,
        preferred_countries: preferredCountries,
        financial_aid_interest: financialAidInterest,
        annual_budget_amount: parsedBudget !== null && Number.isFinite(parsedBudget) ? parsedBudget : null,
        annual_budget_currency: annualBudgetCurrency,
      };
      if (!profile) {
        payload.applicant_type = applicantType;
      }
      const updated = await createOrUpdateProfile(payload);
      hydrateFromProfile(updated);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err) {
      console.error("Save failed:", err);
      setSaveError(t("prof.save_error", "Could not save profile. Please sign in and try again."));
    } finally {
      setSaving(false);
    }
  };

  const handleAddEnrollment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!instName.trim()) return;
    setSaveError(null);
    const parsedGpa = instGPA.trim() ? parseFloat(instGPA.replace(",", ".")) : undefined;
    const parsedScale = parseFloat(instScale) || 20;
    const parsedCredits = instCredits.trim() ? parseFloat(instCredits.replace(",", ".")) : 0;

    try {
      await addEnrollment({
        institution_id: linkedCatalogInstId || undefined,
        institution_name_manual: instName.trim(),
        institution_country: instCountry || countryResidence || countryCode || "HT",
        enrollment_type: instType,
        degree_type: instDegree.trim() || undefined,
        cumulative_gpa: parsedGpa !== undefined && Number.isFinite(parsedGpa) ? parsedGpa : undefined,
        gpa_scale: parsedScale,
        total_credits_earned: Number.isFinite(parsedCredits) ? parsedCredits : 0,
        is_current_institution: instIsCurrent,
      });
      const reloaded = await fetchProfile();
      if (reloaded) hydrateFromProfile(reloaded);
      setShowAddEnrollment(false);
      setLinkedCatalogInstId("");
      setInstName("");
      setInstGPA("");
      setInstCredits("0");
    } catch {
      setSaveError(t("prof.save_error", "Could not save institution. Please ensure your profile is saved first."));
    }
  };

  const handleAddCourse = async (e: React.FormEvent, enrollmentId: string) => {
    e.preventDefault();
    if (!courseName.trim()) return;
    setSaveError(null);
    try {
      const parsedCredits = parseFloat(courseCredits) || 3;
      await addCourse(enrollmentId, {
        course_code: courseCode.trim() || undefined,
        course_name: courseName.trim(),
        grade: courseGrade.trim() || undefined,
        credit_hours: parsedCredits,
        academic_term: courseTerm.trim() || undefined,
        status: "completed",
      });
      const reloaded = await fetchProfile();
      if (reloaded) hydrateFromProfile(reloaded);
      setCourseCode("");
      setCourseName("");
      setCourseGrade("");
      setOpenCourseEnrollmentId(null);
    } catch {
      setSaveError(t("prof.save_error", "Could not add course record."));
    }
  };

  const handleAddTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!testScore.trim()) return;
    setSaveError(null);
    try {
      await addProfileTest({
        test_type: testType,
        test_name: testType,
        total_score: testScore.trim(),
        test_date: testDate || undefined,
        score_reporting_status: "self_reported",
      });
      const reloaded = await fetchProfile();
      if (reloaded) hydrateFromProfile(reloaded);
      setTestScore("");
      setTestDate("");
      setShowAddTest(false);
    } catch {
      setSaveError(t("prof.save_error", "Could not save test score."));
    }
  };

  const handleAddActivity = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!actName.trim()) return;
    setSaveError(null);
    try {
      await addProfileActivity({
        category: actCategory,
        activity_name: actName.trim(),
        organization: actOrg.trim() || undefined,
        role_title: actRole.trim() || undefined,
        description: actDesc.trim() || undefined,
        hours_per_week: parseFloat(actHours) || undefined,
        weeks_per_year: parseInt(actWeeks, 10) || undefined,
      });
      const reloaded = await fetchProfile();
      if (reloaded) hydrateFromProfile(reloaded);
      setActName("");
      setActOrg("");
      setActRole("");
      setActDesc("");
      setShowAddActivity(false);
    } catch {
      setSaveError(t("prof.save_error", "Could not save extracurricular activity."));
    }
  };

  const completionPct = profile?.profile_completion_pct ?? 0;
  const fullName = `${firstName} ${lastName}`.trim();
  const initials = `${firstName.charAt(0)}${lastName.charAt(0)}`.toUpperCase();

  const enrollmentTypeLabel = (type: string) => {
    if (type === "secondary" || type === "high_school") {
      return t("prof.inst_type_secondary", "Secondary / High School");
    }
    if (type === "community_college") {
      return t("prof.inst_type_cc", "Community College / Junior College");
    }
    if (type === "graduate") {
      return t("prof.inst_type_grad", "Graduate University");
    }
    return t("prof.inst_type_ug", "University / Four-Year College");
  };

  const countryOptions =
    countries.length > 0
      ? countries
      : [
          { code: "HT", name: "Haiti", primary_languages: ["fr", "ht"] },
          { code: "FR", name: "France", primary_languages: ["fr"] },
          { code: "CA", name: "Canada", primary_languages: ["en", "fr"] },
          { code: "US", name: "United States", primary_languages: ["en"] },
          { code: "BE", name: "Belgium", primary_languages: ["fr", "nl"] },
          { code: "CH", name: "Switzerland", primary_languages: ["fr", "de"] },
          { code: "GB", name: "United Kingdom", primary_languages: ["en"] },
          { code: "DE", name: "Germany", primary_languages: ["de"] },
        ];

  const resolvedPathway: StudentPathway =
    applicantType === "transfer" ? "transfer" : "first_year";
  const wizardHref = getOnboardingRouteForPathway(resolvedPathway);
  const osPortalHref = resolvedPathway === "transfer" ? "/transfer" : "/first-year";
  const academicSummaryText =
    resolvedPathway === "transfer"
      ? (() => {
          const tp = profile?.transfer_profile;
          const colCount = (profile?.enrollments || []).filter(
            (e) => e.enrollment_type !== "secondary" && e.enrollment_type !== "high_school"
          ).length;
          const gpaText = tp?.reported_gpa_value || tp?.cumulative_college_gpa;
          const crText = tp?.earned_credits;
          const parts = [
            colCount > 0 ? `${colCount} ${t("onb.review.institutions_recorded", "institution(s) recorded")}` : null,
            gpaText != null && gpaText !== "" ? `GPA: ${gpaText} (${tp?.grading_scale_type || "original scale"})` : null,
            crText != null ? `${crText} ${tp?.credit_system || "credits"}` : null,
          ].filter(Boolean);
          return parts.join(" • ") || t("onb.dash.academic_pending", "Complete academic history in onboarding");
        })()
      : (() => {
          const fy = profile?.first_year_profile;
          const parts = [
            fy?.secondary_school_name || null,
            fy?.high_school_curriculum || null,
            fy?.reported_grade_value || fy?.secondary_gpa
              ? `${fy?.reported_grade_value || fy?.secondary_gpa} (${fy?.grading_scale_type || "original scale"})`
              : null,
          ].filter(Boolean);
          return parts.join(" • ") || t("onb.dash.academic_pending", "Complete secondary school background in onboarding");
        })();

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Top Profile Dashboard Summary & Pathway Banner */}
      <div
        data-testid="student-profile-dashboard-header"
        className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-xs space-y-5"
      >
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-start gap-4">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-indigo-600 to-zinc-900 flex items-center justify-center text-white font-bold text-2xl shadow-sm shrink-0">
              {initials || <User className="w-7 h-7" />}
            </div>
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h1
                  data-testid="profile-dashboard-student-name"
                  className="text-2xl font-bold tracking-tight text-zinc-900"
                >
                  {fullName || t("prof.unnamed_student", "Your Student Profile")}
                </h1>
                <span
                  data-testid="profile-dashboard-pathway-badge"
                  className={`text-xs px-2.5 py-1 rounded-full font-bold border ${
                    resolvedPathway === "transfer"
                      ? "bg-sky-50 text-sky-900 border-sky-200"
                      : "bg-indigo-50 text-indigo-900 border-indigo-200"
                  }`}
                >
                  {resolvedPathway === "transfer"
                    ? t("onb.badge.transfer_os", "Transfer Student OS")
                    : t("onb.badge.fy_os", "First-Year Student OS")}
                </span>
                <span className="text-xs px-2.5 py-1 rounded-full font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> {t("profile.badge", "Universal Profile Active")}
                </span>
              </div>
              <p className="text-sm text-zinc-700 font-medium">
                {t("prof.targeting", "Targeting")}:{" "}
                {profile?.is_major_undecided
                  ? t("onb.field.undecided_major", "Undecided / Exploratory")
                  : intendedMajor || t("common.not_set", "Not set")}{" "}
                &bull; {localizeTerm(intendedTerm)}
                {preferredCountries.length > 0 && (
                  <span>
                    {" "}
                    &bull; {preferredCountries.map((c) => `${countryCodeToFlag(c)} ${c}`).join(", ")}
                  </span>
                )}
              </p>
              <p
                data-testid="profile-dashboard-academic-summary"
                className="text-xs text-zinc-500"
              >
                {academicSummaryText}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href={wizardHref}
              data-testid="open-guided-onboarding-btn"
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold text-white shadow-xs ${
                resolvedPathway === "transfer"
                  ? "bg-sky-600 hover:bg-sky-700"
                  : "bg-indigo-600 hover:bg-indigo-700"
              }`}
            >
              <Sparkles className="h-4 w-4" />
              <span>
                {profile?.onboarding_status === "completed"
                  ? t("onb.edit_in_wizard", "Edit Profile in Guided Wizard")
                  : t("onb.resume_onboarding", "Continue Guided Onboarding")}
              </span>
            </Link>
            <Link
              href={osPortalHref}
              data-testid="open-pathway-os-from-profile-btn"
              className="inline-flex items-center gap-2 rounded-xl border border-zinc-200 bg-zinc-50 px-4 py-2.5 text-xs font-bold text-zinc-800 hover:bg-zinc-100"
            >
              <span>
                {resolvedPathway === "transfer"
                  ? t("nav.tr_dashboard", "Transfer Dashboard")
                  : t("nav.fy_dashboard", "First-Year Dashboard")}
              </span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        {profile?.completion_report && (
          <ProfileCompletionCard
            report={profile.completion_report}
            pathway={resolvedPathway}
          />
        )}

        {/* 5-Tab Inline Profile Editor Navigation */}
        <div className="flex flex-wrap border-b border-zinc-200 pt-2 -mb-2 gap-4 sm:gap-7 text-xs sm:text-sm">
          <button
            type="button"
            onClick={() => setActiveTab("general")}
            className={`pb-3 font-semibold transition-colors border-b-2 flex items-center gap-1.5 ${
              activeTab === "general"
                ? "border-indigo-600 text-indigo-700"
                : "border-transparent text-zinc-500 hover:text-zinc-900"
            }`}
          >
            <User className="w-4 h-4" /> {t("prof.tab_identity", "Personal & Contact")}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("academic")}
            className={`pb-3 font-semibold transition-colors border-b-2 flex items-center gap-1.5 ${
              activeTab === "academic"
                ? "border-indigo-600 text-indigo-700"
                : "border-transparent text-zinc-500 hover:text-zinc-900"
            }`}
          >
            <GraduationCap className="w-4 h-4" /> {t("prof.tab_academic", "Academic History, Courses & Tests")}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("pathway")}
            className={`pb-3 font-semibold transition-colors border-b-2 flex items-center gap-1.5 ${
              activeTab === "pathway"
                ? "border-indigo-600 text-indigo-700"
                : "border-transparent text-zinc-500 hover:text-zinc-900"
            }`}
          >
            <Layers className="w-4 h-4" /> {t("prof.tab_pathway", "Academic Interests & Pathway")}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("activities_financial")}
            className={`pb-3 font-semibold transition-colors border-b-2 flex items-center gap-1.5 ${
              activeTab === "activities_financial"
                ? "border-indigo-600 text-indigo-700"
                : "border-transparent text-zinc-500 hover:text-zinc-900"
            }`}
          >
            <Award className="w-4 h-4" /> {t("prof.tab_activities_fin", "Activities & Financial Context")}
          </button>
          <button
            type="button"
            data-testid="tab-account-settings"
            onClick={() => setActiveTab("settings")}
            className={`pb-3 font-semibold transition-colors border-b-2 flex items-center gap-1.5 ${
              activeTab === "settings"
                ? "border-indigo-600 text-indigo-700"
                : "border-transparent text-zinc-500 hover:text-zinc-900"
            }`}
          >
            <Building2 className="w-4 h-4" /> {t("settings.tab_title", "Account Settings")}
          </button>
        </div>
      </div>

      {saveSuccess && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl text-emerald-800 text-sm flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          {t("prof.saved", "Profile saved!")}
        </div>
      )}

      {saveError && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-red-800 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
          <span>{saveError}</span>
        </div>
      )}

      <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-4 text-xs text-indigo-900 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <p className="font-semibold">
            {t("prof.haiti_note_title", "Support for Haitian & International Credentials")}
          </p>
          <p className="mt-1 text-indigo-800">
            {t(
              "prof.haiti_note_body",
              "Enter your school and native grading scale honestly (e.g., Haitian Baccalauréat Philo / NSIV on 0–20, US GPA on 4.0, or IB). Native scales are preserved without distortion."
            )}
          </p>
        </div>
        <Link
          href="/documents"
          className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 bg-white px-3 py-1.5 text-xs font-bold text-indigo-800 hover:bg-indigo-50 shrink-0"
        >
          <FileText className="w-3.5 h-3.5" />
          {t("doc.tab_checklist", "Document Checklist")}
        </Link>
      </div>

      {/* TAB 1: PERSONAL & CONTACT */}
      {activeTab === "general" && (
        <form
          onSubmit={handleSaveProfile}
          className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-xs space-y-6"
        >
          <div className="border-b border-zinc-100 pb-4">
            <h2 className="text-lg font-bold text-zinc-900">
              {t("prof.identity_title", "Legal Identity, Contact & International Demographics")}
            </h2>
            <p className="text-xs text-zinc-500 mt-1">
              {t(
                "prof.identity_subtitle",
                "Reusable across all university application workspaces while keeping citizenship and country of residence distinct."
              )}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.first_name", "First / Given Name")} *
              </label>
              <input
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.last_name", "Last / Family Name")} *
              </label>
              <input
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.preferred_name", "Preferred First Name")}
              </label>
              <input
                type="text"
                value={preferredName}
                onChange={(e) => setPreferredName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.date_of_birth", "Date of Birth")}
              </label>
              <input
                type="date"
                value={dateOfBirth}
                onChange={(e) => setDateOfBirth(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.phone_number", "Phone Number")}
              </label>
              <input
                type="tel"
                value={phoneNumber}
                onChange={(e) => setPhoneNumber(e.target.value)}
                placeholder="+509 ..."
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.city", "Current City")}
              </label>
              <input
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="Port-au-Prince, Cap-Haïtien, Montréal..."
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.citizenship", "Primary Citizenship (ISO-3166)")}
              </label>
              <select
                value={countryCode}
                onChange={(e) => setCountryCode(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
              >
                {countryOptions.map((c) => (
                  <option key={c.code} value={c.code}>
                    {countryCodeToFlag(c.code)} {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.residency", "Country of Residence")}
              </label>
              <select
                value={countryResidence}
                onChange={(e) => setCountryResidence(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
              >
                {countryOptions.map((c) => (
                  <option key={c.code} value={c.code}>
                    {countryCodeToFlag(c.code)} {displayCountryName(c.code, c.name)} ({c.code})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.address_line_1", "Current Street Address")}
              </label>
              <input
                type="text"
                value={addressLine1}
                onChange={(e) => setAddressLine1(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-zinc-300 bg-white text-sm"
              />
            </div>
          </div>

          {/* Languages Spoken */}
          <div className="border-t border-zinc-100 pt-5 space-y-3">
            <label className="block text-xs font-bold text-zinc-800">
              {t("prof.languages_heading", "Languages Spoken & Proficiency")}
            </label>
            <div className="flex flex-wrap gap-2">
              {languagesSpoken.map((item, idx) => (
                <span
                  key={`${item.code}-${idx}`}
                  className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 border border-indigo-200 px-3 py-1 text-xs font-semibold text-indigo-900"
                >
                  <span>
                    {item.code.toUpperCase()} — {item.proficiency}
                  </span>
                  <button
                    type="button"
                    onClick={() => setLanguagesSpoken((prev) => prev.filter((_, i) => i !== idx))}
                    className="text-indigo-600 hover:text-red-600 font-bold"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={newLangCode}
                onChange={(e) => setNewLangCode(e.target.value)}
                className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs"
              >
                <option value="fr">Français (FR)</option>
                <option value="ht">Kreyòl Ayisyen (HT)</option>
                <option value="en">English (EN)</option>
                <option value="es">Español (ES)</option>
                <option value="pt">Português (PT)</option>
                <option value="de">Deutsch (DE)</option>
                <option value="ar">العربية (AR)</option>
                <option value="zh">中文 (ZH)</option>
              </select>
              <select
                value={newLangProf}
                onChange={(e) => setNewLangProf(e.target.value)}
                className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs"
              >
                <option value="native">{t("prof.lang_native", "Native / Bilingual")}</option>
                <option value="advanced">{t("prof.lang_advanced", "Advanced (C1/C2)")}</option>
                <option value="intermediate">{t("prof.lang_intermediate", "Intermediate (B1/B2)")}</option>
                <option value="elementary">{t("prof.lang_elementary", "Elementary (A1/A2)")}</option>
              </select>
              <button
                type="button"
                onClick={() => {
                  setLanguagesSpoken((prev) => [
                    ...prev.filter((l) => l.code !== newLangCode),
                    { code: newLangCode, proficiency: newLangProf },
                  ]);
                }}
                className="rounded-lg border border-zinc-300 bg-zinc-50 px-3 py-1.5 text-xs font-bold text-zinc-800 hover:bg-zinc-100"
              >
                + {t("prof.add_language", "Add Language")}
              </button>
            </div>
          </div>

          {/* Personal Background */}
          <div className="border-t border-zinc-100 pt-5">
            <label className="block text-xs font-bold text-zinc-800 mb-1.5">
              {t("prof.background_label", "Personal Background & Academic Context (Reusable)")}
            </label>
            <textarea
              rows={3}
              value={personalBackground}
              onChange={(e) => setPersonalBackground(e.target.value)}
              placeholder={t(
                "prof.background_placeholder",
                "Optional summary of your educational journey, community context, or goals for reuse across applications..."
              )}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-white font-semibold text-sm flex items-center gap-2 shadow-xs disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              {saving ? t("common.saving", "Saving...") : t("prof.save_identity", "Save Identity Changes")}
            </button>
          </div>
        </form>
      )}

      {/* TAB 2: ACADEMIC HISTORY, COURSES & STANDARDIZED TESTS */}
      {activeTab === "academic" && (
        <div className="space-y-6">
          {/* Institutional Enrollment History */}
          <div className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-xs">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-zinc-100 pb-4">
              <div>
                <h2 className="text-lg font-bold text-zinc-900">
                  {t("prof.history_title", "Institutional Enrollment & Course History")}
                </h2>
                <p className="text-xs text-zinc-500 mt-1">
                  {t(
                    "prof.history_subtitle",
                    "Add all secondary schools, community colleges, and universities attended, plus completed or in-progress courses."
                  )}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowAddEnrollment(!showAddEnrollment)}
                className="px-3.5 py-2 rounded-xl bg-zinc-900 text-white text-xs font-bold flex items-center gap-1.5 self-start sm:self-auto hover:bg-zinc-800"
              >
                <Plus className="w-3.5 h-3.5" /> {t("prof.add_institution", "Add Institution")}
              </button>
            </div>

            {showAddEnrollment && (
              <form
                onSubmit={handleAddEnrollment}
                className="mt-5 p-4 rounded-xl border border-indigo-200 bg-indigo-50/40 space-y-4"
              >
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-indigo-800">
                  {t("prof.add_institution_heading", "Add Secondary School, College, or University")}
                </h3>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="md:col-span-2">
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t(
                        "prof.catalog_link_optional",
                        "Optional: Search Global University Catalog (for university / transfer enrollments)"
                      )}
                    </label>
                    <UniversityAutocomplete
                      value={linkedCatalogInstId}
                      onChange={(id, item) => {
                        setLinkedCatalogInstId(id);
                        if (item) {
                          setInstName(item.official_name);
                          setInstCountry(item.country_code);
                          if (item.institution_type === "community_college") {
                            setInstType("community_college");
                            setInstScale("4");
                            setInstDegree("Associate Degree / Transfer Pathway");
                          } else {
                            setInstType("undergraduate");
                          }
                        }
                      }}
                      placeholder={t("univ.search_placeholder", "Search university, city, or acronym...")}
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-zinc-700 mb-1">
                      {t("prof.inst_name", "School / Institution Name")} *
                    </label>
                    <input
                      type="text"
                      placeholder={t(
                        "prof.inst_name_placeholder",
                        "e.g. Lycée Alexandre Pétion, Collège Canado-Haïtien, UEH..."
                      )}
                      value={instName}
                      onChange={(e) => setInstName(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-zinc-300 bg-white text-sm"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-zinc-700 mb-1">
                      {t("prof.inst_type", "Institution Level")}
                    </label>
                    <select
                      value={instType}
                      onChange={(e) => setInstType(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-zinc-300 bg-white text-sm"
                    >
                      <option value="secondary">{t("prof.inst_type_secondary", "Secondary / High School")}</option>
                      <option value="community_college">
                        {t("prof.inst_type_cc", "Community College / CEGEP / 2-Year")}
                      </option>
                      <option value="undergraduate">
                        {t("prof.inst_type_ug", "University / Four-Year Undergraduate")}
                      </option>
                      <option value="graduate">{t("prof.inst_type_grad", "Graduate University")}</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-zinc-700 mb-1">
                      {t("prof.degree_type", "Diploma / Qualification")}
                    </label>
                    <input
                      type="text"
                      value={instDegree}
                      onChange={(e) => setInstDegree(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-zinc-300 bg-white text-sm"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-zinc-700 mb-1">
                      {t("prof.gpa_scale_label", "Native Grading Scale")}
                    </label>
                    <select
                      value={instScale}
                      onChange={(e) => setInstScale(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-zinc-300 bg-white text-sm"
                    >
                      <option value="20">{t("prof.scale_20", "0–20 (Haitian / French Baccalauréat)")}</option>
                      <option value="4">{t("prof.scale_4", "0–4.0 (US / Canadian GPA)")}</option>
                      <option value="100">{t("prof.scale_100", "0–100 (Percentage)")}</option>
                      <option value="45">{t("prof.scale_45", "24–45 (IB Diploma)")}</option>
                      <option value="5">{t("prof.scale_5", "1.0–5.0 (German / Central European)")}</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-zinc-700 mb-1">
                      {t("prof.gpa_label", "Grade Average / GPA")}
                    </label>
                    <input
                      type="text"
                      value={instGPA}
                      onChange={(e) => setInstGPA(e.target.value)}
                      placeholder={instScale === "20" ? "15.5" : instScale === "100" ? "85" : "3.65"}
                      className="w-full px-3 py-2 rounded-lg border border-zinc-300 bg-white text-sm"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-zinc-700 mb-1">
                      {t("prof.credits_label", "Credits Earned / Units")}
                    </label>
                    <input
                      type="text"
                      value={instCredits}
                      onChange={(e) => setInstCredits(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-zinc-300 bg-white text-sm"
                    />
                  </div>
                </div>

                <label className="inline-flex items-center gap-2 text-xs font-semibold text-zinc-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={instIsCurrent}
                    onChange={(e) => setInstIsCurrent(e.target.checked)}
                  />
                  {t("prof.is_current_inst", "This is my current or most recent institution")}
                </label>

                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowAddEnrollment(false)}
                    className="px-3.5 py-1.5 rounded-lg border border-zinc-300 bg-white text-xs font-semibold"
                  >
                    {t("common.cancel", "Cancel")}
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-bold hover:bg-indigo-700"
                  >
                    {t("prof.save_institution", "Save Institution")}
                  </button>
                </div>
              </form>
            )}

            {/* Enrollments + Courses List */}
            <div className="divide-y divide-zinc-100 mt-4">
              {profile?.enrollments && profile.enrollments.length > 0 ? (
                profile.enrollments.map((enr) => (
                  <div key={enr.id} className="py-4 space-y-3">
                    <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                      <div className="flex items-start gap-3">
                        <div className="w-10 h-10 rounded-xl bg-zinc-100 flex items-center justify-center text-zinc-700 shrink-0">
                          <Building2 className="w-5 h-5" />
                        </div>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h4 className="text-sm font-bold text-zinc-900">{enr.institution_name_manual}</h4>
                            <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-zinc-100 text-zinc-700">
                              {enrollmentTypeLabel(enr.enrollment_type)}
                            </span>
                            {enr.degree_type && (
                              <span className="text-[11px] text-indigo-700 font-medium">{enr.degree_type}</span>
                            )}
                          </div>
                          <p className="text-xs text-zinc-500 mt-0.5">
                            {t("prof.grade_label", "Average")}:{" "}
                            <span className="font-bold text-zinc-800">
                              {enr.cumulative_gpa != null
                                ? `${enr.cumulative_gpa} / ${enr.gpa_scale ?? 4.0}`
                                : t("common.not_provided", "Not provided")}
                            </span>{" "}
                            &bull; {formatNumber(enr.total_credits_earned ?? 0)}{" "}
                            {t("prof.credits_unit", "credits")}
                          </p>
                        </div>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            setOpenCourseEnrollmentId((prev) => (prev === enr.id ? null : enr.id))
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-bold text-indigo-800 hover:bg-indigo-100"
                        >
                          <BookOpen className="w-3.5 h-3.5" />
                          + {t("prof.add_course_btn", "Add Course & Grade")}
                        </button>
                        <span className="text-xs px-2.5 py-1 rounded-full font-medium bg-amber-50 text-amber-800 border border-amber-200">
                          {t("prof.self_reported", "Self-Reported")}
                        </span>
                        <button
                          type="button"
                          aria-label={`Remove ${enr.institution_name_manual}`}
                          onClick={async () => {
                            await deleteEnrollment(enr.id);
                            const reloaded = await fetchProfile();
                            if (reloaded) hydrateFromProfile(reloaded);
                          }}
                          className="rounded-lg border border-zinc-200 p-1.5 text-zinc-400 hover:text-red-700"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* Inline Add Course Form */}
                    {openCourseEnrollmentId === enr.id && (
                      <form
                        onSubmit={(e) => handleAddCourse(e, enr.id)}
                        className="ms-0 md:ms-13 rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 grid grid-cols-1 sm:grid-cols-6 gap-2.5 items-end"
                      >
                        <div>
                          <label className="block text-[10px] font-bold uppercase text-zinc-500 mb-1">
                            {t("prof.course_code", "Course Code")}
                          </label>
                          <input
                            type="text"
                            placeholder="CS 101 / MATH 201"
                            value={courseCode}
                            onChange={(e) => setCourseCode(e.target.value)}
                            className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                          />
                        </div>
                        <div className="sm:col-span-2">
                          <label className="block text-[10px] font-bold uppercase text-zinc-500 mb-1">
                            {t("prof.course_name", "Course Title")} *
                          </label>
                          <input
                            type="text"
                            required
                            placeholder="Calculus I, Intro to Programming..."
                            value={courseName}
                            onChange={(e) => setCourseName(e.target.value)}
                            className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                          />
                        </div>
                        <div>
                          <label className="block text-[10px] font-bold uppercase text-zinc-500 mb-1">
                            {t("prof.course_grade", "Grade")}
                          </label>
                          <input
                            type="text"
                            placeholder="A / 16/20 / 92"
                            value={courseGrade}
                            onChange={(e) => setCourseGrade(e.target.value)}
                            className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                          />
                        </div>
                        <div>
                          <label className="block text-[10px] font-bold uppercase text-zinc-500 mb-1">
                            {t("prof.credits_unit", "Credits")}
                          </label>
                          <input
                            type="number"
                            step="0.5"
                            value={courseCredits}
                            onChange={(e) => setCourseCredits(e.target.value)}
                            className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                          />
                        </div>
                        <div className="flex gap-1.5">
                          <button
                            type="submit"
                            className="flex-1 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
                          >
                            {t("prof.save_course", "Save")}
                          </button>
                          <button
                            type="button"
                            onClick={() => setOpenCourseEnrollmentId(null)}
                            className="rounded-lg border border-zinc-300 bg-white px-2 py-1.5 text-xs"
                          >
                            ×
                          </button>
                        </div>
                      </form>
                    )}

                    {/* Recorded Courses Table */}
                    {enr.courses && enr.courses.length > 0 && (
                      <div className="ms-0 md:ms-13 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                        {enr.courses.map((c) => (
                          <div
                            key={c.id}
                            className="flex items-center justify-between gap-2 rounded-lg border border-zinc-200 bg-zinc-50/70 px-3 py-1.5 text-xs"
                          >
                            <div className="min-w-0">
                              <div className="font-bold text-zinc-900 truncate">
                                {c.course_code ? `${c.course_code}: ` : ""}
                                {c.course_name}
                              </div>
                              <div className="text-[11px] text-zinc-500">
                                {t("prof.course_grade", "Grade")}: <strong>{c.grade || "—"}</strong> •{" "}
                                {c.credit_hours ?? 0} cr
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={async () => {
                                await deleteCourse(c.id);
                                const reloaded = await fetchProfile();
                                if (reloaded) hydrateFromProfile(reloaded);
                              }}
                              className="text-zinc-400 hover:text-red-600"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              ) : (
                <div className="py-8 text-center text-zinc-500 text-xs">
                  {t(
                    "prof.empty_enrollments",
                    'No academic institutions recorded yet. Click "Add Institution" above to add your school or university history.'
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Standardized & Language Proficiency Tests */}
          <div className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-zinc-900">
                  {t("prof.tests_title", "Language Proficiency & Standardized Tests")}
                </h3>
                <p className="text-xs text-zinc-500">
                  {t(
                    "prof.tests_subtitle",
                    "Record TOEFL, IELTS, DELF/DALF, TCF, Duolingo, SAT, ACT, or GRE scores for automatic checklist evaluation."
                  )}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowAddTest((prev) => !prev)}
                className="rounded-xl border border-zinc-300 bg-white px-3 py-1.5 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
              >
                + {t("prof.add_test_btn", "Add Test Score")}
              </button>
            </div>

            {showAddTest && (
              <form
                onSubmit={handleAddTest}
                className="rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end"
              >
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("prof.test_type", "Exam")}
                  </label>
                  <select
                    value={testType}
                    onChange={(e) => setTestType(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                  >
                    <option value="TOEFL">TOEFL iBT</option>
                    <option value="IELTS">IELTS Academic</option>
                    <option value="DELF_DALF">DELF / DALF (B2 / C1)</option>
                    <option value="TCF">TCF / TEF</option>
                    <option value="DET">Duolingo English Test</option>
                    <option value="SAT">SAT</option>
                    <option value="ACT">ACT</option>
                    <option value="GRE">GRE</option>
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("prof.test_score", "Overall Score / Level")} *
                  </label>
                  <input
                    type="text"
                    required
                    placeholder="102 / 7.5 / B2 / 1450"
                    value={testScore}
                    onChange={(e) => setTestScore(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("prof.test_date", "Test Date")}
                  </label>
                  <input
                    type="date"
                    value={testDate}
                    onChange={(e) => setTestDate(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                  />
                </div>
                <button
                  type="submit"
                  className="rounded-lg bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-zinc-800"
                >
                  {t("prof.save_test", "Save Score")}
                </button>
              </form>
            )}

            {profile?.standardized_tests && profile.standardized_tests.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {profile.standardized_tests.map((tst) => (
                  <div
                    key={tst.id}
                    className="flex items-center justify-between rounded-xl border border-zinc-200 bg-zinc-50/70 px-3.5 py-2.5 text-xs"
                  >
                    <div>
                      <div className="font-bold text-zinc-900">{tst.test_type}</div>
                      <div className="text-zinc-600">
                        {t("prof.test_score", "Score")}: <strong>{tst.total_score || "—"}</strong>
                        {tst.test_date ? ` • ${tst.test_date}` : ""}
                      </div>
                    </div>
                    {tst.id && (
                      <button
                        type="button"
                        onClick={async () => {
                          await deleteProfileTest(tst.id as string);
                          const reloaded = await fetchProfile();
                          if (reloaded) hydrateFromProfile(reloaded);
                        }}
                        className="text-zinc-400 hover:text-red-600"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-zinc-500">
                {t("prof.empty_tests", "No standardized or language exams recorded yet.")}
              </p>
            )}
          </div>

          <div className="bg-indigo-50/70 border border-indigo-200 rounded-2xl p-6">
            <div className="flex items-start gap-4">
              <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                <Sparkles className="w-5 h-5" />
              </div>
              <div className="space-y-1">
                <h3 className="text-sm font-bold text-zinc-900">
                  {t("prof.articulation_title", "International & Transfer Credential Reference")}
                </h3>
                <p className="text-xs text-zinc-700 leading-relaxed">
                  {t(
                    "prof.articulation_body",
                    "Review documented credit pathways and credential references for US, Canadian, European, and Haitian/French diplomas."
                  )}
                </p>
                <div className="pt-2">
                  <Link
                    href="/credentials"
                    className="text-xs font-bold text-indigo-700 hover:underline inline-flex items-center gap-1"
                  >
                    {t("prof.articulation_link", "View credential & transfer equivalency tools")}{" "}
                    <ArrowRight className="w-3 h-3" />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: ACADEMIC INTERESTS & PATHWAY */}
      {activeTab === "pathway" && (
        <form
          onSubmit={handleSaveProfile}
          className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-xs space-y-6"
        >
          <div className="border-b border-zinc-100 pb-4">
            <h2 className="text-lg font-bold text-zinc-900">
              {t("prof.pathway_title", "Admissions Pathway, Academic Interests & Target Countries")}
            </h2>
            <p className="text-xs text-zinc-500 mt-1">
              {t(
                "prof.pathway_subtitle",
                "Configure your applicant pathway, target degree level, intended major, and preferred study destinations."
              )}
            </p>
          </div>

          <div className="rounded-2xl border border-indigo-200 bg-indigo-50/50 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-900">
                {t("settings.account_type_label", "Account Type")}
              </span>
              <p className="mt-0.5 text-sm font-extrabold text-zinc-900">
                {(pathwayStatus?.applicant_type || applicantType) === "transfer"
                  ? t("landing.transfer_title", "Transfer Student")
                  : t("landing.fy_title", "First-Year Student")}
              </p>
              <p className="mt-0.5 text-xs text-zinc-600">
                {t(
                  "settings.locked_note",
                  "Your applicant pathway is locked to protect your dedicated Student OS checklists. Use Account Settings if your enrollment history changed."
                )}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setActiveTab("settings")}
              className="shrink-0 rounded-xl border border-indigo-300 bg-white px-3.5 py-2 text-xs font-bold text-indigo-800 hover:bg-indigo-50"
            >
              {t("settings.open_btn", "Manage in Account Settings →")}
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.intended_major", "Intended Field of Study / Primary Major")}
              </label>
              <input
                type="text"
                value={intendedMajor}
                onChange={(e) => setIntendedMajor(e.target.value)}
                placeholder={t("prof.intended_major_placeholder", "e.g. Computer Science, Medicine, Economics...")}
                className="w-full px-3.5 py-2.5 rounded-xl border border-zinc-300 bg-white text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.secondary_interests", "Secondary Academic Interests (comma-separated)")}
              </label>
              <input
                type="text"
                value={secondaryInterestsInput}
                onChange={(e) => setSecondaryInterestsInput(e.target.value)}
                placeholder="Data Science, Public Policy, Mathematics..."
                className="w-full px-3.5 py-2.5 rounded-xl border border-zinc-300 bg-white text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("fin.degree_level", "Target Degree Level")}
              </label>
              <select
                value={degreeLevel}
                onChange={(e) => setDegreeLevel(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-zinc-300 bg-white text-sm"
              >
                <option value="bachelors">{t("fin.degree_bachelors", "Bachelor's / Licence")}</option>
                <option value="associate">{t("univ.deg_associate", "Associate / Diploma")}</option>
                <option value="masters">{t("fin.degree_masters", "Master's")}</option>
                <option value="doctoral">{t("fin.degree_doctoral", "Doctoral / PhD")}</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-zinc-700 mb-1">
                {t("prof.target_term", "Target Enrollment Term")}
              </label>
              <select
                value={intendedTerm}
                onChange={(e) => setIntendedTerm(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-zinc-300 bg-white text-sm"
              >
                <option value="Fall 2027">{t("term.fall_2027", "Fall 2027")}</option>
                <option value="Spring 2028">{t("term.spring_2028", "Spring 2028")}</option>
                <option value="Fall 2028">{t("term.fall_2028", "Fall 2028")}</option>
              </select>
            </div>
          </div>

          {/* Preferred Destination Countries */}
          <div className="border-t border-zinc-100 pt-5 space-y-2.5">
            <label className="block text-xs font-bold text-zinc-800">
              {t("prof.preferred_countries", "Preferred Study Destination Countries")}
            </label>
            <div className="flex flex-wrap gap-2">
              {POPULAR_DESTINATIONS.map((cc) => {
                const selected = preferredCountries.includes(cc);
                return (
                  <button
                    key={cc}
                    type="button"
                    onClick={() =>
                      setPreferredCountries((prev) =>
                        prev.includes(cc) ? prev.filter((item) => item !== cc) : [...prev, cc]
                      )
                    }
                    className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors ${
                      selected
                        ? "border-indigo-600 bg-indigo-600 text-white"
                        : "border-zinc-200 bg-zinc-50 text-zinc-700 hover:bg-zinc-100"
                    }`}
                  >
                    <span>{countryCodeToFlag(cc)}</span>
                    <span>{displayCountryName(cc, cc)}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-white font-semibold text-sm flex items-center gap-2 shadow-xs disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              {saving ? t("common.saving", "Saving...") : t("prof.update_strategy", "Update Strategy")}
            </button>
          </div>
        </form>
      )}

      {/* TAB 4: EXTRACURRICULAR ACTIVITIES & FINANCIAL CONTEXT */}
      {activeTab === "activities_financial" && (
        <div className="space-y-6">
          {/* Extracurricular Activities */}
          <div className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-zinc-100 pb-4">
              <div>
                <h2 className="text-lg font-bold text-zinc-900">
                  {t("prof.activities_title", "Extracurricular Activities, Leadership & Work Experience")}
                </h2>
                <p className="text-xs text-zinc-500 mt-1">
                  {t(
                    "prof.activities_subtitle",
                    "Record clubs, leadership roles, volunteering, employment, research, awards, and community projects once for reuse across applications."
                  )}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowAddActivity((prev) => !prev)}
                className="rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-zinc-800 self-start sm:self-auto"
              >
                + {t("prof.add_activity_btn", "Add Activity")}
              </button>
            </div>

            {showAddActivity && (
              <form
                onSubmit={handleAddActivity}
                className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-4 space-y-3"
              >
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("doc.category_label", "Category")}
                    </label>
                    <select
                      value={actCategory}
                      onChange={(e) => setActCategory(e.target.value)}
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      {ACTIVITY_CATEGORIES.map((cat) => (
                        <option key={cat.id} value={cat.id}>
                          {t(cat.key, cat.fallback)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("prof.act_name_label", "Activity / Project Title")} *
                    </label>
                    <input
                      type="text"
                      required
                      value={actName}
                      onChange={(e) => setActName(e.target.value)}
                      placeholder="Debate Club, STEM Tutoring, Research..."
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("prof.act_org_label", "Organization / School")}
                    </label>
                    <input
                      type="text"
                      value={actOrg}
                      onChange={(e) => setActOrg(e.target.value)}
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("prof.act_role_label", "Position / Leadership Role")}
                    </label>
                    <input
                      type="text"
                      value={actRole}
                      onChange={(e) => setActRole(e.target.value)}
                      placeholder="President, Volunteer Tutor..."
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("prof.act_hours_week", "Hours / Week")}
                    </label>
                    <input
                      type="number"
                      value={actHours}
                      onChange={(e) => setActHours(e.target.value)}
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("prof.act_weeks_year", "Weeks / Year")}
                    </label>
                    <input
                      type="number"
                      value={actWeeks}
                      onChange={(e) => setActWeeks(e.target.value)}
                      className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("prof.act_desc_label", "Impact & Responsibilities")}
                  </label>
                  <textarea
                    rows={2}
                    value={actDesc}
                    onChange={(e) => setActDesc(e.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setShowAddActivity(false)}
                    className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold"
                  >
                    {t("common.cancel", "Cancel")}
                  </button>
                  <button
                    type="submit"
                    className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-bold text-white hover:bg-indigo-700"
                  >
                    {t("prof.save_activity", "Save Activity")}
                  </button>
                </div>
              </form>
            )}

            {profile?.extracurriculars && profile.extracurriculars.length > 0 ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {profile.extracurriculars.map((act) => (
                  <div
                    key={act.id}
                    className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-4 flex items-start justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <span className="inline-block rounded-md bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[10px] font-bold uppercase text-indigo-800">
                        {act.category}
                      </span>
                      <h4 className="text-sm font-bold text-zinc-900">
                        {act.activity_name}
                        {act.role_title ? ` — ${act.role_title}` : ""}
                      </h4>
                      {act.organization && <p className="text-xs text-zinc-600">{act.organization}</p>}
                      {act.description && <p className="text-xs text-zinc-500 leading-relaxed">{act.description}</p>}
                      <p className="text-[11px] text-zinc-400">
                        {act.hours_per_week ?? 0} hrs/wk • {act.weeks_per_year ?? 0} wks/yr
                      </p>
                    </div>
                    {act.id && (
                      <button
                        type="button"
                        onClick={async () => {
                          await deleteProfileActivity(act.id as string);
                          const reloaded = await fetchProfile();
                          if (reloaded) hydrateFromProfile(reloaded);
                        }}
                        className="text-zinc-400 hover:text-red-600"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-zinc-500">
                {t("prof.empty_activities", "No extracurricular activities or awards recorded yet.")}
              </p>
            )}
          </div>

          {/* Privacy-Respecting Financial Context */}
          <form
            onSubmit={handleSaveProfile}
            className="bg-white border border-zinc-200 rounded-2xl p-6 shadow-xs space-y-4"
          >
            <div className="flex items-start gap-3 border-b border-zinc-100 pb-4">
              <div className="w-9 h-9 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 flex items-center justify-center shrink-0">
                <Coins className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-base font-bold text-zinc-900">
                  {t("prof.fin_context_title", "Financial Aid & Planning Context")}
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  {t(
                    "prof.fin_context_subtitle",
                    "Only minimal planning preferences needed for scholarship matching and net-price estimation are collected."
                  )}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("prof.fin_aid_interest", "Scholarship & Financial Aid Interest")}
                </label>
                <select
                  value={financialAidInterest}
                  onChange={(e) => setFinancialAidInterest(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="need_based_and_merit">
                    {t("prof.fin_both", "Need-Based Financial Aid & Merit Scholarships")}
                  </option>
                  <option value="merit_only">{t("prof.fin_merit", "Merit Scholarships Only")}</option>
                  <option value="none">{t("prof.fin_none", "No Financial Aid Needed")}</option>
                  <option value="undecided">{t("prof.fin_undecided", "Undecided")}</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("prof.annual_budget", "Estimated Annual Study Budget (Optional)")}
                </label>
                <input
                  type="number"
                  min="0"
                  value={annualBudgetAmount}
                  onChange={(e) => setAnnualBudgetAmount(e.target.value)}
                  placeholder="e.g. 12000"
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-zinc-700 mb-1">
                  {t("univ.currency_label", "Budget Currency")}
                </label>
                <select
                  value={annualBudgetCurrency}
                  onChange={(e) => setAnnualBudgetCurrency(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="USD">USD ($)</option>
                  <option value="CAD">CAD ($)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                  <option value="CHF">CHF</option>
                  <option value="HTG">HTG (G)</option>
                </select>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
              <Link href="/financial" className="text-xs font-bold text-emerald-700 hover:underline">
                {t("prof.open_scholarship_matcher", "Open Global Scholarship Eligibility Matcher →")}
              </Link>
              <button
                type="submit"
                disabled={saving}
                className="px-5 py-2.5 rounded-xl bg-zinc-900 hover:bg-zinc-800 text-white font-semibold text-sm flex items-center gap-2 disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                {saving ? t("common.saving", "Saving...") : t("prof.save_fin_context", "Save Financial Preferences")}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* TAB 5: ACCOUNT SETTINGS & FORMAL APPLICANT PATHWAY MIGRATION (SECTION 9) */}
      {activeTab === "settings" && (
        <div
          data-testid="pathway-change-section"
          className="bg-white border border-zinc-200 rounded-2xl p-6 sm:p-8 shadow-xs space-y-6"
        >
          <div className="border-b border-zinc-100 pb-4">
            <h2 className="text-lg font-bold text-zinc-900">
              {t("settings.heading", "Account Settings & Applicant Pathway")}
            </h2>
            <p className="text-xs text-zinc-500 mt-1">
              {t(
                "settings.subheading",
                "Review your permanent applicant pathway configuration or request a formal Student OS migration if your enrollment status changed."
              )}
            </p>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <span className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                {t("settings.account_type_label", "Account Type")}
              </span>
              <p
                data-testid="account-settings-pathway-value"
                className="text-xl font-extrabold text-zinc-950"
              >
                {(pathwayStatus?.applicant_type || applicantType) === "transfer"
                  ? t("landing.transfer_title", "Transfer Student")
                  : t("landing.fy_title", "First-Year Student")}
              </p>
              <p className="text-xs text-zinc-600">
                {t("settings.preserved_counts", "Preserved workspaces")}:{" "}
                <strong>{pathwayStatus?.applications_by_pathway?.first_year ?? 0}</strong>{" "}
                {t("common.first_year", "First-Year")} •{" "}
                <strong>{pathwayStatus?.applications_by_pathway?.transfer ?? 0}</strong>{" "}
                {t("common.transfer", "Transfer")}
              </p>
            </div>

            <Link
              href={
                (pathwayStatus?.applicant_type || applicantType) === "transfer"
                  ? "/transfer"
                  : "/first-year"
              }
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-zinc-800"
            >
              <span>{t("settings.open_active_os", "Open Active Student OS")}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {pathwayChangeNotice && (
            <div
              role="status"
              data-testid="pathway-change-feedback"
              className={`rounded-xl border p-4 text-xs space-y-2 ${
                pathwayChangeNotice.kind === "success"
                  ? "border-emerald-200 bg-emerald-50 text-emerald-950"
                  : "border-red-200 bg-red-50 text-red-950"
              }`}
            >
              <p className="font-bold">{pathwayChangeNotice.text}</p>
              {pathwayChangeNotice.newPortal && (
                <Link
                  href={pathwayChangeNotice.newPortal}
                  data-testid="pathway-change-open-new-os-link"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-zinc-800"
                >
                  <span>{t("settings.go_new_os", "Enter Your Updated Student OS")}</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              )}
            </div>
          )}

          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const currentPw: StudentPathway =
                (pathwayStatus?.applicant_type || applicantType) === "transfer"
                  ? "transfer"
                  : "first_year";
              const targetPw: StudentPathway =
                currentPw === "transfer" ? "first_year" : "transfer";
              setChangingPathway(true);
              setPathwayChangeNotice(null);
              try {
                const res = await requestPathwayChange({
                  target_pathway: targetPw,
                  confirm_impact: confirmPathwayImpact,
                  reason: pathwayChangeReason.trim(),
                });
                auth.updateStoredUser({
                  applicantType: res.active_pathway,
                  requiresPathwaySelection: false,
                });
                setApplicantType(res.active_pathway);
                const refreshed = await fetchAccountPathwayStatus();
                if (refreshed) setPathwayStatus(refreshed);
                setConfirmPathwayImpact(false);
                setPathwayChangeReason("");
                setPathwayChangeNotice({
                  kind: "success",
                  text: res.message,
                  newPortal: res.portal_route,
                });
              } catch (err) {
                setPathwayChangeNotice({
                  kind: "error",
                  text:
                    err instanceof Error
                      ? err.message
                      : t("settings.change_error", "Could not change applicant pathway."),
                });
              } finally {
                setChangingPathway(false);
              }
            }}
            className="rounded-2xl border border-amber-200 bg-amber-50/40 p-5 space-y-4"
          >
            <div>
              <h3 className="text-sm font-bold text-zinc-900">
                {(pathwayStatus?.applicant_type || applicantType) === "transfer"
                  ? t("settings.request_switch_to_fy", "Request Pathway Change to First-Year Student")
                  : t("settings.request_switch_to_tr", "Request Pathway Change to Transfer Student")}
              </h3>
              <ul className="mt-2 list-disc pl-5 text-xs text-zinc-700 space-y-1">
                <li>
                  {t(
                    "settings.impact_1",
                    "Switches your active dashboard, navigation bar, and workspace tools to the target Student OS."
                  )}
                </li>
                <li>
                  {t(
                    "settings.impact_2",
                    "Preserves 100% of your Universal Student Profile, saved universities, academic courses, documents, and historical workspaces."
                  )}
                </li>
                <li>
                  {t(
                    "settings.impact_3",
                    "Records an audit entry in your account history so you never lose prior admissions data."
                  )}
                </li>
              </ul>
            </div>

            <div>
              <label
                htmlFor="pathway-change-reason"
                className="block text-xs font-semibold text-zinc-800 mb-1"
              >
                {t("settings.reason_label", "Reason for Applicant Pathway Change")} *
              </label>
              <input
                id="pathway-change-reason"
                data-testid="pathway-change-reason-input"
                type="text"
                required
                minLength={5}
                value={pathwayChangeReason}
                onChange={(e) => setPathwayChangeReason(e.target.value)}
                placeholder={t(
                  "settings.reason_placeholder",
                  "e.g. Enrolled in community college this semester and now applying as a transfer student"
                )}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs text-zinc-900"
              />
            </div>

            <label
              htmlFor="pathway-change-confirm"
              className="flex items-start gap-2.5 text-xs text-zinc-800 cursor-pointer"
            >
              <input
                id="pathway-change-confirm"
                data-testid="pathway-change-confirm-checkbox"
                type="checkbox"
                checked={confirmPathwayImpact}
                onChange={(e) => setConfirmPathwayImpact(e.target.checked)}
                className="mt-0.5 h-4 w-4 rounded border-zinc-300"
              />
              <span>
                {t(
                  "settings.confirm_checkbox",
                  "I understand that changing my applicant pathway switches my active Student OS while preserving all historical profile and application data."
                )}
              </span>
            </label>

            <button
              type="submit"
              data-testid="pathway-change-submit-btn"
              disabled={changingPathway || !confirmPathwayImpact || pathwayChangeReason.trim().length < 5}
              className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
            >
              <span>
                {changingPathway
                  ? t("common.saving", "Updating...")
                  : t("settings.confirm_change_btn", "Confirm Applicant Pathway Change")}
              </span>
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
