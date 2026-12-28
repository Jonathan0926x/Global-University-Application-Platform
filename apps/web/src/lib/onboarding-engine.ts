/**
 * Pure Pathway-Separated Onboarding Workflow, Step Validation, Resume Logic,
 * and Debounced Optimistic-Concurrency Autosave Controller.
 *
 * Kept free of browser/Next.js globals so `node --experimental-strip-types --test`
 * can deterministically test First-Year 8-step navigation, Transfer 9-step navigation,
 * form validation, back/next guards, autosave debounce, failure/retry, and resume logic.
 */

import { isStudentPathway, type StudentPathway } from "./pathway-routing.ts";

export interface OnboardingStepDescriptor {
  stepNumber: number;
  sectionKey: string;
  titleKey: string;
  titleDefault: string;
  subtitleKey: string;
  subtitleDefault: string;
  isMandatory: boolean;
  isReviewStep?: boolean;
}

export const FIRST_YEAR_ONBOARDING_STEPS: OnboardingStepDescriptor[] = [
  {
    stepNumber: 1,
    sectionKey: "personal_info",
    titleKey: "onb.sec.personal_info",
    titleDefault: "Personal Information",
    subtitleKey: "onb.sub.personal_info",
    subtitleDefault: "Legal identity, date of birth, citizenship, residence, and preferred language.",
    isMandatory: true,
  },
  {
    stepNumber: 2,
    sectionKey: "education",
    titleKey: "onb.sec.fy_education",
    titleDefault: "Educational Background",
    subtitleKey: "onb.sub.fy_education",
    subtitleDefault: "Secondary school, international curriculum, and original grading scale.",
    isMandatory: true,
  },
  {
    stepNumber: 3,
    sectionKey: "academic_interests",
    titleKey: "onb.sec.academic_interests",
    titleDefault: "Academic Interests",
    subtitleKey: "onb.sub.academic_interests",
    subtitleDefault: "Intended major (or undecided), degree, entry term, and destination countries.",
    isMandatory: true,
  },
  {
    stepNumber: 4,
    sectionKey: "testing",
    titleKey: "onb.sec.testing",
    titleDefault: "Standardized Testing",
    subtitleKey: "onb.sub.testing",
    subtitleDefault: "Optional SAT, ACT, TOEFL, IELTS, Duolingo, DELF/DALF, or planned test dates.",
    isMandatory: false,
  },
  {
    stepNumber: 5,
    sectionKey: "activities",
    titleKey: "onb.sec.activities",
    titleDefault: "Extracurricular Activities",
    subtitleKey: "onb.sub.activities",
    subtitleDefault: "Clubs, volunteering, work, research, sports, entrepreneurship, and projects.",
    isMandatory: false,
  },
  {
    stepNumber: 6,
    sectionKey: "awards",
    titleKey: "onb.sec.awards",
    titleDefault: "Awards & Achievements",
    subtitleKey: "onb.sub.awards",
    subtitleDefault: "Optional academic honors, competitions, scholarships, and recognitions.",
    isMandatory: false,
  },
  {
    stepNumber: 7,
    sectionKey: "additional_info",
    titleKey: "onb.sec.additional_info",
    titleDefault: "Additional Information",
    subtitleKey: "onb.sub.additional_info",
    subtitleDefault: "Optional academic context or educational circumstances you wish to share.",
    isMandatory: false,
  },
  {
    stepNumber: 8,
    sectionKey: "review",
    titleKey: "onb.sec.review",
    titleDefault: "Review & Complete",
    subtitleKey: "onb.sub.fy_review",
    subtitleDefault: "Verify your First-Year Student Profile and complete onboarding.",
    isMandatory: true,
    isReviewStep: true,
  },
];

