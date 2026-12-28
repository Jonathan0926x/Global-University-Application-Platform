/**
 * Pure Applicant Pathway Validation, Post-Auth Redirect, Route Access Control,
 * and Strictly Separated Student OS Navigation Descriptors.
 *
 * Kept free of browser globals so `node:test` can unit-test every rule directly.
 */

export type StudentPathway = "first_year" | "transfer";

export interface RegistrationValidationInput {
  firstName: string;
  lastName: string;
  email: string;
  password: string;
  confirmPassword: string;
  citizenshipCountry: string;
  residenceCountry: string;
  preferredLanguage: string;
  applicantType: string | null | undefined;
  acceptTerms: boolean;
}

export interface RegistrationValidationResult {
  valid: boolean;
  fieldErrors: Partial<Record<keyof RegistrationValidationInput, string>>;
  summaryError?: string;
}

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const WEAK_PASSWORDS = new Set([
  "password",
  "password1",
  "password123",
  "12345678",
  "123456789",
  "qwerty123",
  "uniglobe123",
  "letmein123",
]);

export function evaluatePasswordStrength(password: string): {
  minLength: boolean;
  hasLetter: boolean;
  hasNumberOrSymbol: boolean;
  notCommonWeak: boolean;
  isValid: boolean;
} {
  const minLength = password.length >= 8;
  const hasLetter = /[A-Za-z]/.test(password);
  const hasNumberOrSymbol = /[0-9]|[^A-Za-z0-9\s]/.test(password);
  const notCommonWeak = password.length > 0 && !WEAK_PASSWORDS.has(password.trim().toLowerCase());
  return {
    minLength,
    hasLetter,
    hasNumberOrSymbol,
    notCommonWeak,
    isValid: minLength && hasLetter && hasNumberOrSymbol && notCommonWeak,
  };
}

export function isStudentPathway(value: unknown): value is StudentPathway {
  return value === "first_year" || value === "transfer";
}

export function validateRegistrationInput(
  input: RegistrationValidationInput
): RegistrationValidationResult {
  const fieldErrors: Partial<Record<keyof RegistrationValidationInput, string>> = {};

  if (!isStudentPathway(input.applicantType)) {
    fieldErrors.applicantType =
      "Please select an applicant pathway: First-Year Student or Transfer Student.";
  }
  if (!input.firstName || !input.firstName.trim()) {
    fieldErrors.firstName = "First name is required.";
  }
  if (!input.lastName || !input.lastName.trim()) {
    fieldErrors.lastName = "Last name is required.";
  }
  if (!input.email || !EMAIL_REGEX.test(input.email.trim())) {
    fieldErrors.email = "Please enter a valid email address.";
  }

  const strength = evaluatePasswordStrength(input.password || "");
  if (!strength.minLength) {
    fieldErrors.password = "Password must be at least 8 characters long.";
  } else if (!strength.hasLetter || !strength.hasNumberOrSymbol) {
    fieldErrors.password =
      "Password must include at least one letter and at least one number or symbol.";
  } else if (!strength.notCommonWeak) {
    fieldErrors.password = "Please choose a stronger, less common password.";
  }

  if (!input.confirmPassword || input.password !== input.confirmPassword) {
    fieldErrors.confirmPassword = "Password and Confirm Password do not match.";
  }

  if (!input.citizenshipCountry || input.citizenshipCountry.trim().length < 2) {
    fieldErrors.citizenshipCountry = "Country of citizenship is required.";
  }
  if (!input.residenceCountry || input.residenceCountry.trim().length < 2) {
    fieldErrors.residenceCountry = "Country of residence is required.";
  }
  if (!input.acceptTerms) {
    fieldErrors.acceptTerms =
      "You must accept the Terms of Service and Privacy Policy to create an account.";
  }

  const firstError = Object.values(fieldErrors)[0];
  return {
    valid: Object.keys(fieldErrors).length === 0,
    fieldErrors,
    summaryError: firstError,
  };
}

export function resolvePostAuthRedirect(params: {
  role?: string | null;
  applicantType?: string | null;
  requiresPathwaySelection?: boolean;
  portalRouteFromServer?: string | null;
}): string {
  const role = (params.role || "student").toLowerCase();
  if (role === "admin" || role === "data_verifier") {
    return "/operations";
  }
  if (params.requiresPathwaySelection || !isStudentPathway(params.applicantType)) {
    return "/select-pathway";
  }
  if (params.applicantType === "transfer") {
    return "/transfer";
  }
  return "/first-year";
}

