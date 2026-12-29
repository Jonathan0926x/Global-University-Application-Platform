"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import {
  addCourse,
  addEnrollment,
  addProfileActivity,
  addProfileAward,
  addProfileTest,
  autosaveOnboardingSection,
  completeStudentOnboarding,
  CountryItem,
  deleteCourse,
  deleteEnrollment,
  deleteProfileActivity,
  deleteProfileAward,
  deleteProfileTest,
  fetchCountries,
  fetchProfile,
  reorderProfileActivities,
  StudentProfile,
  updateCourse,
  updateEnrollment,
  updateProfileActivity,
  updateProfileAward,
} from "@/lib/api-client";
import { PathwayRouteGuard } from "@/components/auth/PathwayRouteGuard";
import { AcademicInterestsForm, AcademicInterestsValues } from "@/components/onboarding/AcademicInterestsForm";
import {
  AcademicPerformanceForm,
  TransferAcademicPerformanceValues,
} from "@/components/onboarding/AcademicPerformanceForm";
import { ActivitiesManager } from "@/components/onboarding/ActivitiesManager";
import { AwardsManager } from "@/components/onboarding/AwardsManager";
import { CourseworkManager } from "@/components/onboarding/CourseworkManager";
import { InstitutionHistoryForm } from "@/components/onboarding/InstitutionHistoryForm";
import { OnboardingLayout } from "@/components/onboarding/OnboardingLayout";
import { OnboardingStepNavigation } from "@/components/onboarding/OnboardingStepNavigation";
import { PersonalInfoFormValues, PersonalInformationForm } from "@/components/onboarding/PersonalInformationForm";
import { ProfileReview } from "@/components/onboarding/ProfileReview";
import { StandardizedTestingForm } from "@/components/onboarding/StandardizedTestingForm";
import {
  AutosaveSnapshotState,
  clampOnboardingStep,
  navigateOnboardingStep,
  OnboardingAutosaveController,
  resolveResumeOnboardingStep,
  TRANSFER_ONBOARDING_STEPS,
  validateAcademicInterestsInput,
  validatePersonalInfoInput,
  validateTransferPerformanceInput,
} from "@/lib/onboarding-engine";
import { useI18n } from "@/lib/i18n/context";

function TransferOnboardingWizardContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { t, setLanguage } = useI18n();

  const [loading, setLoading] = useState(true);
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [countries, setCountries] = useState<CountryItem[]>([]);
  const [currentStep, setCurrentStep] = useState<number>(1);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [stepAlert, setStepAlert] = useState<string | null>(null);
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
    residenceCountry: "US",
    city: "",
    preferredLanguage: "en-US",
  });

  // Step 3: Academic Performance
  const [performance, setPerformance] = useState<TransferAcademicPerformanceValues>({
    gradingScaleType: "scale_4",
    gradingScaleLabel: "",
    reportedGpaValue: "",
    earnedCredits: "",
    creditsInProgress: "",
    creditsAttempted: "",
    creditSystem: "semester_hours",
    academicStanding: "good_standing",
    academicHonors: "",
    probationDisclosed: false,
    probationExplanation: "",
    expectedGraduationDate: "",
    mostRecentTerm: "Fall 2026",
  });

  // Step 4: Coursework deferred toggle & explicit 5-state coursework status
  const [importCourseworkLater, setImportCourseworkLater] = useState(false);
  const [courseworkEntryStatus, setCourseworkEntryStatus] = useState<string>("not_entered");

  // Step 5: Intended Transfer (reuses AcademicInterestsForm with pathway="transfer" + desiredTransferableCredits)
  const [intendedTransfer, setIntendedTransfer] = useState<
    AcademicInterestsValues & { desiredTransferableCredits: string }
  >({
    intendedMajor: "",
    isMajorUndecided: false,
    secondaryInterest: "",
    intendedDegreeLevel: "bachelors",
    preferredCountries: ["US", "CA"],
    preferredUniversities: [],
    intendedEntryYear: "2027",
    intendedEntryTerm: "Fall 2027",
    preferredInstructionLanguage: "en",
    desiredTransferableCredits: "",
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
      residenceCountry: (p.country_of_residence || p.country_code || "US").trim(),
      city: p.city || "",
      preferredLanguage: p.preferred_language || "en-US",
    });

    const tp = p.transfer_profile;
    setPerformance({
      gradingScaleType: tp?.grading_scale_type || "scale_4",
      gradingScaleLabel: tp?.grading_scale_label || "",
      reportedGpaValue:
        tp?.reported_gpa_value ||
        (tp?.cumulative_college_gpa != null ? String(tp.cumulative_college_gpa) : ""),
      earnedCredits: tp?.earned_credits != null ? String(tp.earned_credits) : "",
      creditsInProgress: tp?.credits_in_progress != null ? String(tp.credits_in_progress) : "",
      creditsAttempted: tp?.credits_attempted != null ? String(tp.credits_attempted) : "",
      creditSystem: tp?.credit_system || "semester_hours",
      academicStanding: tp?.academic_standing || "good_standing",
      academicHonors: tp?.academic_honors || "",
      probationDisclosed: Boolean(tp?.probation_disclosed),
      probationExplanation: tp?.probation_explanation || "",
      expectedGraduationDate: tp?.expected_graduation_date || "",
      mostRecentTerm: tp?.most_recent_term || "Fall 2026",
    });

    setImportCourseworkLater(Boolean(tp?.import_coursework_later));
    setCourseworkEntryStatus(
      p.completion_report?.coursework_entry_status ||
        tp?.coursework_entry_status ||
        (tp?.import_coursework_later ? "intentionally_deferred" : "not_entered")
    );

    setIntendedTransfer({
      intendedMajor: p.intended_major || tp?.intended_transfer_major || "",
      isMajorUndecided: Boolean(p.is_major_undecided),
      secondaryInterest: (p.secondary_interests || []).join(", "),
      intendedDegreeLevel: p.intended_degree_level || "bachelors",
      preferredCountries:
        p.preferred_countries && p.preferred_countries.length > 0 ? p.preferred_countries : ["US", "CA"],
      preferredUniversities: p.preferred_universities || [],
      intendedEntryYear: p.intended_enrollment_year ? String(p.intended_enrollment_year) : "2027",
      intendedEntryTerm: p.intended_enrollment_term || "Fall 2027",
      preferredInstructionLanguage: p.preferred_instruction_language || "en",
      desiredTransferableCredits:
        tp?.desired_transferable_credits != null ? String(tp.desired_transferable_credits) : "",
    });

    controllerRef.current?.setServerVersion(p.profile_version ?? 1, p.updated_at ?? null);

    if (allowStepOverride) {
      const urlStep = Number(searchParams.get("step") || "");
      if (Number.isFinite(urlStep) && urlStep >= 1 && urlStep <= 9) {
        setCurrentStep(clampOnboardingStep("transfer", urlStep));
      } else {
        const resumeStep = resolveResumeOnboardingStep({
          pathway: "transfer",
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
    perfState = performance,
    cwLater = importCourseworkLater,
    intState = intendedTransfer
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
    if (stepNum === 3) {
      return {
        sectionKey: "academic_performance",
        data: {
          grading_scale_type: perfState.gradingScaleType,
          grading_scale_label: perfState.gradingScaleLabel,
          reported_gpa_value: perfState.reportedGpaValue,
          earned_credits: perfState.earnedCredits !== "" ? Number(perfState.earnedCredits) : null,
          credits_in_progress:
            perfState.creditsInProgress !== "" ? Number(perfState.creditsInProgress) : null,
          credits_attempted:
            perfState.creditsAttempted !== "" ? Number(perfState.creditsAttempted) : null,
          credit_system: perfState.creditSystem,
          academic_standing: perfState.academicStanding,
          academic_honors: perfState.academicHonors || null,
          probation_disclosed: perfState.probationDisclosed,
          probation_explanation: perfState.probationDisclosed
            ? perfState.probationExplanation || null
            : null,
          expected_graduation_date: perfState.expectedGraduationDate || null,
          most_recent_term: perfState.mostRecentTerm || null,
        },
      };
    }
    if (stepNum === 4) {
      return {
        sectionKey: "coursework",
        data: {
          import_coursework_later: cwLater,
          coursework_entry_status: courseworkEntryStatus,
        },
      };
    }
    if (stepNum === 5) {
      return {
        sectionKey: "intended_transfer",
        data: {
          intended_major: intState.isMajorUndecided ? null : intState.intendedMajor,
          is_major_undecided: intState.isMajorUndecided,
          secondary_interests: intState.secondaryInterest
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          intended_degree_level: intState.intendedDegreeLevel,
          preferred_countries: intState.preferredCountries,
          preferred_universities: intState.preferredUniversities,
          intended_enrollment_year: Number(intState.intendedEntryYear) || 2027,
          intended_enrollment_term: intState.intendedEntryTerm,
          preferred_instruction_language: intState.preferredInstructionLanguage,
          desired_transferable_credits:
            intState.desiredTransferableCredits !== ""
              ? Number(intState.desiredTransferableCredits)
              : null,
        },
      };
    }
    return null;
  };

  const validateStep = (stepNum: number): boolean => {
    setStepAlert(null);
    if (stepNum === 1) {
      const res = validatePersonalInfoInput(personal);
      setFieldErrors(res.fieldErrors);
      return res.valid;
    }
    if (stepNum === 2) {
      const collegeCount = (profile?.enrollments || []).filter(
        (e) => e.enrollment_type !== "secondary" && e.enrollment_type !== "high_school"
      ).length;
      if (collegeCount === 0) {
        setStepAlert("onb.err.tr_inst_req");
        return false;
      }
      return true;
    }
    if (stepNum === 3) {
      const res = validateTransferPerformanceInput(performance);
      setFieldErrors(res.fieldErrors);
      return res.valid;
    }
    if (stepNum === 4) {
      const courseCount = (profile?.enrollments || [])
        .filter((e) => e.enrollment_type !== "secondary" && e.enrollment_type !== "high_school")
        .reduce((acc, e) => acc + (e.courses?.length || 0), 0);
      if (
        courseCount === 0 &&
        !importCourseworkLater &&
        courseworkEntryStatus !== "intentionally_deferred" &&
        courseworkEntryStatus !== "unavailable"
      ) {
        setStepAlert("onb.err.tr_coursework_req");
        return false;
      }
      return true;
    }
    if (stepNum === 5) {
      const res = validateAcademicInterestsInput(intendedTransfer);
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
      controllerRef.current?.scheduleSave("testing", nextStepTarget, {
        testing_status: profile.testing_status || "not_specified",
      });
    }
    return (await controllerRef.current?.flush()) ?? true;
  };

  const goToStep = async (targetStep: number, enforceValidation: boolean) => {
    if (enforceValidation && !validateStep(currentStep)) {
      return;
    }
    const clamped = clampOnboardingStep("transfer", targetStep);
    await flushCurrentStep(clamped);
    setFieldErrors({});
    setStepAlert(null);
    setCurrentStep(clamped);
    router.replace(`/onboarding/transfer?step=${clamped}`, { scroll: false });
  };

  const handleCompleteOnboarding = async () => {
    setCompleteError(null);
    setCompleting(true);
    try {
      await flushCurrentStep(9);
      const completed = await completeStudentOnboarding(
        controllerRef.current?.getState().profileVersion
      );
      setProfile(completed);
      router.push("/profile");
    } catch (err) {
      setCompleteError(
        err instanceof Error
          ? err.message
          : "Please complete all mandatory transfer profile sections before finishing."
      );
    } finally {
      setCompleting(false);
    }
  };

  if (loading || !profile) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <div className="flex items-center gap-2 text-sm text-zinc-600">
          <Loader2 className="h-4 w-4 animate-spin text-sky-600" />
          <span>{t("onb.loading_tr_profile", "Loading your Transfer Student Profile...")}</span>
        </div>
      </div>
    );
  }

  const report = profile.completion_report!;

  return (
    <OnboardingLayout
      pathway="transfer"
      steps={TRANSFER_ONBOARDING_STEPS}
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
            const p = buildPayloadForStep(1, next, performance, importCourseworkLater, intendedTransfer);
            if (p && validatePersonalInfoInput(next).valid) {
              controllerRef.current?.scheduleSave(p.sectionKey, 1, p.data);
            }
          }}
        />
      )}

      {currentStep === 2 && (
        <InstitutionHistoryForm
          enrollments={profile.enrollments || []}
          countries={countries}
          validationError={stepAlert}
          onAdd={async (payload) => {
            await addEnrollment(payload);
            setStepAlert(null);
            await reloadLatestFromServer();
          }}
          onUpdate={async (id, patch) => {
            await updateEnrollment(id, patch);
            await reloadLatestFromServer();
          }}
          onDelete={async (id) => {
            await deleteEnrollment(id);
            await reloadLatestFromServer();
          }}
        />
      )}

      {currentStep === 3 && (
        <AcademicPerformanceForm
          values={performance}
          fieldErrors={fieldErrors}
          onChange={(patch) => {
            const next = { ...performance, ...patch };
            setPerformance(next);
            const p = buildPayloadForStep(3, personal, next, importCourseworkLater, intendedTransfer);
            const check = validateTransferPerformanceInput(next);
            if (check.valid) {
              setFieldErrors({});
              if (p) controllerRef.current?.scheduleSave(p.sectionKey, 3, p.data);
            }
          }}
        />
      )}

      {currentStep === 4 && (
        <div className="space-y-4">
          {stepAlert && (
            <div
              role="alert"
              data-testid="coursework-step-error"
              className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs font-medium text-amber-950"
            >
              {t(
                stepAlert,
                "Add at least one college course or check the option to enter your remaining coursework later."
              )}
            </div>
          )}
          <CourseworkManager
            enrollments={profile.enrollments || []}
            defaultCreditSystem={performance.creditSystem}
            importCourseworkLater={importCourseworkLater}
            courseworkEntryStatus={courseworkEntryStatus}
            onToggleImportLater={(checked) => {
              setImportCourseworkLater(checked);
              if (checked) setStepAlert(null);
            }}
            onChangeCourseworkStatus={(cwStatus) => {
              setCourseworkEntryStatus(cwStatus);
              const isDeferred = cwStatus === "intentionally_deferred" || cwStatus === "partially_entered";
              setImportCourseworkLater(isDeferred);
              if (cwStatus !== "not_entered") setStepAlert(null);
              controllerRef.current?.scheduleSave("coursework", 4, {
                coursework_entry_status: cwStatus,
                import_coursework_later: isDeferred,
              });
              void controllerRef.current?.flush();
            }}
            onAddCourse={async (enrollmentId, payload) => {
              await addCourse(enrollmentId, payload);
              setStepAlert(null);
              await reloadLatestFromServer();
            }}
            onUpdateCourse={async (courseId, payload) => {
              await updateCourse(courseId, payload);
              await reloadLatestFromServer();
            }}
            onDeleteCourse={async (courseId) => {
              await deleteCourse(courseId);
              await reloadLatestFromServer();
            }}
          />
        </div>
      )}

      {currentStep === 5 && (
        <div className="space-y-5">
          <AcademicInterestsForm
            pathway="transfer"
            values={intendedTransfer}
            fieldErrors={fieldErrors}
            onChange={(patch) => {
              const next = { ...intendedTransfer, ...patch };
              setIntendedTransfer(next);
              const p = buildPayloadForStep(5, personal, performance, importCourseworkLater, next);
              if (p && validateAcademicInterestsInput(next).valid) {
                controllerRef.current?.scheduleSave(p.sectionKey, 5, p.data);
              }
            }}
          />
          <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4">
            <label htmlFor="desired-transfer-credits" className="block text-xs font-bold text-zinc-800 mb-1">
              {t(
                "onb.tr.desired_credits",
                "Desired Transferable Credits to Apply Toward Target Degree (Optional)"
              )}
            </label>
            <input
              id="desired-transfer-credits"
              data-testid="tr-desired-credits-input"
              type="number"
              min="0"
              step="0.5"
              value={intendedTransfer.desiredTransferableCredits}
              onChange={(e) => {
                const next = { ...intendedTransfer, desiredTransferableCredits: e.target.value };
                setIntendedTransfer(next);
                const p = buildPayloadForStep(5, personal, performance, importCourseworkLater, next);
                if (p && validateAcademicInterestsInput(next).valid) {
                  controllerRef.current?.scheduleSave(p.sectionKey, 5, p.data);
                }
              }}
              placeholder="e.g. 60"
              className="w-full sm:w-56 rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm text-zinc-900"
            />
          </div>
        </div>
      )}

      {currentStep === 6 && (
        <StandardizedTestingForm
          testingStatus={profile.testing_status || "not_specified"}
          tests={profile.standardized_tests || []}
          onChangeTestingStatus={(st) => {
            controllerRef.current?.scheduleSave("testing", 6, { testing_status: st });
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

      {currentStep === 7 && (
        <ActivitiesManager
          activities={profile.extracurriculars || []}
          activitiesStatus={profile.activities_status || report?.activities_status || "not_specified"}
          onChangeActivitiesStatus={(actStatus) => {
            controllerRef.current?.scheduleSave("activities", 7, { activities_status: actStatus });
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

      {currentStep === 8 && (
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

      {currentStep === 9 && report && (
        <ProfileReview
          pathway="transfer"
          profile={profile}
          report={report}
          completing={completing}
          completeError={completeError}
          onJumpToStep={(s) => void goToStep(s, false)}
          onCompleteProfile={() => void handleCompleteOnboarding()}
        />
      )}

      <OnboardingStepNavigation
        pathway="transfer"
        currentStep={currentStep}
        totalSteps={TRANSFER_ONBOARDING_STEPS.length}
        isSaving={autosaveState.status === "saving"}
        isOptionalStep={currentStep >= 6 && currentStep <= 8}
        onBack={() =>
          void goToStep(
            navigateOnboardingStep({ pathway: "transfer", currentStep, direction: "back" }),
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
            navigateOnboardingStep({ pathway: "transfer", currentStep, direction: "next" }),
            true
          )
        }
      />
    </OnboardingLayout>
  );
}

export default function TransferOnboardingPage() {
  return (
    <PathwayRouteGuard requiredPathway="transfer">
      <Suspense
        fallback={
          <div className="flex min-h-[60vh] items-center justify-center text-sm text-zinc-500">
            Loading...
          </div>
        }
      >
        <TransferOnboardingWizardContent />
      </Suspense>
    </PathwayRouteGuard>
  );
}