export const TRANSFER_ONBOARDING_STEPS: OnboardingStepDescriptor[] = [
  {
    stepNumber: 1,
    sectionKey: "personal_info",
    titleKey: "onb.sec.personal_info",
    titleDefault: "Personal Information",
    subtitleKey: "onb.sub.personal_info",
    subtitleDefault: "Legal identity, date of birth, citizenship, residence, and preferred language.",
    isMandatory: true,
  },
  {
    stepNumber: 2,
    sectionKey: "institutions",
    titleKey: "onb.sec.tr_institutions",
    titleDefault: "Current & Previous Institutions",
    subtitleKey: "onb.sub.tr_institutions",
    subtitleDefault: "Colleges and universities attended, attendance dates, and enrollment status.",
    isMandatory: true,
  },
  {
    stepNumber: 3,
    sectionKey: "academic_performance",
    titleKey: "onb.sec.tr_performance",
    titleDefault: "Academic Performance",
    subtitleKey: "onb.sub.tr_performance",
    subtitleDefault: "Original college GPA & grading scale, credits completed/in-progress, and standing.",
    isMandatory: true,
  },
  {
    stepNumber: 4,
    sectionKey: "coursework",
    titleKey: "onb.sec.tr_coursework",
    titleDefault: "Coursework & Credit History",
    subtitleKey: "onb.sub.tr_coursework",
    subtitleDefault: "Completed and in-progress college courses, credit system, and syllabus readiness.",
    isMandatory: true,
  },
  {
    stepNumber: 5,
    sectionKey: "intended_transfer",
    titleKey: "onb.sec.tr_intended",
    titleDefault: "Intended Transfer",
    subtitleKey: "onb.sub.tr_intended",
    subtitleDefault: "Target transfer major, entry term, destination countries, and desired credits.",
    isMandatory: true,
  },
  {
    stepNumber: 6,
    sectionKey: "testing",
    titleKey: "onb.sec.testing",
    titleDefault: "Standardized Testing",
    subtitleKey: "onb.sub.testing",
    subtitleDefault: "Optional language proficiency or standardized exam scores.",
    isMandatory: false,
  },
  {
    stepNumber: 7,
    sectionKey: "activities",
    titleKey: "onb.sec.tr_activities",
    titleDefault: "Activities & Experience",
    subtitleKey: "onb.sub.tr_activities",
    subtitleDefault: "Employment, internships, research, leadership, community service, and clubs.",
    isMandatory: false,
  },
  {
    stepNumber: 8,
    sectionKey: "awards",
    titleKey: "onb.sec.awards",
    titleDefault: "Awards & Achievements",
    subtitleKey: "onb.sub.awards",
    subtitleDefault: "Optional Dean's List, honors societies, scholarships, and awards.",
    isMandatory: false,
  },
  {
    stepNumber: 9,
    sectionKey: "review",
    titleKey: "onb.sec.review",
    titleDefault: "Review & Complete",
    subtitleKey: "onb.sub.tr_review",
    subtitleDefault: "Verify your Transfer Student Profile and complete onboarding.",
    isMandatory: true,
    isReviewStep: true,
  },
];

export const GRADING_SCALE_OPTIONS = [
  { value: "scale_4", labelKey: "onb.scale.4", fallback: "4.0 GPA Scale", numericMax: 5.0 },
  { value: "scale_5", labelKey: "onb.scale.5", fallback: "5.0 GPA Scale", numericMax: 5.0 },
  { value: "scale_10", labelKey: "onb.scale.10", fallback: "10-Point Scale (0–10)", numericMax: 10.0 },
  { value: "scale_20", labelKey: "onb.scale.20", fallback: "20-Point Scale (0–20 / Baccalauréat)", numericMax: 20.0 },
  { value: "percentage", labelKey: "onb.scale.pct", fallback: "Percentage (0–100%)", numericMax: 100.0 },
  { value: "letter", labelKey: "onb.scale.letter", fallback: "Letter Grades (A–F / A*–E)", numericMax: null },
  { value: "other", labelKey: "onb.scale.other", fallback: "Other Institution-Defined Scale", numericMax: null },
] as const;

export function getOnboardingStepsForPathway(pathway: StudentPathway): OnboardingStepDescriptor[] {
  return pathway === "transfer" ? TRANSFER_ONBOARDING_STEPS : FIRST_YEAR_ONBOARDING_STEPS;
}

export function getOnboardingRouteForPathway(pathway: StudentPathway): string {
  return pathway === "transfer" ? "/onboarding/transfer" : "/onboarding/first-year";
}