export type RouteAccessOutcome =
  | { decision: "allow" }
  | { decision: "require_auth"; loginHref: string; registerHref: string }
  | { decision: "redirect_select_pathway"; redirectTo: "/select-pathway" }
  | {
      decision: "deny_cross_pathway";
      requiredPathway: StudentPathway;
      userPathway: StudentPathway;
      allowedPortalHref: "/first-year" | "/transfer";
    };

export function evaluatePathwayRouteAccess(params: {
  requiredPathway: StudentPathway;
  isAuthenticated: boolean;
  hasVerifiedToken: boolean;
  role?: string | null;
  applicantType?: string | null;
  requiresPathwaySelection?: boolean;
}): RouteAccessOutcome {
  if (!params.isAuthenticated || !params.hasVerifiedToken) {
    return {
      decision: "require_auth",
      loginHref: "/login",
      registerHref: `/register?pathway=${params.requiredPathway}`,
    };
  }

  const role = (params.role || "student").toLowerCase();
  if (role === "admin" || role === "data_verifier") {
    return { decision: "allow" };
  }

  if (params.requiresPathwaySelection || !isStudentPathway(params.applicantType)) {
    return {
      decision: "redirect_select_pathway",
      redirectTo: "/select-pathway",
    };
  }

  if (params.applicantType !== params.requiredPathway) {
    return {
      decision: "deny_cross_pathway",
      requiredPathway: params.requiredPathway,
      userPathway: params.applicantType,
      allowedPortalHref: params.applicantType === "transfer" ? "/transfer" : "/first-year",
    };
  }

  return { decision: "allow" };
}

export interface PathwayNavItem {
  id: string;
  href: string;
  labelKey: string;
  fallbackLabel: string;
  pathwayScope: "first_year" | "transfer" | "shared";
}

export const FIRST_YEAR_HEADER_NAV: PathwayNavItem[] = [
  {
    id: "fy_dashboard",
    href: "/first-year",
    labelKey: "nav.fy_dashboard",
    fallbackLabel: "First-Year Dashboard",
    pathwayScope: "first_year",
  },
  {
    id: "fy_universities",
    href: "/universities?pathway=first_year",
    labelKey: "nav.fy_discovery",
    fallbackLabel: "University Discovery",
    pathwayScope: "first_year",
  },
  {
    id: "fy_matching",
    href: "/matching",
    labelKey: "nav.fy_matching",
    fallbackLabel: "First-Year Matching",
    pathwayScope: "first_year",
  },
  {
    id: "fy_workspaces",
    href: "/applications",
    labelKey: "nav.fy_workspaces",
    fallbackLabel: "First-Year Workspaces",
    pathwayScope: "first_year",
  },
  {
    id: "fy_essays",
    href: "/applications?tab=essays",
    labelKey: "nav.fy_essays",
    fallbackLabel: "Essays & Personal Statements",
    pathwayScope: "first_year",
  },
  {
    id: "fy_recommendations",
    href: "/recommendations",
    labelKey: "nav.fy_recommendations",
    fallbackLabel: "Recommendations",
    pathwayScope: "first_year",
  },
  {
    id: "fy_financial",
    href: "/financial",
    labelKey: "nav.fy_financial",
    fallbackLabel: "Scholarships & Net Price",
    pathwayScope: "first_year",
  },
  {
    id: "fy_documents",
    href: "/documents",
    labelKey: "nav.fy_documents",
    fallbackLabel: "Document Vault",
    pathwayScope: "first_year",
  },
  {
    id: "fy_counselor",
    href: "/counselor",
    labelKey: "nav.fy_counselor",
    fallbackLabel: "AI Admissions Counselor",
    pathwayScope: "first_year",
  },
  {
    id: "fy_profile",
    href: "/profile",
    labelKey: "nav.profile",
    fallbackLabel: "Student Profile",
    pathwayScope: "shared",
  },
];

