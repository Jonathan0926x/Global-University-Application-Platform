"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import {
  addProfileActivity,
  addProfileAward,
  addProfileTest,
  autosaveOnboardingSection,
  completeStudentOnboarding,
  CountryItem,
  deleteProfileActivity,
  deleteProfileAward,
  deleteProfileTest,
  fetchCountries,
  fetchProfile,
  reorderProfileActivities,
  StudentProfile,
  updateProfileActivity,
  updateProfileAward,
} from "@/lib/api-client";
import { PathwayRouteGuard } from "@/components/auth/PathwayRouteGuard";
import { AcademicInterestsForm, AcademicInterestsValues } from "@/components/onboarding/AcademicInterestsForm";
import { ActivitiesManager } from "@/components/onboarding/ActivitiesManager";
import { AdditionalInformationForm, AdditionalInfoValues } from "@/components/onboarding/AdditionalInformationForm";
import { AwardsManager } from "@/components/onboarding/AwardsManager";
import { EducationForm, FirstYearEducationValues } from "@/components/onboarding/EducationForm";
import { OnboardingLayout } from "@/components/onboarding/OnboardingLayout";
import { OnboardingStepNavigation } from "@/components/onboarding/OnboardingStepNavigation";
import { PersonalInfoFormValues, PersonalInformationForm } from "@/components/onboarding/PersonalInformationForm";
import { ProfileReview } from "@/components/onboarding/ProfileReview";
import { StandardizedTestingForm } from "@/components/onboarding/StandardizedTestingForm";
import {
  AutosaveSnapshotState,
  clampOnboardingStep,
  FIRST_YEAR_ONBOARDING_STEPS,
  navigateOnboardingStep,
  OnboardingAutosaveController,
  resolveResumeOnboardingStep,
  validateAcademicInterestsInput,
  validateFirstYearEducationInput,
  validatePersonalInfoInput,
} from "@/lib/onboarding-engine";
import { useI18n } from "@/lib/i18n/context";

function FirstYearOnboardingWizardContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { t, setLanguage } = useI18n();

  const [loading, setLoading] = useState(true);
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [countries, setCountries] = useState<CountryItem[]>([]);
  const [currentStep, setCurrentStep] = useState<number>(1);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [completing, setCompleting] = useState(false);
  const [completeError, setCompleteError] = useState<string | null>(null);
  const [autosaveState, setAutosaveState] = useState<AutosaveSnapshotState>({
    status: "idle",
    lastSavedAt: null,
    profileVersion: null,
    errorMessage: null,
    hasPendingChanges: false,
  });

  // Step 1: Personal Info
  const [personal, setPersonal] = useState<PersonalInfoFormValues>({
    firstName: "",
    middleName: "",
    lastName: "",
    preferredFirstName: "",
    dateOfBirth: "",
    email: "",
    phoneNumber: "",
    citizenshipCountry: "HT",
    residenceCountry: "HT",
    city: "",
    preferredLanguage: "en-US",
  });

  // Step 2: Educational Background
  const [education, setEducation] = useState<FirstYearEducationValues>({
    schoolName: "",
    schoolCountry: "HT",
    schoolCity: "",
    graduationStatus: "currently_enrolled",
    expectedGraduationDate: "2027-06-15",
    actualGraduationDate: "",
    educationSystem: "MENFP Haiti",
    curriculum: "Haitian Baccalauréat (NSIV / Philo)",
    gradingScaleType: "scale_20",
    gradingScaleLabel: "",
    reportedGradeValue: "",
    classRank: "",
    classSize: "",
    transcriptAvailability: "unofficial_ready",
  });

  // Step 3: Academic Interests
  const [interests, setInterests] = useState<AcademicInterestsValues>({
    intendedMajor: "",
    isMajorUndecided: false,
    secondaryInterest: "",
    intendedDegreeLevel: "bachelors",
    preferredCountries: ["CA", "FR"],
    preferredUniversities: [],
    intendedEntryYear: "2027",
    intendedEntryTerm: "Fall 2027",
    preferredInstructionLanguage: "bilingual_en_fr",
  });

  // Step 7: Additional Information
  const [additional, setAdditional] = useState<AdditionalInfoValues>({
    personalCircumstances: "",
    educationalInterruptions: "",
    academicContext: "",
    relevantAchievements: "",
    applicationNotes: "",
  });

  const controllerRef = useRef<OnboardingAutosaveController | null>(null);

  const hydrateState = useCallback((p: StudentProfile, allowStepOverride: boolean) => {
    setProfile(p);
    setPersonal({
      firstName: p.first_name || "",
      middleName: p.middle_name || "",
      lastName: p.last_name || "",
      preferredFirstName: p.preferred_first_name || "",
      dateOfBirth: p.date_of_birth || "",
      email: p.user_email || "",
      phoneNumber: p.phone_number || "",
      citizenshipCountry: (p.country_code || "HT").trim(),
      residenceCountry: (p.country_of_residence || p.country_code || "HT").trim(),
      city: p.city || "",
      preferredLanguage: p.preferred_language || "en-US",
    });

    const fy = p.first_year_profile;
    setEducation({
      schoolName: fy?.secondary_school_name || "",
      schoolCountry: (fy?.secondary_school_country || p.country_of_residence || "HT").trim(),
      schoolCity: fy?.secondary_school_city || "",
      graduationStatus: fy?.graduation_status || "currently_enrolled",
      expectedGraduationDate: fy?.graduation_date || "2027-06-15",
      actualGraduationDate: fy?.actual_graduation_date || "",
      educationSystem: fy?.examination_system || "",
      curriculum: fy?.high_school_curriculum || "Haitian Baccalauréat (NSIV / Philo)",
      gradingScaleType: fy?.grading_scale_type || "scale_20",
      gradingScaleLabel: fy?.grading_scale_label || "",
      reportedGradeValue:
        fy?.reported_grade_value ||
        (fy?.secondary_gpa != null ? String(fy.secondary_gpa) : ""),
      canadianProvince: String(fy?.education_system_details?.province || "ON"),
      classRank: fy?.class_rank != null ? String(fy.class_rank) : "",
      classSize: fy?.class_size != null ? String(fy.class_size) : "",
      transcriptAvailability: fy?.transcript_availability || "unofficial_ready",
    });

    setInterests({
      intendedMajor: p.intended_major || "",
      isMajorUndecided: Boolean(p.is_major_undecided),
      secondaryInterest: (p.secondary_interests || []).join(", "),
      intendedDegreeLevel: p.intended_degree_level || "bachelors",
      preferredCountries:
        p.preferred_countries && p.preferred_countries.length > 0 ? p.preferred_countries : ["CA", "FR"],
      preferredUniversities: p.preferred_universities || [],
      intendedEntryYear: p.intended_enrollment_year ? String(p.intended_enrollment_year) : "2027",
      intendedEntryTerm: p.intended_enrollment_term || "Fall 2027",
      preferredInstructionLanguage: p.preferred_instruction_language || "bilingual_en_fr",
    });

    const add = p.additional_information || {};
    setAdditional({
      personalCircumstances: add.personal_circumstances || "",
      educationalInterruptions: add.educational_interruptions || "",
      academicContext: add.academic_context || "",
      relevantAchievements: add.relevant_achievements || "",
      applicationNotes: add.application_notes || "",
    });

    controllerRef.current?.setServerVersion(p.profile_version ?? 1, p.updated_at ?? null);

    if (allowStepOverride) {
      const urlStep = Number(searchParams.get("step") || "");
      if (Number.isFinite(urlStep) && urlStep >= 1 && urlStep <= 8) {
        setCurrentStep(clampOnboardingStep("first_year", urlStep));
      } else {
        const resumeStep = resolveResumeOnboardingStep({
          pathway: "first_year",
          savedCurrentStep: p.onboarding_current_step,
          onboardingStatus: p.onboarding_status,
          firstIncompleteMandatoryStep: p.completion_report?.missing_required_fields?.[0]?.step_number,
        });
        setCurrentStep(resumeStep);
      }
    }
  }, [searchParams]);

  useEffect(() => {
    const ctrl = new OnboardingAutosaveController({
      debounceMs: 650,
      saveFn: async ({ sectionKey, step, data, expectedVersion }) => {
        const updated = await autosaveOnboardingSection(sectionKey, {
          expected_version: expectedVersion,
          current_step: step,
          data,
        });
        setProfile(updated);
        return {
          profileVersion: updated.profile_version ?? 1,
          updatedAt: updated.updated_at || new Date().toISOString(),
        };
      },
    });
    controllerRef.current = ctrl;
    const unsub = ctrl.subscribe(setAutosaveState);

    async function init() {
      setLoading(true);
      try {
        const [p, cList] = await Promise.all([fetchProfile(), fetchCountries()]);
        setCountries(cList);
        if (p) hydrateState(p, true);
      } finally {
        setLoading(false);
      }
    }
    void init();

    return () => {
      unsub();
      ctrl.dispose();
    };
  }, [hydrateState]);

  const reloadLatestFromServer = async () => {
    const p = await fetchProfile();
    if (p) hydrateState(p, false);
  };

  const buildPayloadForStep = (
    stepNum: number,
    pState = personal,
    eState = education,
    iState = interests,
    aState = additional
  ): { sectionKey: string; data: Record<string, unknown> } | null => {
    if (stepNum === 1) {
      return {
        sectionKey: "personal_info",
        data: {
          first_name: pState.firstName,
          middle_name: pState.middleName,
          last_name: pState.lastName,
          preferred_first_name: pState.preferredFirstName,
          date_of_birth: pState.dateOfBirth || null,
          phone_number: pState.phoneNumber,
          country_code: pState.citizenshipCountry,
          country_of_residence: pState.residenceCountry,
          city: pState.city,
          preferred_language: pState.preferredLanguage,
        },
      };
    }
    if (stepNum === 2) {
      return {
        sectionKey: "education",
        data: {
          secondary_school_name: eState.schoolName,
          secondary_school_country: eState.schoolCountry,
          secondary_school_city: eState.schoolCity,
          graduation_status: eState.graduationStatus,
          graduation_date: eState.expectedGraduationDate || null,
          actual_graduation_date: eState.actualGraduationDate || null,
          examination_system: eState.educationSystem,
          high_school_curriculum: eState.curriculum,
          grading_scale_type: eState.gradingScaleType,
          grading_scale_label: eState.gradingScaleLabel,
          reported_grade_value: eState.reportedGradeValue,
          education_system_details:
            eState.gradingScaleType === "canadian_provincial"
              ? { province: eState.canadianProvince || "ON" }
              : {},
          class_rank: eState.classRank || null,
          class_size: eState.classSize || null,
          transcript_availability: eState.transcriptAvailability,
        },
      };
    }
    if (stepNum === 3) {
      return {
        sectionKey: "academic_interests",
        data: {
          intended_major: iState.isMajorUndecided ? null : iState.intendedMajor,
          is_major_undecided: iState.isMajorUndecided,
          secondary_interests: iState.secondaryInterest
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          intended_degree_level: iState.intendedDegreeLevel,
          preferred_countries: iState.preferredCountries,
          preferred_universities: iState.preferredUniversities,
          intended_enrollment_year: Number(iState.intendedEntryYear) || 2027,
          intended_enrollment_term: iState.intendedEntryTerm,
          preferred_instruction_language: iState.preferredInstructionLanguage,
        },
      };
    }
    if (stepNum === 7) {
      return {
        sectionKey: "additional_info",
        data: {
          personal_circumstances: aState.personalCircumstances,
          educational_interruptions: aState.educationalInterruptions,
          academic_context: aState.academicContext,
          relevant_achievements: aState.relevantAchievements,
          application_notes: aState.applicationNotes,
        },
      };
    }
    return null;
  };

  const validateStep = (stepNum: number): boolean => {
    if (stepNum === 1) {
      const res = validatePersonalInfoInput(personal);
      setFieldErrors(res.fieldErrors);
      return res.valid;
    }
    if (stepNum === 2) {
      const res = validateFirstYearEducationInput({
        ...education,
        educationSystemDetails:
          education.gradingScaleType === "canadian_provincial"
            ? { province: education.canadianProvince || "ON" }
            : {},
      });
      setFieldErrors(res.fieldErrors);
      return res.valid;
    }
    if (stepNum === 3) {
      const res = validateAcademicInterestsInput(interests);
      setFieldErrors(res.fieldErrors);
      return res.valid;
    }
    setFieldErrors({});
    return true;
  };

  const flushCurrentStep = async (nextStepTarget?: number): Promise<boolean> => {
    const payload = buildPayloadForStep(currentStep);
    if (payload) {
      controllerRef.current?.scheduleSave(
        payload.sectionKey,
        nextStepTarget ?? currentStep,
        payload.data
      );
    } else if (nextStepTarget && nextStepTarget !== currentStep && profile) {
      controllerRef.current?.scheduleSave(
        "testing",
        nextStepTarget,
        { testing_status: profile.testing_status || "not_specified" }
      );
    }
    return (await controllerRef.current?.flush()) ?? true;
  };

  const goToStep = async (targetStep: number, enforceValidation: boolean) => {
    if (enforceValidation && !validateStep(currentStep)) {
      return;
    }
    const clamped = clampOnboardingStep("first_year", targetStep);
    await flushCurrentStep(clamped);
    setFieldErrors({});
    setCurrentStep(clamped);
    router.replace(`/onboarding/first-year?step=${clamped}`, { scroll: false });
  };

  const handleCompleteOnboarding = async () => {
    setCompleteError(null);
    setCompleting(true);
    try {
      await flushCurrentStep(8);
      const completed = await completeStudentOnboarding(
        controllerRef.current?.getState().profileVersion
      );
      setProfile(completed);
      router.push("/profile");
    } catch (err) {
      setCompleteError(
        err instanceof Error ? err.message : "Please complete all mandatory sections before finishing."
      );
    } finally {
      setCompleting(false);
    }
  };

  if (loading || !profile) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <div className="flex items-center gap-2 text-sm text-zinc-600">
          <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
          <span>{t("onb.loading_profile", "Loading your First-Year Student Profile...")}</span>
        </div>
      </div>
    );
  }

  const report = profile.completion_report!;

  return (
    <OnboardingLayout
      pathway="first_year"
      steps={FIRST_YEAR_ONBOARDING_STEPS}
      currentStep={currentStep}
      overallPercentage={report?.overall_percentage ?? profile.profile_completion_pct}
      sections={report?.sections}
      autosaveState={autosaveState}
      onSelectStep={(s) => void goToStep(s, false)}
      onRetrySave={() => void controllerRef.current?.retry()}
      onReloadLatest={() => void reloadLatestFromServer()}
    >
      {currentStep === 1 && (
        <PersonalInformationForm
          values={personal}
          countries={countries}
          fieldErrors={fieldErrors}
          onChange={(patch) => {
            const next = { ...personal, ...patch };
            setPersonal(next);
            if (patch.preferredLanguage) {
              setLanguage(patch.preferredLanguage);
            }
            const p = buildPayloadForStep(1, next, education, interests, additional);
            if (p && validatePersonalInfoInput(next).valid) {
              controllerRef.current?.scheduleSave(p.sectionKey, 1, p.data);
            }
          }}
        />
      )}

      {currentStep === 2 && (
        <EducationForm
          values={education}
          countries={countries}
          fieldErrors={fieldErrors}
          onChange={(patch) => {
            const next = { ...education, ...patch };
            setEducation(next);
            const p = buildPayloadForStep(2, personal, next, interests, additional);
            const check = validateFirstYearEducationInput({
              ...next,
              educationSystemDetails:
                next.gradingScaleType === "canadian_provincial"
                  ? { province: next.canadianProvince || "ON" }
                  : {},
            });
            if (check.valid) {
              setFieldErrors({});
              if (p) controllerRef.current?.scheduleSave(p.sectionKey, 2, p.data);
            }
          }}
        />
      )}

      {currentStep === 3 && (
        <AcademicInterestsForm
          pathway="first_year"
          values={interests}
          fieldErrors={fieldErrors}
          onChange={(patch) => {
            const next = { ...interests, ...patch };
            setInterests(next);
            const p = buildPayloadForStep(3, personal, education, next, additional);
            if (p && validateAcademicInterestsInput(next).valid) {
              controllerRef.current?.scheduleSave(p.sectionKey, 3, p.data);
            }
          }}
        />
      )}

      {currentStep === 4 && (
        <StandardizedTestingForm
          testingStatus={profile.testing_status || "not_specified"}
          tests={profile.standardized_tests || []}
          onChangeTestingStatus={(st) => {
            controllerRef.current?.scheduleSave("testing", 4, { testing_status: st });
            void controllerRef.current?.flush();
          }}
          onAddTest={async (item) => {
            await addProfileTest(item);
            await reloadLatestFromServer();
          }}
          onDeleteTest={async (id) => {
            await deleteProfileTest(id);
            await reloadLatestFromServer();
          }}
        />
      )}

      {currentStep === 5 && (
        <ActivitiesManager
          activities={profile.extracurriculars || []}
          activitiesStatus={profile.activities_status || report?.activities_status || "not_specified"}
          onChangeActivitiesStatus={(actStatus) => {
            controllerRef.current?.scheduleSave("activities", 5, { activities_status: actStatus });
            void controllerRef.current?.flush();
          }}
          onAdd={async (item) => {
            await addProfileActivity(item);
            await reloadLatestFromServer();
          }}
          onUpdate={async (id, patch) => {
            await updateProfileActivity(id, patch);
            await reloadLatestFromServer();
          }}
          onDelete={async (id) => {
            await deleteProfileActivity(id);
            await reloadLatestFromServer();
          }}
          onReorder={async (orderedIds) => {
            await reorderProfileActivities(orderedIds);
            await reloadLatestFromServer();
          }}
        />
      )}

      {currentStep === 6 && (
        <AwardsManager
          awards={profile.awards || []}
          onAdd={async (item) => {
            await addProfileAward(item);
            await reloadLatestFromServer();
          }}
          onUpdate={async (id, patch) => {
            await updateProfileAward(id, patch);
            await reloadLatestFromServer();
          }}
          onDelete={async (id) => {
            await deleteProfileAward(id);
            await reloadLatestFromServer();
          }}
        />
      )}

      {currentStep === 7 && (
        <AdditionalInformationForm
          values={additional}
          onChange={(patch) => {
            const next = { ...additional, ...patch };
            setAdditional(next);
            const p = buildPayloadForStep(7, personal, education, interests, next);
            if (p) {
              controllerRef.current?.scheduleSave(p.sectionKey, 7, p.data);
            }
          }}
        />
      )}

      {currentStep === 8 && report && (
        <ProfileReview
          pathway="first_year"
          profile={profile}
          report={report}
          completing={completing}
          completeError={completeError}
          onJumpToStep={(s) => void goToStep(s, false)}
          onCompleteProfile={() => void handleCompleteOnboarding()}
        />
      )}

      <OnboardingStepNavigation
        pathway="first_year"
        currentStep={currentStep}
        totalSteps={FIRST_YEAR_ONBOARDING_STEPS.length}
        isSaving={autosaveState.status === "saving"}
        isOptionalStep={currentStep >= 4 && currentStep <= 7}
        onBack={() =>
          void goToStep(
            navigateOnboardingStep({ pathway: "first_year", currentStep, direction: "back" }),
            false
          )
        }
        onSaveDraft={() => {
          if (validateStep(currentStep)) {
            void flushCurrentStep(currentStep);
          }
        }}
        onNext={() =>
          void goToStep(
            navigateOnboardingStep({ pathway: "first_year", currentStep, direction: "next" }),
            true
          )
        }
      />
    </OnboardingLayout>
  );
}

export default function FirstYearOnboardingPage() {
  return (
    <PathwayRouteGuard requiredPathway="first_year">
      <Suspense
        fallback={
          <div className="flex min-h-[60vh] items-center justify-center text-sm text-zinc-500">
            Loading...
          </div>
        }
      >
        <FirstYearOnboardingWizardContent />
      </Suspense>
    </PathwayRouteGuard>
  );
}