export function clampOnboardingStep(pathway: StudentPathway, step: number | null | undefined): number {
  const steps = getOnboardingStepsForPathway(pathway);
  const maxStep = steps.length;
  if (!step || !Number.isFinite(step)) return 1;
  return Math.max(1, Math.min(maxStep, Math.trunc(step)));
}

export function resolveResumeOnboardingStep(params: {
  pathway: StudentPathway;
  savedCurrentStep?: number | null;
  onboardingStatus?: string | null;
  firstIncompleteMandatoryStep?: number | null;
}): number {
  const steps = getOnboardingStepsForPathway(params.pathway);
  if (params.onboardingStatus === "completed") {
    return steps.length;
  }
  if (params.savedCurrentStep && params.savedCurrentStep >= 1 && params.savedCurrentStep <= steps.length) {
    return clampOnboardingStep(params.pathway, params.savedCurrentStep);
  }
  if (params.firstIncompleteMandatoryStep) {
    return clampOnboardingStep(params.pathway, params.firstIncompleteMandatoryStep);
  }
  return 1;
}

export function navigateOnboardingStep(params: {
  pathway: StudentPathway;
  currentStep: number;
  direction: "next" | "back" | number;
}): number {
  const cur = clampOnboardingStep(params.pathway, params.currentStep);
  if (typeof params.direction === "number") {
    return clampOnboardingStep(params.pathway, params.direction);
  }
  if (params.direction === "back") {
    return clampOnboardingStep(params.pathway, cur - 1);
  }
  return clampOnboardingStep(params.pathway, cur + 1);
}

// ============================================================================
// CLIENT-SIDE STEP VALIDATION (MIRRORS BACKEND COMPLETION RULES)
// ============================================================================