export const TRANSFER_HEADER_NAV: PathwayNavItem[] = [
  {
    id: "tr_dashboard",
    href: "/transfer",
    labelKey: "nav.tr_dashboard",
    fallbackLabel: "Transfer Dashboard",
    pathwayScope: "transfer",
  },
  {
    id: "tr_universities",
    href: "/universities?pathway=transfer",
    labelKey: "nav.tr_discovery",
    fallbackLabel: "Transfer University Discovery",
    pathwayScope: "transfer",
  },
  {
    id: "tr_matching",
    href: "/matching",
    labelKey: "nav.tr_matching",
    fallbackLabel: "Transfer Matching",
    pathwayScope: "transfer",
  },
  {
    id: "tr_workspaces",
    href: "/applications",
    labelKey: "nav.tr_workspaces",
    fallbackLabel: "Transfer Workspaces",
    pathwayScope: "transfer",
  },
  {
    id: "tr_credits",
    href: "/transfer#credit-intelligence",
    labelKey: "nav.tr_credits",
    fallbackLabel: "Credit & Equivalency Engine",
    pathwayScope: "transfer",
  },
  {
    id: "tr_transcripts",
    href: "/documents",
    labelKey: "nav.tr_transcripts",
    fallbackLabel: "Document Vault & Syllabi",
    pathwayScope: "transfer",
  },
  {
    id: "tr_recommendations",
    href: "/recommendations",
    labelKey: "nav.tr_recommendations",
    fallbackLabel: "Recommendations",
    pathwayScope: "transfer",
  },
  {
    id: "tr_financial",
    href: "/financial",
    labelKey: "nav.tr_financial",
    fallbackLabel: "Transfer Aid & Scholarships",
    pathwayScope: "transfer",
  },
  {
    id: "tr_counselor",
    href: "/counselor",
    labelKey: "nav.tr_counselor",
    fallbackLabel: "AI Transfer Counselor",
    pathwayScope: "transfer",
  },
  {
    id: "tr_profile",
    href: "/profile",
    labelKey: "nav.profile",
    fallbackLabel: "Student Profile",
    pathwayScope: "shared",
  },
];

export const PUBLIC_VISITOR_NAV: PathwayNavItem[] = [
  {
    id: "public_home",
    href: "/",
    labelKey: "nav.get_started",
    fallbackLabel: "Choose Applicant Pathway",
    pathwayScope: "shared",
  },
  {
    id: "public_universities",
    href: "/universities",
    labelKey: "nav.universities",
    fallbackLabel: "Universities",
    pathwayScope: "shared",
  },
  {
    id: "public_financial",
    href: "/financial",
    labelKey: "nav.financial",
    fallbackLabel: "Scholarships",
    pathwayScope: "shared",
  },
];

export function getNavigationItemsForPathway(
  pathway: StudentPathway | null | undefined,
  isAuthenticatedWithToken: boolean
): PathwayNavItem[] {
  if (!isAuthenticatedWithToken || !isStudentPathway(pathway)) {
    return PUBLIC_VISITOR_NAV;
  }
  return pathway === "transfer" ? TRANSFER_HEADER_NAV : FIRST_YEAR_HEADER_NAV;
}

export interface StudentOsToolDescriptor {
  number: number;
  id: string;
  labelKey: string;
  fallbackLabel: string;
  href: string;
}