export interface StepValidationResult {
  valid: boolean;
  fieldErrors: Record<string, string>;
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export function validatePersonalInfoInput(input: {
  firstName: string;
  lastName: string;
  dateOfBirth: string;
  email: string;
  citizenshipCountry: string;
  residenceCountry: string;
  city: string;
}): StepValidationResult {
  const errs: Record<string, string> = {};
  if (!input.firstName?.trim()) errs.firstName = "onb.err.first_name_req";
  if (!input.lastName?.trim()) errs.lastName = "onb.err.last_name_req";
  if (!input.email?.trim() || !EMAIL_RE.test(input.email.trim())) {
    errs.email = "onb.err.email_req";
  }
  if (!input.dateOfBirth?.trim()) {
    errs.dateOfBirth = "onb.err.dob_req";
  } else {
    const parsed = new Date(`${input.dateOfBirth.trim()}T00:00:00Z`);
    const now = new Date();
    const ageYears = (now.getTime() - parsed.getTime()) / (365.25 * 24 * 3600 * 1000);
    if (Number.isNaN(parsed.getTime()) || parsed >= now || ageYears < 11 || parsed.getUTCFullYear() < 1925) {
      errs.dateOfBirth = "onb.err.dob_invalid";
    }
  }
  if (!input.citizenshipCountry || input.citizenshipCountry.trim().length !== 2) {
    errs.citizenshipCountry = "onb.err.citizenship_req";
  }
  if (!input.residenceCountry || input.residenceCountry.trim().length !== 2) {
    errs.residenceCountry = "onb.err.residence_req";
  }
  if (!input.city?.trim()) {
    errs.city = "onb.err.city_req";
  }
  return { valid: Object.keys(errs).length === 0, fieldErrors: errs };
}

export function validateOriginalScaleGrade(
  scaleType: string,
  reportedValue: string
): string | null {
  if (!scaleType?.trim()) return "onb.err.scale_req";
  const cleanVal = (reportedValue || "").trim();
  if (!cleanVal) return "onb.err.grade_req";

  const opt = GRADING_SCALE_OPTIONS.find((o) => o.value === scaleType);
  if (!opt) return "onb.err.scale_req";
  if (opt.numericMax !== null) {
    const numericToken = cleanVal.split("/")[0].replace("%", "").trim();
    const num = Number(numericToken);
    if (!Number.isFinite(num) || num < 0 || num > opt.numericMax) {
      return "onb.err.grade_range";
    }
  }
  return null;
}

export function validateFirstYearEducationInput(input: {
  schoolName: string;
  schoolCountry: string;
  graduationStatus: string;
  expectedGraduationDate: string;
  actualGraduationDate: string;
  curriculum: string;
  gradingScaleType: string;
  reportedGradeValue: string;
}): StepValidationResult {
  const errs: Record<string, string> = {};
  if (!input.schoolName?.trim()) errs.schoolName = "onb.err.school_name_req";
  if (!input.schoolCountry || input.schoolCountry.trim().length !== 2) {
    errs.schoolCountry = "onb.err.school_country_req";
  }
  if (!input.graduationStatus?.trim()) errs.graduationStatus = "onb.err.grad_status_req";
  if (!input.expectedGraduationDate?.trim() && !input.actualGraduationDate?.trim()) {
    errs.graduationDate = "onb.err.grad_date_req";
  }
  if (!input.curriculum?.trim()) errs.curriculum = "onb.err.curriculum_req";

  const gradeErr = validateOriginalScaleGrade(input.gradingScaleType, input.reportedGradeValue);
  if (gradeErr) errs.reportedGradeValue = gradeErr;

  return { valid: Object.keys(errs).length === 0, fieldErrors: errs };
}

export function validateAcademicInterestsInput(input: {
  intendedMajor: string;
  isMajorUndecided: boolean;
  intendedDegreeLevel: string;
  intendedEntryYear: string | number;
  intendedEntryTerm: string;
  preferredCountries: string[];
}): StepValidationResult {
  const errs: Record<string, string> = {};
  if (!input.isMajorUndecided && !input.intendedMajor?.trim()) {
    errs.intendedMajor = "onb.err.major_req";
  }
  if (!input.intendedDegreeLevel?.trim()) {
    errs.intendedDegreeLevel = "onb.err.degree_req";
  }
  const yr = Number(input.intendedEntryYear);
  if (!Number.isFinite(yr) || yr < 2025 || yr > 2035) {
    errs.intendedEntryYear = "onb.err.entry_year_req";
  }
  if (!input.intendedEntryTerm?.trim()) {
    errs.intendedEntryTerm = "onb.err.entry_term_req";
  }
  if (!Array.isArray(input.preferredCountries) || input.preferredCountries.length === 0) {
    errs.preferredCountries = "onb.err.pref_countries_req";
  }
  return { valid: Object.keys(errs).length === 0, fieldErrors: errs };
}

export function validateTransferPerformanceInput(input: {
  gradingScaleType: string;
  reportedGpaValue: string;
  earnedCredits: string | number;
  creditSystem: string;
  academicStanding: string;
}): StepValidationResult {
  const errs: Record<string, string> = {};
  const gpaErr = validateOriginalScaleGrade(input.gradingScaleType, input.reportedGpaValue);
  if (gpaErr) errs.reportedGpaValue = gpaErr;

  const crStr = String(input.earnedCredits ?? "").trim();
  const crNum = Number(crStr);
  if (!crStr || !Number.isFinite(crNum) || crNum < 0) {
    errs.earnedCredits = "onb.err.tr_credits_req";
  }
  if (!input.creditSystem?.trim()) errs.creditSystem = "onb.err.tr_credit_sys_req";
  if (!input.academicStanding?.trim()) errs.academicStanding = "onb.err.tr_standing_req";

  return { valid: Object.keys(errs).length === 0, fieldErrors: errs };
}

// ============================================================================
// DEBOUNCED AUTOSAVE & DRAFT RECOVERY CONTROLLER
// ============================================================================

export type AutosaveStatus = "idle" | "saving" | "saved" | "error" | "conflict";

export interface AutosaveSnapshotState {
  status: AutosaveStatus;
  lastSavedAt: string | null;
  profileVersion: number | null;
  errorMessage: string | null;
  hasPendingChanges: boolean;
}

export interface AutosaveSaveResult {
  profileVersion: number;
  updatedAt: string;
}

export class OnboardingAutosaveController {
  private debounceMs: number;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private pendingTask: { sectionKey: string; step: number; data: Record<string, unknown> } | null = null;
  private inFlightPromise: Promise<boolean> | null = null;
  private state: AutosaveSnapshotState;
  private saveFn: (params: {
    sectionKey: string;
    step: number;
    data: Record<string, unknown>;
    expectedVersion: number | null;
  }) => Promise<AutosaveSaveResult>;
  private listeners = new Set<(state: AutosaveSnapshotState) => void>();

  constructor(options: {
    debounceMs?: number;
    initialVersion?: number | null;
    initialSavedAt?: string | null;
    saveFn: (params: {
      sectionKey: string;
      step: number;
      data: Record<string, unknown>;
      expectedVersion: number | null;
    }) => Promise<AutosaveSaveResult>;
  }) {
    this.debounceMs = Math.max(50, options.debounceMs ?? 700);
    this.saveFn = options.saveFn;
    this.state = {
      status: options.initialSavedAt ? "saved" : "idle",
      lastSavedAt: options.initialSavedAt ?? null,
      profileVersion: options.initialVersion ?? null,
      errorMessage: null,
      hasPendingChanges: false,
    };
  }

  public getState(): AutosaveSnapshotState {
    return { ...this.state };
  }

  public setServerVersion(version: number, updatedAt?: string | null): void {
    this.state = {
      ...this.state,
      profileVersion: version,
      lastSavedAt: updatedAt ?? this.state.lastSavedAt,
    };
    this.notify();
  }

  public subscribe(listener: (state: AutosaveSnapshotState) => void): () => void {
    this.listeners.add(listener);
    listener(this.getState());
    return () => {
      this.listeners.delete(listener);
    };
  }

  private notify(): void {
    const snap = this.getState();
    for (const fn of this.listeners) {
      fn(snap);
    }
  }

  public scheduleSave(sectionKey: string, step: number, data: Record<string, unknown>): void {
    this.pendingTask = { sectionKey, step, data };
    this.state = { ...this.state, hasPendingChanges: true, errorMessage: null };
    this.notify();

    if (this.timer !== null) {
      clearTimeout(this.timer);
    }
    this.timer = setTimeout(() => {
      this.timer = null;
      void this.flush();
    }, this.debounceMs);
  }

  public async flush(): Promise<boolean> {
    if (this.timer !== null) {
      clearTimeout(this.timer);
      this.timer = null;
    }

    if (this.inFlightPromise) {
      await this.inFlightPromise;
    }

    if (!this.pendingTask) {
      return this.state.status !== "error" && this.state.status !== "conflict";
    }

    const task = this.pendingTask;
    this.pendingTask = null;

    this.state = {
      ...this.state,
      status: "saving",
      errorMessage: null,
    };
    this.notify();

    const exec = (async (): Promise<boolean> => {
      try {
        const res = await this.saveFn({
          sectionKey: task.sectionKey,
          step: task.step,
          data: task.data,
          expectedVersion: this.state.profileVersion,
        });
        this.state = {
          status: "saved",
          lastSavedAt: res.updatedAt,
          profileVersion: res.profileVersion,
          errorMessage: null,
          hasPendingChanges: this.pendingTask !== null,
        };
        this.notify();
        if (this.pendingTask !== null) {
          return await this.flush();
        }
        return true;
      } catch (err) {
        const status = (err as { status?: number })?.status;
        const msg =
          err instanceof Error && err.message
            ? err.message
            : "Could not save changes. Your draft is preserved locally in this form — click Retry.";
        // Restore task so Retry re-sends the latest unsaved draft (unless 409 conflict requires server refresh)
        if (status !== 409 && this.pendingTask === null) {
          this.pendingTask = task;
        }
        this.state = {
          ...this.state,
          status: status === 409 ? "conflict" : "error",
          errorMessage: msg,
          hasPendingChanges: status !== 409,
        };
        this.notify();
        return false;
      } finally {
        this.inFlightPromise = null;
      }
    })();

    this.inFlightPromise = exec;
    return await exec;
  }

  public async retry(): Promise<boolean> {
    return await this.flush();
  }

  public dispose(): void {
    if (this.timer !== null) {
      clearTimeout(this.timer);
      this.timer = null;
    }
    this.listeners.clear();
  }
}

export function assertValidPathwaySelection(value: unknown): StudentPathway {
  if (!isStudentPathway(value)) {
    throw new Error("Invalid applicant pathway: must be 'first_year' or 'transfer'.");
  }
  return value;
}