export const FIRST_YEAR_OS_TOOLS: StudentOsToolDescriptor[] = [
  { number: 1, id: "fy_tool_dashboard", labelKey: "fy.tool_dashboard", fallbackLabel: "First-Year Dashboard", href: "/first-year" },
  { number: 2, id: "fy_tool_discovery", labelKey: "fy.tool_discovery", fallbackLabel: "Global University Discovery", href: "/universities?pathway=first_year" },
  { number: 3, id: "fy_tool_matching", labelKey: "fy.tool_matching", fallbackLabel: "University Matching", href: "/matching" },
  { number: 4, id: "fy_tool_workspaces", labelKey: "fy.tool_workspaces", fallbackLabel: "First-Year Application Workspaces", href: "/first-year#workspaces" },
  { number: 5, id: "fy_tool_requirements", labelKey: "fy.tool_requirements", fallbackLabel: "Admissions Requirements", href: "/applications?tab=questions" },
  { number: 6, id: "fy_tool_essays", labelKey: "fy.tool_essays", fallbackLabel: "Essays and Personal Statements", href: "/applications?tab=essays" },
  { number: 7, id: "fy_tool_recommendations", labelKey: "fy.tool_recommendations", fallbackLabel: "Recommendation Management", href: "/recommendations" },
  { number: 8, id: "fy_tool_testing", labelKey: "fy.tool_testing", fallbackLabel: "Standardized Testing", href: "/profile?tab=academic" },
  { number: 9, id: "fy_tool_scholarships", labelKey: "fy.tool_scholarships", fallbackLabel: "Scholarships and Financial Aid", href: "/financial" },
  { number: 10, id: "fy_tool_npc", labelKey: "fy.tool_npc", fallbackLabel: "Net Price Calculator", href: "/financial#calculator" },
  { number: 11, id: "fy_tool_deadlines", labelKey: "fy.tool_deadlines", fallbackLabel: "Application Deadlines", href: "/applications?tab=deadlines" },
  { number: 12, id: "fy_tool_documents", labelKey: "fy.tool_documents", fallbackLabel: "Document Preparation", href: "/documents" },
  { number: 13, id: "fy_tool_tracker", labelKey: "fy.tool_tracker", fallbackLabel: "Application Progress Tracker", href: "/applications?tab=review" },
  { number: 14, id: "fy_tool_counselor", labelKey: "fy.tool_counselor", fallbackLabel: "AI Admissions Counselor", href: "/counselor" },
];

export const TRANSFER_OS_TOOLS: StudentOsToolDescriptor[] = [
  { number: 1, id: "tr_tool_dashboard", labelKey: "tr.tool_dashboard", fallbackLabel: "Transfer Dashboard", href: "/transfer" },
  { number: 2, id: "tr_tool_discovery", labelKey: "tr.tool_discovery", fallbackLabel: "Global Transfer University Discovery", href: "/universities?pathway=transfer" },
  { number: 3, id: "tr_tool_matching", labelKey: "tr.tool_matching", fallbackLabel: "Transfer University Matching", href: "/matching" },
  { number: 4, id: "tr_tool_workspaces", labelKey: "tr.tool_workspaces", fallbackLabel: "Transfer Application Workspaces", href: "/transfer#workspaces" },
  { number: 5, id: "tr_tool_credit_eval", labelKey: "tr.tool_credit_eval", fallbackLabel: "Transfer Credit Evaluation", href: "/transfer#credit-intelligence" },
  { number: 6, id: "tr_tool_equivalency", labelKey: "tr.tool_equivalency", fallbackLabel: "Course Equivalency Engine", href: "/transfer#credit-intelligence" },
  { number: 7, id: "tr_tool_transcripts", labelKey: "tr.tool_transcripts", fallbackLabel: "Transcript Management", href: "/documents" },
  { number: 8, id: "tr_tool_syllabi", labelKey: "tr.tool_syllabi", fallbackLabel: "Course Syllabus Management", href: "/transfer#credit-intelligence" },
  { number: 9, id: "tr_tool_prereqs", labelKey: "tr.tool_prereqs", fallbackLabel: "Academic Prerequisite Analysis", href: "/transfer#credit-intelligence" },
  { number: 10, id: "tr_tool_degree_audit", labelKey: "tr.tool_degree_audit", fallbackLabel: "Degree Applicability Audit", href: "/transfer#credit-intelligence" },
  { number: 11, id: "tr_tool_calculator", labelKey: "tr.tool_calculator", fallbackLabel: "Transfer Credit Calculator", href: "/credentials" },
  { number: 12, id: "tr_tool_fin_aid", labelKey: "tr.tool_fin_aid", fallbackLabel: "Financial Aid for Transfer Students", href: "/financial" },
  { number: 13, id: "tr_tool_scholarships", labelKey: "tr.tool_scholarships", fallbackLabel: "Transfer Scholarships", href: "/financial" },
  { number: 14, id: "tr_tool_deadlines", labelKey: "tr.tool_deadlines", fallbackLabel: "Transfer Deadlines", href: "/applications?tab=deadlines" },
  { number: 15, id: "tr_tool_requirements", labelKey: "tr.tool_requirements", fallbackLabel: "Transfer Application Requirements", href: "/applications?tab=questions" },
  { number: 16, id: "tr_tool_counselor", labelKey: "tr.tool_counselor", fallbackLabel: "AI Transfer Counselor", href: "/counselor" },
];
