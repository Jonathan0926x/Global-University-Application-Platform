/**
 * Typed API Client for FastAPI Backend Communication
 */

import { auth } from "./auth";
import {
  ApiConfigurationError,
  getConfiguredApiBaseUrl,
  resolveApiBaseUrl,
} from "./api-config";
import {
  ApplicationCreationError,
  ApplicationCreationErrorCode,
  isValidInstitutionUuid,
  submitApplicationWorkspace,
} from "./application-creation";
import {
  CatalogSearchError,
  isAbortLikeError,
  publicCatalogCache,
  SearchRequestSequencer,
} from "./catalog-search-client";

export {
  ApiConfigurationError,
  ApplicationCreationError,
  CatalogSearchError,
  isAbortLikeError,
  isValidInstitutionUuid,
  publicCatalogCache,
  resolveApiBaseUrl,
  SearchRequestSequencer,
};
export type { ApplicationCreationErrorCode };

const API_BASE_URL = getConfiguredApiBaseUrl();

export interface ExtracurricularActivityItem {
  id?: string;
  category: string;
  activity_name: string;
  organization?: string;
  role_title?: string;
  description?: string;
  start_date?: string;
  end_date?: string;
  is_current?: boolean;
  hours_per_week?: number;
  weeks_per_year?: number;
  achievements?: string;
  leadership_responsibilities?: string;
  display_order?: number;
}

export interface StandardizedTestItem {
  id?: string;
  test_type: string;
  test_name?: string;
  test_date?: string;
  planned_test_date?: string;
  is_planned?: boolean;
  total_score?: string;
  section_scores?: Record<string, unknown>;
  score_reporting_status?: string;
}

export interface StudentAwardItem {
  id?: string;
  award_name: string;
  issuing_organization?: string;
  date_received?: string;
  description?: string;
  recognition_level: string;
  supporting_document_reference?: string;
  display_order?: number;
}

export interface ProfileSectionCompletion {
  section_key: string;
  title_key: string;
  title_default: string;
  step_number: number;
  status: "complete" | "incomplete" | "optional" | string;
  is_mandatory_for_onboarding: boolean;
  completion_percentage: number;
  required_fields: string[];
  completed_required_fields: string[];
  missing_required_fields: string[];
  optional_fields: string[];
  completed_optional_fields: string[];
  validation_errors: string[];
  last_updated_at?: string | null;
}

export interface ProfileCompletionReport {
  pathway: "first_year" | "transfer" | string;
  overall_percentage: number;
  onboarding_status: "not_started" | "in_progress" | "completed" | string;
  onboarding_current_step: number;
  onboarding_completed_at?: string | null;
  can_complete_onboarding: boolean;
  mandatory_missing_count: number;
  missing_required_fields: Array<{
    section_key: string;
    step_number: number;
    field: string;
    message_key: string;
    message_default: string;
  }>;
  sections: ProfileSectionCompletion[];
  recommended_next_action_key: string;
  recommended_next_action_default: string;
  recommended_next_step_number: number;
  profile_version: number;
  last_saved_at?: string | null;
  activities_status?: "not_specified" | "has_activities" | "no_activities" | "prefer_not_to_disclose" | string;
  coursework_entry_status?:
    | "not_entered"
    | "intentionally_deferred"
    | "partially_entered"
    | "completed"
    | "unavailable"
    | string
    | null;
  credit_evaluation_ready?: boolean | null;
  credit_evaluation_readiness_note?: string | null;
}

export interface StudentProfile {
  id: string;
  user_id: string;
  user_email?: string;
  preferred_language?: string;
  first_name: string;
  middle_name?: string;
  last_name: string;
  preferred_first_name?: string;
  preferred_last_name?: string;
  name_format: string;
  full_name_native_script?: string;
  date_of_birth?: string;
  gender?: string;
  pronouns?: string;
  phone_country_code?: string;
  phone_number?: string;
  address_line_1?: string;
  address_line_2?: string;
  city?: string;
  state_province?: string;
  postal_code?: string;
  applicant_type: "first_year" | "transfer" | "graduate" | "both" | "undecided";
  intended_major?: string;
  is_major_undecided?: boolean;
  intended_degree_level?: string;
  intended_enrollment_term?: string;
  intended_enrollment_year?: number;
  country_code?: string;
  country_of_residence?: string;
  residency_status?: string;
  secondary_interests?: string[];
  preferred_countries?: string[];
  preferred_universities?: Array<{
    institution_id?: string | null;
    official_name: string;
    country_code?: string | null;
  }>;
  preferred_instruction_language?: string;
  languages_spoken?: Array<{ code: string; proficiency: string }>;
  personal_background?: string;
  additional_information?: {
    personal_circumstances?: string;
    educational_interruptions?: string;
    academic_context?: string;
    relevant_achievements?: string;
    application_notes?: string;
  };
  testing_status?: "not_specified" | "has_scores" | "planned" | "not_taken" | "not_applicable" | string;
  activities_status?: "not_specified" | "has_activities" | "no_activities" | "prefer_not_to_disclose" | string;
  financial_aid_interest?: string;
  annual_budget_amount?: number | null;
  annual_budget_currency?: string;
  profile_completion_pct: number;
  onboarding_status?: "not_started" | "in_progress" | "completed" | string;
  onboarding_current_step?: number;
  onboarding_completed_at?: string | null;
  section_timestamps?: Record<string, string>;
  profile_version?: number;
  updated_at?: string;
  enrollments?: Array<{
    id: string;
    institution_id?: string;
    institution_name_manual?: string;
    institution_country?: string;
    institution_city?: string;
    enrollment_type: string;
    enrollment_status?: string;
    start_date?: string;
    end_date?: string;
    expected_graduation?: string;
    degree_type?: string;
    major?: string;
    academic_standing?: string;
    cumulative_gpa?: number;
    gpa_scale?: number;
    grading_scale_type?: string;
    reported_gpa_value?: string;
    total_credits_attempted?: number;
    total_credits_earned?: number;
    class_rank?: number;
    class_size?: number;
    is_current_institution?: boolean;
    display_order?: number;
    courses?: Array<{
      id: string;
      enrollment_id?: string;
      course_name: string;
      course_code?: string;
      department?: string;
      description?: string;
      grade?: string;
      credit_hours?: number;
      credit_type?: string;
      status?: string;
      academic_term?: string;
      academic_year?: string;
      syllabus_availability?: string;
    }>;
  }>;
  extracurriculars?: ExtracurricularActivityItem[];
  standardized_tests?: StandardizedTestItem[];
  awards?: StudentAwardItem[];
  first_year_profile?: {
    id?: string;
    secondary_school_name?: string | null;
    secondary_school_country?: string | null;
    secondary_school_city?: string | null;
    graduation_status?: string | null;
    graduation_date?: string | null;
    actual_graduation_date?: string | null;
    high_school_curriculum?: string | null;
    examination_system?: string | null;
    grading_scale_type?: string | null;
    grading_scale_label?: string | null;
    reported_grade_value?: string | null;
    predicted_or_final_results?: string | null;
    secondary_gpa?: number | null;
    secondary_gpa_scale?: number | null;
    subject_grades?: Array<{ subject: string; grade: string; level?: string; scale?: string }>;
    education_system_details?: Record<string, unknown>;
    grade_verification_status?: string;
    class_rank?: number | null;
    class_size?: number | null;
    transcript_availability?: string | null;
    counselor_name?: string | null;
    counselor_email?: string | null;
  } | null;
  transfer_profile?: {
    id?: string;
    current_institution_id?: string | null;
    current_institution_name?: string | null;
    current_institution_country?: string | null;
    previous_institutions?: Array<Record<string, unknown>>;
    academic_standing?: string | null;
    grading_scale_type?: string | null;
    grading_scale_label?: string | null;
    reported_gpa_value?: string | null;
    cumulative_college_gpa?: number | null;
    gpa_scale?: number | null;
    subject_grades?: Array<{ subject: string; grade: string; level?: string; scale?: string }>;
    education_system_details?: Record<string, unknown>;
    grade_verification_status?: string;
    earned_credits?: number | null;
    credits_in_progress?: number | null;
    credits_attempted?: number | null;
    credit_system?: string | null;
    academic_honors?: string | null;
    probation_disclosed?: boolean | null;
    probation_explanation?: string | null;
    expected_graduation_date?: string | null;
    most_recent_term?: string | null;
    desired_transferable_credits?: number | null;
    import_coursework_later?: boolean;
    coursework_entry_status?:
      | "not_entered"
      | "intentionally_deferred"
      | "partially_entered"
      | "completed"
      | "unavailable"
      | string;
    intended_transfer_major?: string | null;
    transcript_status?: string | null;
    syllabus_status?: string | null;
  } | null;
  completion_report?: ProfileCompletionReport | null;
}

export interface Institution {
  id: string;
  official_name: string;
  abbreviation?: string;
  country_code: string;
  state_province?: string;
  city?: string;
  institution_type: string;
  accepts_transfer?: boolean;
  accepts_first_year?: boolean;
}

export interface ApplicationRequirement {
  id: string;
  institution_requirement_id?: string;
  title: string;
  category: "document" | "academic" | "administrative" | "exam" | "financial" | string;
  importance: "required" | "strongly_recommended" | "recommended" | "optional" | "conditional" | "not_accepted" | string;
  status: "completed" | "in_progress" | "pending" | "not_applicable" | "waived" | "needs_verification" | "missing" | string;
  notes?: string;
  satisfied_by_document_id?: string;
  satisfied_by_profile_field?: string;
  auto_matched?: boolean;
  verification_status?: string;
  source_url?: string;
}

export interface ApplicationRouteItem {
  id: string;
  institution_id?: string | null;
  institution_name?: string | null;
  platform_name: string;
  platform_type: string;
  country_code: string;
  applicant_type: string;
  official_url: string;
  international_instructions?: string | null;
  notes?: string | null;
  source_name: string;
  source_url?: string | null;
  verification_status: string;
  confidence_level: string;
  verified_at?: string | null;
  verification_expires_at?: string | null;
  last_health_check_at?: string | null;
  last_health_check_status?: string | null;
  last_health_check_http_code?: number | null;
  pathway_verified?: boolean | null;
  final_redirect_url?: string | null;
  redirect_chain_length?: number | null;
  last_checked_at: string;
  is_active: boolean;
  destination_type?: string | null;
  destination_domain?: string | null;
}

export interface InstitutionRoutingResolution {
  institution_id: string;
  institution_name: string;
  applicant_type: string;
  routing_status: "verified_available" | "needs_verification_only" | "no_verified_destination" | string;
  portal_status?:
    | "verified"
    | "admissions_page_only"
    | "needs_verification"
    | "no_verified_destination"
    | "link_unavailable"
    | string;
  has_verified_destination: boolean;
  destination_domain?: string | null;
  official_website?: string | null;
  admissions_website?: string | null;
  undergraduate_admissions_website?: string | null;
  graduate_admissions_website?: string | null;
  transfer_admissions_website?: string | null;
  international_admissions_website?: string | null;
  fallback_message?: string | null;
  verified_routes: ApplicationRouteItem[];
  needs_verification_routes: ApplicationRouteItem[];
  country_system_routes?: ApplicationRouteItem[];
  excluded_unverified: Array<{ platform_name: string; reason: string; verification_status: string }>;
  notice?: string | null;
}

export interface DeadlineCountdownItem {
  id: string;
  intake_term: string;
  deadline_type: string;
  deadline_date?: string | null;
  days_remaining?: number | null;
  is_passed: boolean;
  is_urgent: boolean;
  verification_status: string;
  source_name: string;
  source_url?: string | null;
  notes?: string | null;
}

export interface StatusHistoryItem {
  id: string;
  from_status?: string | null;
  to_status: string;
  actor_role: string;
  reason?: string | null;
  metadata_json: Record<string, unknown>;
  changed_at: string;
}

export interface EvidenceReviewAuditItem {
  id: string;
  evidence_id: string;
  application_id: string;
  from_review_status?: string | null;
  to_review_status: string;
  action: string;
  actor_role: string;
  actor_email?: string | null;
  rejection_reason_code?: string | null;
  rejection_reason_label?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface SubmissionEvidenceItem {
  id: string;
  application_id: string;
  document_id?: string | null;
  original_filename?: string | null;
  document_sha256?: string | null;
  evidence_type: string;
  external_confirmation_number?: string | null;
  submitted_note?: string | null;
  review_status: "pending" | "accepted" | "rejected" | string;
  rejection_reason_code?: string | null;
  rejection_reason_label?: string | null;
  reviewer_notes?: string | null;
  submitted_at: string;
  reviewed_at?: string | null;
  audit_history?: EvidenceReviewAuditItem[];
}

export interface RejectionReasonOption {
  code: string;
  label: string;
  description: string;
}

export interface AutomatedSweepStatus {
  enabled: boolean;
  interval_seconds: number;
  last_run_at?: string | null;
  last_expired_checked: number;
  last_flagged: number;
  runs_completed: number;
  last_error?: string | null;
}

export interface RouteHealthSummary {
  total_active_routes: number;
  health_check_status: Record<string, number>;
  verification_expired: number;
  verification_expiring_soon_30d: number;
  pathway_verified: number;
  pathway_assumed: number;
  routes_with_redirect_tracking: number;
  automated_sweep?: AutomatedSweepStatus;
}

export interface RoutingQualitySummary {
  total_routes: number;
  verified: number;
  needs_verification: number;
  unverified: number;
  by_method: Record<string, number>;
  auto_verifiable_candidates: number;
  manual_review_remaining: number;
  manually_reviewed_count?: number;
  health?: RouteHealthSummary;
}

export interface RouteHealthCheckItem {
  route_id: string;
  status: string;
  http_code?: number | null;
  final_redirect_url?: string | null;
  redirect_chain_length?: number | null;
  cross_domain_redirect: boolean;
}

export interface ApplicationRouteAuditItem {
  id: string;
  route_id: string;
  from_status?: string | null;
  to_status: string;
  action: string;
  actor_role: string;
  actor_email?: string | null;
  rejection_reason_code?: string | null;
  notes?: string | null;
  checks_json: Record<string, unknown>;
  created_at: string;
}

export interface RoutingQueueItem extends ApplicationRouteItem {
  verification_method?: string | null;
  verification_notes?: string | null;
  institution_website?: string | null;
  trust_checks: Record<string, unknown> & { warnings?: string[]; auto_verifiable?: boolean };
  audits: ApplicationRouteAuditItem[];
}

export interface EvidenceQueueItem extends SubmissionEvidenceItem {
  institution_id: string;
  institution_name: string;
  applicant_type: string;
  application_status: string;
  student_email?: string | null;
  student_name?: string | null;
  file_size_bytes?: number | null;
  file_type?: string | null;
}

export interface EvidenceVaultPreview {
  document_id: string;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  file_sha256: string;
  document_category: string;
  extracted_text?: string | null;
  detected_language?: string | null;
  reviewed_by_role: string;
}

export interface ApplicationWorkspace {
  id: string;
  profile_id?: string;
  institution_id: string;
  applicant_type: "first_year" | "transfer" | "graduate" | string;
  status: string;
  intended_major?: string;
  intended_term?: string;
  academic_year?: string;
  readiness_pct: number;
  notes?: string;
  selected_route_id?: string | null;
  external_portal_url?: string | null;
  external_platform_name?: string | null;
  redirected_at?: string | null;
  student_reported_submitted_at?: string | null;
  submission_confirmed_at?: string | null;
  external_confirmation_number?: string | null;
  submitted_via?: string | null;
  profile_snapshot_version?: number | null;
  profile_snapshot_approved_at?: string | null;
  profile_snapshot_locked?: boolean;
  created_at?: string;
  updated_at?: string;
  institution?: Institution;
  requirements_status: ApplicationRequirement[];
  status_history?: StatusHistoryItem[];
  submission_evidence?: SubmissionEvidenceItem[];
  verified_routes?: ApplicationRouteItem[];
  needs_verification_routes?: ApplicationRouteItem[];
  routing_notice?: string | null;
  destination_action?: StudentDestinationAction | null;
  deadlines?: DeadlineCountdownItem[];
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE_URL}/health`);
  return res.json();
}

export async function fetchProfile(): Promise<StudentProfile | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/profile`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (res.status === 404) return null;
    if (!res.ok) throw new Error("Failed to fetch student profile");
    return res.json();
  } catch {
    return null;
  }
}

export async function createOrUpdateProfile(data: Partial<StudentProfile>): Promise<StudentProfile> {
  const existing = await fetchProfile();
  const method = existing ? "PATCH" : "POST";
  const res = await fetch(`${API_BASE_URL}/profile`, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to save student profile");
  return res.json();
}

export async function addEnrollment(enrollmentData: {
  institution_id?: string;
  institution_name_manual: string;
  institution_country?: string;
  institution_city?: string;
  enrollment_type: string;
  enrollment_status?: string;
  start_date?: string;
  end_date?: string;
  expected_graduation?: string;
  degree_type?: string;
  major?: string;
  academic_standing?: string;
  cumulative_gpa?: number;
  gpa_scale?: number;
  grading_scale_type?: string;
  reported_gpa_value?: string;
  total_credits_attempted?: number;
  total_credits_earned?: number;
  is_current_institution?: boolean;
}) {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/enrollments`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(enrollmentData),
  });
  return parseOnboardingApiResponse(res, "Failed to add enrollment record");
}

export async function deleteEnrollment(enrollmentId: string) {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/enrollments/${enrollmentId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to remove enrollment record");
  return res.json().catch(() => ({ deleted: true }));
}

export async function addCourse(enrollmentId: string, courseData: {
  course_name: string;
  course_code?: string;
  department?: string;
  description?: string;
  credit_hours?: number;
  credit_type?: string;
  grade?: string;
  status?: string;
  academic_term?: string;
  academic_year?: string;
  syllabus_availability?: string;
}) {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/enrollments/${enrollmentId}/courses`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(courseData),
  });
  return parseOnboardingApiResponse(res, "Failed to add course record");
}

export async function deleteCourse(courseId: string) {
  const res = await fetch(`${API_BASE_URL}/profile/courses/${courseId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to remove course record");
  return res.json();
}

export async function addProfileActivity(activity: ExtracurricularActivityItem): Promise<ExtracurricularActivityItem> {
  const res = await fetch(`${API_BASE_URL}/profile/activities`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(activity),
  });
  if (!res.ok) throw new Error("Failed to save extracurricular activity");
  return res.json();
}

export async function deleteProfileActivity(activityId: string) {
  const res = await fetch(`${API_BASE_URL}/profile/activities/${activityId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to remove activity");
  return res.json();
}

export async function addProfileTest(testData: StandardizedTestItem): Promise<StandardizedTestItem> {
  const res = await fetch(`${API_BASE_URL}/profile/tests`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(testData),
  });
  if (!res.ok) throw new Error("Failed to save test score");
  return res.json();
}

export async function deleteProfileTest(testId: string) {
  const res = await fetch(`${API_BASE_URL}/profile/tests/${testId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to remove test score");
  return res.json();
}


export async function fetchInstitutions(filter?: {
  accepts_transfer?: boolean;
  accepts_first_year?: boolean;
}): Promise<Institution[]> {
  const params = new URLSearchParams();
  if (filter?.accepts_transfer !== undefined) {
    params.append("accepts_transfer", String(filter.accepts_transfer));
  }
  if (filter?.accepts_first_year !== undefined) {
    params.append("accepts_first_year", String(filter.accepts_first_year));
  }
  const res = await fetch(`${API_BASE_URL}/institutions?${params.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch institutions");
  return res.json();
}

export async function fetchApplications(applicantType?: string): Promise<ApplicationWorkspace[]> {
  const url = applicantType
    ? `${API_BASE_URL}/applications?applicant_type=${applicantType}`
    : `${API_BASE_URL}/applications`;
  const res = await fetch(url, {
    headers: { ...auth.getAuthHeader() },
  });
  if (res.status === 401 || res.status === 403) return [];
  if (!res.ok) throw new Error("Failed to fetch applications");
  return res.json();
}

export async function createApplication(
  institutionId: string,
  applicantType: "first_year" | "transfer" | "graduate",
  intendedMajor?: string,
  intendedTerm?: string,
  routeId?: string
): Promise<ApplicationWorkspace> {
  const session = auth.getSession();
  const authHeaders = auth.getAuthHeader();
  return submitApplicationWorkspace<ApplicationWorkspace>({
    apiBaseUrl: API_BASE_URL,
    institutionId,
    applicantType,
    intendedMajor,
    intendedTerm,
    routeId,
    authHeaders,
    isAuthenticated: session.isAuthenticated,
    onUnauthorized: () => {
      if (auth.hasRealSession()) {
        auth.clearSession();
      }
    },
  });
}


export interface Citation {
  title: string;
  url: string;
  institution: string;
  verified_at: string;
  summary?: string;
  source_type?: string;
  epistemic_tier?: "official" | "historical" | "ai_interpretation" | "student_vault" | string;
  retrieval_score?: number;
}

export interface WorkflowSuggestion {
  label: string;
  href: string;
  workflow_type: string;
}

export interface EpistemicBreakdown {
  official_facts?: string[];
  historical_facts?: string[];
  ai_interpretation?: string[];
  missing_or_conflicting?: string[];
  student_context_used?: string[];
  context_institution_id?: string | null;
  context_institution_name?: string | null;
  context_applicant_type?: string | null;
  active_topic?: string | null;
  retrieval_stats?: Record<string, unknown>;
  suggested_workflows?: WorkflowSuggestion[];
}

export interface CounselorMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  language: string;
  citations: Citation[];
  epistemic_breakdown?: EpistemicBreakdown | null;
  disclaimer: string;
  created_at: string;
}

export interface CounselorConversation {
  id: string;
  profile_id: string;
  title: string;
  primary_language: string;
  active_institution_id?: string | null;
  active_applicant_type?: string | null;
  active_topic?: string | null;
  created_at: string;
  updated_at: string;
  messages: CounselorMessage[];
}

export interface DocumentVersionItem {
  id: string;
  document_id: string;
  version_number: number;
  original_filename: string;
  file_type: string;
  mime_type: string;
  file_size_bytes: number;
  file_sha256: string;
  storage_backend: string;
  is_encrypted: boolean;
  scan_status: string;
  scan_engine?: string | null;
  scan_details?: string | null;
  scanned_at?: string | null;
  change_notes?: string | null;
  created_at: string;
}

export interface DocumentScanResultItem {
  id: string;
  document_id: string;
  version_number: number;
  scan_status: string;
  scan_engine?: string | null;
  scan_details?: string | null;
  file_sha256: string;
  scanned_at: string;
}

export interface AttachedApplicationUsageItem {
  attachment_id: string;
  application_id: string;
  institution_id?: string | null;
  institution_name: string;
  applicant_type: string;
  approved_version_number: number;
  approved_filename: string;
  is_locked_on_submit: boolean;
  has_newer_master_version: boolean;
  status: string;
  student_confirmed_at: string;
}

export interface DocumentSummary {
  id: string;
  profile_id: string;
  owner_user_id?: string | null;
  original_filename: string;
  display_name?: string | null;
  file_type: string;
  mime_type?: string;
  file_size_bytes: number;
  file_sha256: string;
  storage_backend?: string;
  is_encrypted?: boolean;
  scan_status?: string;
  scan_engine?: string | null;
  scan_details?: string | null;
  scanned_at?: string | null;
  quarantined_at?: string | null;
  detected_language: string;
  document_category: string;
  category_group?: string;
  verification_status?: string;
  expires_at?: string | null;
  institution_id?: string | null;
  institution_name?: string | null;
  current_version_number?: number;
  uploaded_at: string;
  updated_at?: string | null;
  has_extraction: boolean;
  has_translation: boolean;
  is_usable_in_applications?: boolean;
  attached_applications?: AttachedApplicationUsageItem[];
}

export interface DocumentDetail extends DocumentSummary {
  storage_path: string;
  storage_key?: string | null;
  extraction?: {
    id: string;
    extracted_text: string;
    detected_institution?: string;
    detected_qualification?: string;
    detected_grading_scale?: string;
    extracted_data_json: any;
    extraction_confidence: string;
    extraction_warnings: string[];
    extracted_at: string;
  };
  translations: Array<{
    id: string;
    target_language: string;
    translated_text: string;
    translated_data_json: any;
    translation_engine: string;
    translation_confidence: string;
    translation_disclaimer: string;
    is_human_reviewed: boolean;
    human_reviewer_notes?: string;
    translated_at: string;
  }>;
  versions?: DocumentVersionItem[];
  scan_results?: DocumentScanResultItem[];
}

export async function askCounselor(
  message: string,
  language?: string,
  conversationId?: string,
  institutionId?: string,
  applicantType?: string
): Promise<CounselorMessage> {
  const res = await fetch(`${API_BASE_URL}/counselor/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify({
      message,
      language,
      conversation_id: conversationId,
      institution_id: institutionId,
      applicant_type: applicantType,
    }),
  });
  if (!res.ok) throw new Error("Failed to converse with counselor");
  return res.json();
}

export async function fetchCounselorHistory(): Promise<CounselorConversation[]> {
  const res = await fetch(`${API_BASE_URL}/counselor/history`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return [];
  return res.json();
}

export async function deleteCounselorConversation(conversationId: string): Promise<boolean> {
  const res = await fetch(`${API_BASE_URL}/counselor/conversations/${conversationId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  return res.ok;
}

export async function uploadDocument(
  file: File,
  category: string = "transcript"
): Promise<DocumentDetail> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("document_category", category);

  const res = await fetch(`${API_BASE_URL}/documents/upload`, {
    method: "POST",
    headers: {
      ...auth.getAuthHeader(),
    },
    body: formData,
  });
  if (!res.ok) {
    let detail = "Failed to upload document";
    try {
      const errJson = await res.json();
      if (errJson?.detail) detail = String(errJson.detail);
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(detail);
  }
  return res.json();
}

export async function fetchDocuments(): Promise<DocumentSummary[]> {
  const res = await fetch(`${API_BASE_URL}/documents`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return [];
  return res.json();
}

export async function fetchDocumentDetail(documentId: string): Promise<DocumentDetail> {
  const res = await fetch(`${API_BASE_URL}/documents/${documentId}`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to load document details");
  return res.json();
}

export async function translateDocument(
  documentId: string,
  targetLanguage: string = "en-US"
) {
  const res = await fetch(`${API_BASE_URL}/documents/${documentId}/translate`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify({ target_language: targetLanguage }),
  });
  if (!res.ok) throw new Error("Failed to translate document");
  return res.json();
}

// ============================================================================
// Phase 3: Global University Intelligence Engine Types & APIs
// ============================================================================

export interface CountryItem {
  code: string;
  name: string;
  name_local?: string;
  region?: string;
  currency_code?: string;
  primary_languages: string[];
  higher_ed_ministry?: string;
  accreditation_body?: string;
}

export interface InstitutionV3 {
  id: string;
  official_name: string;
  alternative_names: string[];
  abbreviation?: string;
  campus_name?: string;
  is_main_campus: boolean;
  parent_institution_id?: string;
  country_code: string;
  state_province?: string;
  city?: string;
  institution_type: string;
  control_type?: string;
  carnegie_classification?: string;
  official_website?: string;
  admissions_website?: string;
  total_enrollment?: number;
  undergraduate_enrollment?: number;
  acceptance_rate?: number;
  tuition_in_state?: number;
  tuition_out_of_state?: number;
  avg_net_price?: number;
  cost_of_attendance?: number;
  currency?: string;
  ipeds_unit_id?: string;
  ope_id?: string;
  ope6_id?: string;
  ror_id?: string;
  openalex_id?: string;
  accepts_transfer: boolean;
  accepts_first_year: boolean;
  accepts_international: boolean;
  data_completeness_score?: number;
  data_reporting_year?: string;
  primary_source?: string;
  is_verified: boolean;
  last_verified_at?: string;
}

export interface AcademicProgramItem {
  id: string;
  program_name: string;
  degree_level: string;
  degree_type?: string;
  cip_code?: string;
  academic_year?: string;
  verification_status?: string;
}

export interface InstitutionCostItem {
  id: string;
  academic_year: string;
  student_type: string;
  degree_level?: string;
  tuition?: number;
  mandatory_fees?: number;
  room_board?: number;
  books_supplies?: number;
  personal_expenses?: number;
  total_estimated_cost?: number;
  currency?: string;
  is_current: boolean;
  source_url?: string;
  verification_status?: string;
}

export interface DataProvenanceItem {
  id: string;
  entity_type: string;
  entity_id: string;
  field_name?: string;
  source_type: string;
  source_url?: string;
  source_name: string;
  collection_method: string;
  retrieved_at: string;
  verified_at?: string;
  academic_year?: string;
  confidence_level: string;
  data_hash?: string;
  previous_value?: Record<string, any>;
  is_current: boolean;
}

export interface InstitutionDetail extends InstitutionV3 {
  postal_code?: string;
  latitude?: number;
  longitude?: number;
  financial_aid_website?: string;
  international_admissions_website?: string;
  net_price_calculator_url?: string;
  application_portal_url?: string;
  accreditation_status?: string;
  accrediting_body?: string;
  open_admissions?: boolean;
  calendar_system?: string;
  undergrad_application_fee?: number;
  graduate_enrollment?: number;
  student_faculty_ratio?: string;
  sat_math_25?: number;
  sat_math_75?: number;
  sat_ebrw_25?: number;
  sat_ebrw_75?: number;
  act_composite_25?: number;
  act_composite_75?: number;
  gpa_25?: number;
  gpa_75?: number;
  completion_rate_4yr?: number;
  completion_rate_less_4yr?: number;
  retention_rate?: number;
  median_earnings_10yr?: number;
  median_debt?: number;
  pct_international?: number;
  pct_pell?: number;
  student_demographics: Record<string, any>;
  ucas_code?: string;
  external_ids: Record<string, any>;
  programs: AcademicProgramItem[];
  costs: InstitutionCostItem[];
  campuses: InstitutionV3[];
  provenance_summary: DataProvenanceItem[];
}

export interface InstitutionSearchResponse {
  items: InstitutionV3[];
  total: number;
  page: number;
  limit: number;
  page_size?: number;
  total_pages?: number;
  applied_filters?: Record<string, unknown>;
  conflict_detected?: boolean;
  conflict_message?: string | null;
}

export interface CatalogCountryOption {
  code: string;
  iso3?: string | null;
  name: string;
  name_local?: string | null;
  region?: string | null;
  aliases: string[];
  count: number;
}

export interface InstitutionFilterOptions {
  total_institutions: number;
  published_institutions?: number;
  verified_institutions?: number;
  needs_verification_institutions?: number;
  us_institutions: number;
  international_institutions?: number;
  countries: Array<{ code: string; name?: string; count: number }>;
  regions?: Array<{ region: string; count: number }>;
  languages?: string[];
  us_states: string[];
  states_provinces?: Array<{ country_code: string; state_province: string }>;
  institution_types: Array<{ type: string; count: number }>;
  control_types?: Array<{ control: string; count: number }>;
  currencies?: Array<{ currency: string; count: number }>;
  degree_levels?: string[];
}

export interface InstitutionAutocompleteItem {
  id: string;
  official_name: string;
  local_name?: string | null;
  abbreviation?: string | null;
  campus_name?: string | null;
  country_code: string;
  country_name?: string | null;
  state_province?: string | null;
  city?: string | null;
  institution_type: string;
  control_type?: string | null;
  accepts_first_year: boolean;
  accepts_transfer: boolean;
  accepts_international: boolean;
  is_verified: boolean;
  catalog_status: "verified_admissions" | "verified_catalog" | "needs_verification" | "incomplete" | string;
  has_portal_or_admissions_url: boolean;
}

export interface InstitutionAutocompleteResponse {
  items: InstitutionAutocompleteItem[];
  total: number;
  page: number;
  limit: number;
  page_size?: number;
  total_pages?: number;
  has_more: boolean;
  applied_filters?: Record<string, unknown>;
  conflict_detected?: boolean;
  conflict_message?: string | null;
}

export function countryCodeToFlag(code?: string | null): string {
  const clean = (code || "").trim().toUpperCase();
  if (!/^[A-Z]{2}$/.test(clean)) return "🌐";
  return String.fromCodePoint(...[...clean].map((c) => 0x1f1e6 - 65 + c.charCodeAt(0)));
}

export async function fetchCatalogCountries(
  params?: {
    q?: string;
    accepts_first_year?: boolean;
    accepts_transfer?: boolean;
    accepts_international?: boolean;
  },
  options?: { signal?: AbortSignal; bypassCache?: boolean }
): Promise<CatalogCountryOption[]> {
  const qs = new URLSearchParams();
  if (params?.q) qs.append("q", params.q);
  if (params?.accepts_first_year !== undefined) qs.append("accepts_first_year", String(params.accepts_first_year));
  if (params?.accepts_transfer !== undefined) qs.append("accepts_transfer", String(params.accepts_transfer));
  if (params?.accepts_international !== undefined) {
    qs.append("accepts_international", String(params.accepts_international));
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return publicCatalogCache.fetchJson<CatalogCountryOption[]>(
    `${API_BASE_URL}/institutions/countries${suffix}`,
    options
  );
}

export async function autocompleteInstitutions(
  params: {
    q?: string;
    country?: string;
    country_codes?: string | string[];
    institution_ids?: string | string[];
    accepts_first_year?: boolean;
    accepts_transfer?: boolean;
    accepts_international?: boolean;
    page?: number;
    page_size?: number;
    limit?: number;
  },
  options?: { signal?: AbortSignal; bypassCache?: boolean }
): Promise<InstitutionAutocompleteResponse> {
  const qs = new URLSearchParams();
  if (params.q) qs.append("q", params.q);
  const cc = Array.isArray(params.country_codes)
    ? params.country_codes.filter(Boolean).join(",")
    : params.country_codes || params.country;
  if (cc) qs.append("country_codes", cc);
  const instIds = Array.isArray(params.institution_ids)
    ? params.institution_ids.filter(Boolean).join(",")
    : params.institution_ids;
  if (instIds) qs.append("institution_ids", instIds);
  if (params.accepts_first_year !== undefined) qs.append("accepts_first_year", String(params.accepts_first_year));
  if (params.accepts_transfer !== undefined) qs.append("accepts_transfer", String(params.accepts_transfer));
  if (params.accepts_international !== undefined) qs.append("accepts_international", String(params.accepts_international));
  qs.append("page", String(params.page || 1));
  const size = params.page_size || params.limit || 15;
  qs.append("page_size", String(size));

  return publicCatalogCache.fetchJson<InstitutionAutocompleteResponse>(
    `${API_BASE_URL}/institutions/autocomplete?${qs.toString()}`,
    options
  );
}

export async function fetchCountries(): Promise<CountryItem[]> {
  try {
    return await publicCatalogCache.fetchJson<CountryItem[]>(`${API_BASE_URL}/countries`);
  } catch {
    return [];
  }
}

export async function fetchInstitutionFilters(): Promise<InstitutionFilterOptions | null> {
  try {
    return await publicCatalogCache.fetchJson<InstitutionFilterOptions>(`${API_BASE_URL}/institutions/filters`);
  } catch {
    return null;
  }
}

export async function searchInstitutions(
  params: {
    q?: string;
    country?: string;
    country_codes?: string | string[];
    institution_ids?: string | string[];
    region?: string;
    language?: string;
    degree_level?: string;
    state?: string;
    city?: string;
    type?: string;
    control?: string;
    program?: string;
    cip_code?: string;
    delivery_mode?: string;
    accepts_transfer?: boolean;
    accepts_first_year?: boolean;
    accepts_international?: boolean;
    has_verified_portal?: boolean;
    has_deadlines?: boolean;
    open_admissions?: boolean;
    test_policy?: string;
    accreditation_status?: string;
    tuition_min?: number;
    tuition_max?: number;
    include_unreported_tuition?: boolean;
    currency?: string;
    has_financial_aid?: boolean;
    has_scholarships?: boolean;
    enrollment_min?: number;
    enrollment_max?: number;
    size_bucket?: string;
    sort?: string;
    page?: number;
    page_size?: number;
    limit?: number;
  },
  options?: { signal?: AbortSignal; bypassCache?: boolean }
): Promise<InstitutionSearchResponse> {
  const qs = new URLSearchParams();
  if (params.q) qs.append("q", params.q);
  const cc = Array.isArray(params.country_codes)
    ? params.country_codes.filter(Boolean).join(",")
    : params.country_codes || params.country;
  if (cc) qs.append("country_codes", cc);
  const instIds = Array.isArray(params.institution_ids)
    ? params.institution_ids.filter(Boolean).join(",")
    : params.institution_ids;
  if (instIds) qs.append("institution_ids", instIds);
  if (params.region) qs.append("region", params.region);
  if (params.language) qs.append("language", params.language);
  if (params.degree_level) qs.append("degree_level", params.degree_level);
  if (params.state) qs.append("state", params.state);
  if (params.city) qs.append("city", params.city);
  if (params.type) qs.append("type", params.type);
  if (params.control) qs.append("control", params.control);
  if (params.program) qs.append("program", params.program);
  if (params.cip_code) qs.append("cip_code", params.cip_code);
  if (params.delivery_mode) qs.append("delivery_mode", params.delivery_mode);
  if (params.accepts_transfer !== undefined) qs.append("accepts_transfer", String(params.accepts_transfer));
  if (params.accepts_first_year !== undefined) qs.append("accepts_first_year", String(params.accepts_first_year));
  if (params.accepts_international !== undefined) qs.append("accepts_international", String(params.accepts_international));
  if (params.has_verified_portal !== undefined) qs.append("has_verified_portal", String(params.has_verified_portal));
  if (params.has_deadlines !== undefined) qs.append("has_deadlines", String(params.has_deadlines));
  if (params.open_admissions !== undefined) qs.append("open_admissions", String(params.open_admissions));
  if (params.test_policy) qs.append("test_policy", params.test_policy);
  if (params.accreditation_status) qs.append("accreditation_status", params.accreditation_status);
  if (params.tuition_min !== undefined) qs.append("tuition_min", String(params.tuition_min));
  if (params.tuition_max !== undefined) qs.append("tuition_max", String(params.tuition_max));
  if (params.include_unreported_tuition) qs.append("include_unreported_tuition", "true");
  if (params.currency) qs.append("currency", params.currency);
  if (params.has_financial_aid !== undefined) qs.append("has_financial_aid", String(params.has_financial_aid));
  if (params.has_scholarships !== undefined) qs.append("has_scholarships", String(params.has_scholarships));
  if (params.enrollment_min !== undefined) qs.append("enrollment_min", String(params.enrollment_min));
  if (params.enrollment_max !== undefined) qs.append("enrollment_max", String(params.enrollment_max));
  if (params.size_bucket) qs.append("size_bucket", params.size_bucket);
  if (params.sort) qs.append("sort", params.sort);
  qs.append("page", String(params.page || 1));
  const size = params.page_size || params.limit || 24;
  qs.append("page_size", String(size));

  return publicCatalogCache.fetchJson<InstitutionSearchResponse>(
    `${API_BASE_URL}/institutions/search?${qs.toString()}`,
    options
  );
}

export async function fetchInstitutionDetail(id: string): Promise<InstitutionDetail> {
  return publicCatalogCache.fetchJson<InstitutionDetail>(`${API_BASE_URL}/institutions/${id}`);
}

export async function fetchInstitutionProvenance(id: string): Promise<DataProvenanceItem[]> {
  const res = await fetch(`${API_BASE_URL}/institutions/${id}/provenance`);
  if (!res.ok) return [];
  return res.json();
}

// ============================================================================
// Phase 3 Milestone 3: Global Admissions Requirements Intelligence Engine
// ============================================================================

export interface RequirementConditionItem {
  id: string;
  condition_type: string;
  condition_field: string;
  condition_operator: string;
  condition_value: any;
  result_importance: string;
  explanation?: string;
}

export interface InstitutionRequirementItem {
  id: string;
  institution_id: string;
  program_id?: string;
  program_name_filter?: string;
  cip_code?: string;
  applicant_type: string;
  importance: string;
  requirement_type: string;
  requirement_subtype?: string;
  category: string;
  title: string;
  description?: string;
  institution_specific_notes?: string;
  quantity?: number;
  minimum_value?: string;
  maximum_value?: string;
  fee_amount?: number;
  fee_currency?: string;
  fee_waiver_available?: boolean;
  academic_year: string;
  source_name: string;
  source_type: string;
  source_url: string;
  verified_at?: string;
  confidence_level: string;
  verification_status: string;
  conditions: RequirementConditionItem[];
}

export interface DeadlineItem {
  id: string;
  institution_id: string;
  program_name_filter?: string;
  applicant_type: string;
  deadline_type: string;
  intake_term: string;
  deadline_date?: string;
  deadline_time?: string;
  timezone?: string;
  is_firm: boolean;
  notification_date?: string;
  academic_year: string;
  notes?: string;
  days_remaining?: number;
  is_past?: boolean;
  source_name: string;
  source_url: string;
  verified_at?: string;
  verification_status: string;
  confidence_level: string;
}

export interface CountryQualificationItem {
  id: string;
  country_code: string;
  qualification_name: string;
  qualification_type: string;
  grading_scale?: string;
  passing_threshold?: string;
  equivalency_notes?: string;
  recognition_rules: Record<string, any>;
  source_name: string;
  source_url: string;
  verified_at?: string;
  verification_status: string;
}

export interface InstitutionAdmissionsSummary {
  institution_id: string;
  official_name: string;
  country_code: string;
  academic_year: string;
  has_verified_requirements: boolean;
  coverage_notice?: string;
  admissions_website?: string;
  application_portal_url?: string;
  net_price_calculator_url?: string;
  open_admissions?: boolean;
  undergrad_application_fee?: number;
  requirements: InstitutionRequirementItem[];
  deadlines: DeadlineItem[];
  country_qualifications: CountryQualificationItem[];
}

export interface ChecklistItemEvaluation {
  requirement_id: string;
  title: string;
  category: string;
  requirement_type: string;
  program_name_filter?: string;
  original_importance: string;
  effective_importance: string;
  status: string;
  explanation?: string;
  minimum_value?: string;
  maximum_value?: string;
  satisfied_by_document_id?: string;
  satisfied_by_profile_field?: string;
  matched_evidence: string[];
  missing_items: string[];
  auto_matched: boolean;
  source_name: string;
  source_url: string;
  verified_at?: string;
  verification_status: string;
}

export interface DynamicChecklistResponse {
  institution_id: string;
  official_name: string;
  country_code: string;
  applicant_type: string;
  is_international_for_target?: boolean;
  intended_major?: string;
  academic_year: string;
  has_verified_requirements: boolean;
  eligibility_status: string;
  readiness_pct: number;
  summary_notice?: string;
  completed_requirements: ChecklistItemEvaluation[];
  missing_documents: ChecklistItemEvaluation[];
  outstanding_prerequisites: ChecklistItemEvaluation[];
  other_requirements: ChecklistItemEvaluation[];
  not_applicable_requirements: ChecklistItemEvaluation[];
  eligibility_concerns: string[];
  upcoming_deadlines: DeadlineItem[];
  next_actions: string[];
  applicable_qualifications: CountryQualificationItem[];
}

export async function fetchInstitutionRequirements(
  id: string,
  params?: { applicant_type?: string; major?: string; academic_year?: string }
): Promise<InstitutionAdmissionsSummary | null> {
  try {
    const qs = new URLSearchParams();
    if (params?.applicant_type) qs.append("applicant_type", params.applicant_type);
    if (params?.major) qs.append("major", params.major);
    if (params?.academic_year) qs.append("academic_year", params.academic_year);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await fetch(`${API_BASE_URL}/institutions/${id}/requirements${suffix}`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function fetchPersonalizedChecklist(
  id: string,
  params?: { applicant_type?: string; major?: string; academic_year?: string }
): Promise<DynamicChecklistResponse | null> {
  if (!auth.getSession().isAuthenticated) return null;
  try {
    const qs = new URLSearchParams();
    if (params?.applicant_type) qs.append("applicant_type", params.applicant_type);
    if (params?.major) qs.append("major", params.major);
    if (params?.academic_year) qs.append("academic_year", params.academic_year);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    const res = await fetch(`${API_BASE_URL}/institutions/${id}/checklist${suffix}`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function refreshApplicationChecklist(applicationId: string): Promise<ApplicationWorkspace | null> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/refresh-checklist`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return null;
  return res.json();
}

// ============================================================================
// Phase 3 Milestone 4: 3-Tier Transfer Articulation & Credit Intelligence
// ============================================================================

export interface EvaluatedCourseResult {
  student_course_id?: string;
  source_institution_name?: string;
  source_course_code: string;
  source_course_name: string;
  original_credits?: number;
  original_credit_system: string;
  normalized_semester_credits?: number;
  credits_transferable: number;
  equivalency_tier?: number | null;
  tier_label: string;
  equivalency_type: string;
  confidence_score: number;
  target_course_code?: string;
  target_course_name?: string;
  applicability_bucket: string;
  satisfies_major_requirement: boolean;
  satisfies_ge_requirement: boolean;
  ge_category?: string;
  satisfies_prerequisite: boolean;
  elective_only: boolean;
  is_duplicate: boolean;
  requires_syllabus: boolean;
  syllabus_document_id?: string;
  supporting_evidence: string;
  disclaimer: string;
  source_name?: string;
  source_url?: string;
  verified_at?: string;
}

export interface DegreeApplicabilitySummary {
  target_institution_id: string;
  target_institution_name: string;
  intended_major?: string;
  total_courses_evaluated: number;
  officially_verified_count: number;
  historically_observed_count: number;
  ai_predicted_count: number;
  unverified_course_count: number;
  missing_syllabus_count: number;
  duplicate_course_count: number;
  total_original_credits_by_system: Record<string, number>;
  normalized_semester_credits_attempted: number;
  officially_transferable_credits: number;
  potentially_transferable_credits: number;
  unverified_credits: number;
  major_applicable_credits: number;
  ge_applicable_credits: number;
  elective_only_credits: number;
  non_applicable_or_duplicate_credits: number;
  ge_areas_satisfied: string[];
  major_prerequisites_satisfied: string[];
  major_prerequisites_remaining: string[];
  warnings: string[];
  disclaimer: string;
  evaluated_courses: EvaluatedCourseResult[];
}

export async function fetchTransferProfileSummary(
  targetInstitutionId: string,
  intendedMajor?: string
): Promise<DegreeApplicabilitySummary | null> {
  try {
    const qs = new URLSearchParams({ target_institution_id: targetInstitutionId });
    if (intendedMajor) qs.append("intended_major", intendedMajor);
    const res = await fetch(`${API_BASE_URL}/transfer/profile-summary?${qs.toString()}`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function evaluateCourseEquivalency(payload: {
  source_institution_id?: string;
  source_course_code: string;
  source_course_name: string;
  source_description?: string;
  source_learning_outcomes?: string[];
  source_credits?: number;
  source_credit_system?: string;
  target_institution_id: string;
  intended_major?: string;
}): Promise<EvaluatedCourseResult | null> {
  const res = await fetch(`${API_BASE_URL}/transfer/equivalencies/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return null;
  return res.json();
}

export async function attachSyllabusToCourse(
  courseId: string,
  documentId: string
) {
  const res = await fetch(`${API_BASE_URL}/transfer/courses/${courseId}/attach-syllabus`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify({ document_id: documentId }),
  });
  if (!res.ok) throw new Error("Failed to attach syllabus to course");
  return res.json();
}

// --- Milestone 5: Four-Dimensional Explainable Matching Engine Types & APIs ---

export type FactorStatus =
  | "verified_match"
  | "partial_match"
  | "potential_concern"
  | "insufficient_information"
  | "not_applicable";

export type MatchCategory = "reach" | "target" | "likely" | "insufficient_data";

export interface MatchFactor {
  name: string;
  status: FactorStatus;
  score_impact?: number | null;
  detail: string;
  source_name?: string | null;
  source_url?: string | null;
  verified_at?: string | null;
}

export interface DimensionEvaluation {
  key: "academic" | "financial" | "readiness" | "transfer";
  label: string;
  score: number;
  weight_configured: number;
  weight_applied: number;
  status: FactorStatus;
  summary: string;
  factors: MatchFactor[];
}

export interface InstitutionMatchSummaryInfo {
  id: string;
  official_name: string;
  country_code: string;
  state_province?: string | null;
  city?: string | null;
  institution_type: string;
  control_type?: string | null;
  acceptance_rate?: number | null;
  tuition_in_state?: number | null;
  tuition_out_of_state?: number | null;
  avg_net_price?: number | null;
  cost_of_attendance?: number | null;
  currency?: string | null;
  total_enrollment?: number | null;
  official_website?: string | null;
  admissions_website?: string | null;
  application_portal_url?: string | null;
  primary_source?: string | null;
  last_verified_at?: string | null;
}

export interface UniversityMatchRecommendation {
  id: string;
  institution_id: string;
  institution: InstitutionMatchSummaryInfo;
  applicant_type: string;
  intended_major?: string | null;
  match_category: MatchCategory;
  composite_score: number;
  score_academic: number;
  score_financial: number;
  score_readiness: number;
  score_transfer: number;
  data_confidence_score: number;
  calculation_formula: string;
  dimensions: DimensionEvaluation[];
  positive_factors: string[];
  missing_information: string[];
  unsatisfied_requirements: string[];
  financial_concerns: string[];
  transfer_uncertainties: string[];
  upcoming_deadlines: Array<Record<string, unknown>>;
  sources: Array<Record<string, unknown>>;
  estimated_net_cost?: number | null;
  published_tuition?: number | null;
  estimated_living_expenses?: number | null;
  cost_basis?: string | null;
  cost_is_estimated: boolean;
  is_saved_by_student: boolean;
  is_dismissed: boolean;
  disclaimer: string;
  computed_at: string;
}

export interface MatchingPreferences {
  id: string;
  profile_id: string;
  preferred_countries: string[];
  preferred_states_provinces: string[];
  preferred_institution_types: string[];
  preferred_languages: string[];
  max_annual_budget?: number | null;
  currency: string;
  requires_full_aid: boolean;
  requires_merit_scholarships: boolean;
  weight_academic: number;
  weight_financial: number;
  weight_readiness: number;
  weight_transfer: number;
  updated_at?: string | null;
}

export interface MatchingRunResponse {
  applicant_type: string;
  intended_major?: string | null;
  total_evaluated: number;
  counts_by_category: Record<string, number>;
  weights_used: Record<string, number>;
  recommendations: UniversityMatchRecommendation[];
  disclaimer: string;
}

export async function fetchMatchingPreferences(): Promise<MatchingPreferences | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/matching/preferences`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function updateMatchingPreferences(
  payload: Partial<Omit<MatchingPreferences, "id" | "profile_id" | "updated_at">>
): Promise<MatchingPreferences> {
  const res = await fetch(`${API_BASE_URL}/matching/preferences`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to save matching preferences");
  return res.json();
}

export async function runMatchingDiscovery(payload: {
  applicant_type?: "first_year" | "transfer";
  intended_major?: string | null;
  countries?: string[];
  institution_ids?: string[];
  states?: string[];
  institution_types?: string[];
  max_annual_budget?: number | null;
  weight_academic?: number;
  weight_financial?: number;
  weight_readiness?: number;
  weight_transfer?: number;
  limit?: number;
  persist?: boolean;
}): Promise<MatchingRunResponse> {
  const res = await fetch(`${API_BASE_URL}/matching/run`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to run matching discovery");
  return res.json();
}

export async function evaluateInstitutionMatch(
  institutionId: string,
  applicantType?: "first_year" | "transfer",
  intendedMajor?: string
): Promise<UniversityMatchRecommendation | null> {
  const qs = new URLSearchParams();
  if (applicantType) qs.append("applicant_type", applicantType);
  if (intendedMajor) qs.append("intended_major", intendedMajor);
  const res = await fetch(
    `${API_BASE_URL}/matching/evaluate/${institutionId}${qs.toString() ? `?${qs.toString()}` : ""}`,
    {
      method: "POST",
      headers: { ...auth.getAuthHeader() },
    }
  );
  if (!res.ok) return null;
  return res.json();
}

export async function toggleShortlistInstitution(
  institutionId: string,
  saved: boolean
): Promise<{ institution_id: string; is_saved_by_student: boolean }> {
  const res = await fetch(
    `${API_BASE_URL}/matching/recommendations/${institutionId}/save?saved=${saved}`,
    {
      method: "POST",
      headers: { ...auth.getAuthHeader() },
    }
  );
  if (!res.ok) throw new Error("Failed to update shortlist status");
  return res.json();
}

export async function fetchMatchingShortlist(): Promise<UniversityMatchRecommendation[]> {
  try {
    const res = await fetch(`${API_BASE_URL}/matching/shortlist`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return [];
    return res.json();
  } catch {
    return [];
  }
}

export async function compareInstitutions(payload: {
  institution_ids: string[];
  applicant_type?: "first_year" | "transfer";
  intended_major?: string | null;
}): Promise<UniversityMatchRecommendation[]> {
  const res = await fetch(`${API_BASE_URL}/matching/compare`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to compare institutions");
  return res.json();
}

// ============================================================================
// Phase 3 Milestone 7: Official Application Routing & External Confirmation Flow
// ============================================================================

export async function fetchRoutingDirectory(params?: {
  q?: string;
  country?: string;
  applicant_type?: string;
  platform_type?: string;
  verified_only?: boolean;
  limit?: number;
}): Promise<ApplicationRouteItem[]> {
  const qs = new URLSearchParams();
  if (params?.q) qs.append("q", params.q);
  if (params?.country) qs.append("country", params.country);
  if (params?.applicant_type && params.applicant_type !== "all") qs.append("applicant_type", params.applicant_type);
  if (params?.platform_type) qs.append("platform_type", params.platform_type);
  if (params?.verified_only) qs.append("verified_only", "true");
  if (params?.limit) qs.append("limit", String(params.limit));

  const res = await fetch(`${API_BASE_URL}/routing/directory${qs.toString() ? `?${qs.toString()}` : ""}`);
  if (!res.ok) throw new Error("Failed to fetch application routing directory");
  return res.json();
}

export async function fetchInstitutionRouting(
  institutionId: string,
  applicantType: "first_year" | "transfer" | "graduate" | "international_first_year" | string = "first_year"
): Promise<InstitutionRoutingResolution | null> {
  const res = await fetch(
    `${API_BASE_URL}/routing/institutions/${institutionId}?applicant_type=${encodeURIComponent(applicantType)}`
  );
  if (!res.ok) return null;
  return res.json();
}

export async function updateRequirementItemStatus(
  applicationId: string,
  requirementStatusId: string,
  itemStatus: "pending" | "in_progress" | "completed"
): Promise<ApplicationWorkspace> {
  const res = await fetch(
    `${API_BASE_URL}/applications/${applicationId}/requirements/${requirementStatusId}?item_status=${itemStatus}`,
    {
      method: "POST",
      headers: { ...auth.getAuthHeader() },
    }
  );
  if (!res.ok) throw new Error("Failed to update checklist item");
  return res.json();
}

export async function updateApplicationStatus(
  applicationId: string,
  status: string,
  reason?: string
): Promise<ApplicationWorkspace> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/status`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify({ status, reason }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to update application status");
  }
  return res.json();
}

export async function recordExternalRedirect(
  applicationId: string,
  payload: { route_id?: string; target_url?: string; acknowledge_unverified?: boolean }
): Promise<{
  application: ApplicationWorkspace;
  redirect_url: string;
  verified_route: boolean;
  notice: string;
}> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/redirect`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to record external portal redirect");
  }
  return res.json();
}

export async function reportExternalSubmission(
  applicationId: string,
  payload: {
    external_confirmation_number?: string;
    submitted_via?: string;
    note?: string;
    confirm_snapshot_lock?: boolean;
  }
): Promise<ApplicationWorkspace> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/report-submission`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...auth.getAuthHeader(),
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to report external submission");
  }
  return res.json();
}

export async function uploadSubmissionEvidence(
  applicationId: string,
  params: {
    file?: File;
    document_id?: string;
    evidence_type?: string;
    external_confirmation_number?: string;
    submitted_note?: string;
  }
): Promise<SubmissionEvidenceItem> {
  const formData = new FormData();
  formData.append("evidence_type", params.evidence_type || "portal_screenshot");
  if (params.external_confirmation_number) {
    formData.append("external_confirmation_number", params.external_confirmation_number);
  }
  if (params.submitted_note) {
    formData.append("submitted_note", params.submitted_note);
  }
  if (params.document_id) {
    formData.append("document_id", params.document_id);
  }
  if (params.file) {
    formData.append("file", params.file);
  }

  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/evidence`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to upload submission evidence");
  }
  return res.json();
}

export async function deleteApplicationWorkspace(applicationId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to remove application workspace");
}

// ============================================================================
// Phase 3 Milestone 7.1: Routing Data Quality & Confirmation Verification Ops
// ============================================================================

async function opsFetch(path: string, init?: RequestInit, authHeaders?: Record<string, string>) {
  const headers = {
    ...(init?.headers || {}),
    ...(authHeaders || auth.getAuthHeader()),
  };
  const res = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const e = new Error(err.detail || `Request failed (${res.status})`) as Error & { status?: number };
    e.status = res.status;
    throw e;
  }
  return res.json();
}

export async function fetchVerificationTaxonomies(
  authHeaders?: Record<string, string>
): Promise<{ evidence_rejection_reasons: RejectionReasonOption[]; route_rejection_reasons: RejectionReasonOption[] }> {
  return opsFetch("/admin/verification/taxonomies", undefined, authHeaders);
}

export async function fetchRoutingQualitySummary(
  authHeaders?: Record<string, string>
): Promise<RoutingQualitySummary> {
  return opsFetch("/admin/routing/summary", undefined, authHeaders);
}

export async function fetchRoutingQueue(
  params?: { verification_status?: string; q?: string; limit?: number },
  authHeaders?: Record<string, string>
): Promise<RoutingQueueItem[]> {
  const qs = new URLSearchParams();
  if (params?.verification_status) qs.append("verification_status", params.verification_status);
  if (params?.q) qs.append("q", params.q);
  if (params?.limit) qs.append("limit", String(params.limit));
  return opsFetch(`/admin/routing/queue${qs.toString() ? `?${qs.toString()}` : ""}`, undefined, authHeaders);
}

export async function runBatchRoutingVerify(
  authHeaders?: Record<string, string>
): Promise<{
  checked: number;
  promoted_to_verified: number;
  kept_needs_verification: number;
  flagged_unverified: number;
  by_method: Record<string, number>;
  summary: RoutingQualitySummary;
}> {
  return opsFetch("/admin/routing/verify-batch", { method: "POST" }, authHeaders);
}

export async function reviewApplicationRoute(
  routeId: string,
  payload: {
    decision: "verified" | "unverified" | "needs_verification";
    rejection_reason_code?: string;
    notes?: string;
    corrected_url?: string;
    international_instructions?: string;
    pathway_verified?: boolean;
    applicant_type?: string;
  },
  authHeaders?: Record<string, string>
): Promise<RoutingQueueItem> {
  return opsFetch(
    `/admin/routing/${routeId}/review`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    authHeaders
  );
}

export async function runRouteHealthCheck(
  routeId: string,
  authHeaders?: Record<string, string>
): Promise<RoutingQueueItem> {
  return opsFetch(`/admin/routing/${routeId}/health-check`, { method: "POST" }, authHeaders);
}

export async function runBatchRouteHealthChecks(
  params?: { limit?: number; only_stale?: boolean },
  authHeaders?: Record<string, string>
): Promise<{
  checked: number;
  by_status: Record<string, number>;
  results: RouteHealthCheckItem[];
  summary: RoutingQualitySummary;
}> {
  const qs = new URLSearchParams();
  if (params?.limit) qs.append("limit", String(params.limit));
  if (params?.only_stale !== undefined) qs.append("only_stale", String(params.only_stale));
  return opsFetch(
    `/admin/routing/health-check${qs.toString() ? `?${qs.toString()}` : ""}`,
    { method: "POST" },
    authHeaders
  );
}

export async function expireStaleRoutes(
  authHeaders?: Record<string, string>
): Promise<{
  expired_checked: number;
  flagged_for_reverification: number;
  summary: RoutingQualitySummary;
}> {
  return opsFetch("/admin/routing/expire-stale", { method: "POST" }, authHeaders);
}

export async function verifyRoutePathway(
  routeId: string,
  payload: {
    pathway_verified: boolean;
    applicant_type?: string;
    notes?: string;
  },
  authHeaders?: Record<string, string>
): Promise<RoutingQueueItem> {
  return opsFetch(
    `/admin/routing/${routeId}/pathway`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    authHeaders
  );
}

export async function fetchEvidenceQueue(
  reviewStatus: string = "pending",
  authHeaders?: Record<string, string>
): Promise<EvidenceQueueItem[]> {
  return opsFetch(`/admin/evidence/queue?review_status=${encodeURIComponent(reviewStatus)}`, undefined, authHeaders);
}

export async function inspectEvidenceDocument(
  evidenceId: string,
  authHeaders?: Record<string, string>
): Promise<EvidenceVaultPreview> {
  return opsFetch(`/admin/evidence/${evidenceId}/document`, undefined, authHeaders);
}

export async function reviewEvidenceItem(
  evidenceId: string,
  payload: {
    decision: "accepted" | "rejected";
    rejection_reason_code?: string;
    reviewer_notes?: string;
  },
  authHeaders?: Record<string, string>
): Promise<EvidenceQueueItem> {
  return opsFetch(
    `/admin/evidence/${evidenceId}/review`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    authHeaders
  );
}





// ---------------------------------------------------------------------------
// Phase 4: Verified Scholarships, Net Price Calculator & Credential Evaluation
// ---------------------------------------------------------------------------
export interface StructuredReasonItem {
  reason_code: string;
  params?: Record<string, unknown>;
  fallback_detail: string;
}

export interface ScholarshipRuleEvaluation {
  dimension: string;
  human_label: string;
  status: string;
  outcome?: string;
  category?: string;
  detail: string;
  reason_code?: string | null;
  params?: Record<string, unknown>;
  is_mandatory: boolean;
}

export interface ScholarshipEligibilityResult {
  id: string;
  institution_id?: string | null;
  institution_name?: string | null;
  country_code: string;
  title: string;
  provider_type: string;
  award_type: string;
  applicant_type: string;
  funding_type: string;
  covers_international: boolean;
  award_amount_min_usd?: number | null;
  award_amount_max_usd?: number | null;
  award_fixed_usd?: number | null;
  award_currency?: string;
  native_amount_min?: number | null;
  native_amount_max?: number | null;
  max_award_info?: string | null;
  eligibility_summary: string;
  covers_tuition: boolean;
  covers_fees: boolean;
  covers_housing: boolean;
  covers_meals: boolean;
  covers_health_insurance: boolean;
  covers_travel?: boolean;
  provides_living_stipend: boolean;
  is_renewable: boolean;
  funding_duration_years?: number | null;
  max_funding_periods?: number | null;
  renewal_conditions?: string | null;
  is_guaranteed_statutory: boolean;
  application_deadline_date?: string | null;
  is_deadline_rolling: boolean;
  min_gpa_4?: number | null;
  requires_financial_need: boolean;
  eligible_citizenships: string[];
  eligible_residency_states: string[];
  eligible_destination_countries: string[];
  degree_levels?: string[];
  eligibility_status:
    | "eligible"
    | "conditionally_eligible"
    | "insufficient_information"
    | "requires_manual_review"
    | "ineligible"
    | string;
  funding_bucket?: string;
  match_score: number;
  rule_evaluations: ScholarshipRuleEvaluation[];
  renewal_evaluations?: ScholarshipRuleEvaluation[];
  missing_requirements: string[];
  conditional_requirements?: string[];
  manual_review_reasons?: string[];
  satisfied_reasons?: string[];
  official_supporting_sources?: Array<{
    source_name: string;
    source_url: string;
    sponsoring_institution?: string | null;
    source_type?: string;
    verified_at?: string | null;
    claim_domains_supported?: string[];
  }>;
  failed_reasons: string[];
  satisfied_items?: StructuredReasonItem[];
  failed_items?: StructuredReasonItem[];
  missing_items?: StructuredReasonItem[];
  conditional_items?: StructuredReasonItem[];
  manual_review_items?: StructuredReasonItem[];
  freshness_warning_items?: StructuredReasonItem[];
  funding_scope?: string[];
  duration_renewal_summary?: string | null;
  amount_classification?: string | null;
  transfer_supported?: boolean | null;
  conflict_notes?: string | null;
  freshness_status?: string;
  application_cycle_status?: string;
  cycle_verification_state?: string;
  cycle_reason_code?: string | null;
  cycle_params?: Record<string, unknown>;
  cycle_status_detail?: string | null;
  is_cycle_open?: boolean;
  is_amount_verified?: boolean;
  is_actionable_for_student?: boolean;
  aid_classification?: string | null;
  is_variable_aid?: boolean;
  transfer_pathway_classification?: string | null;
  transfer_eligibility_detail?: string | null;
  official_source_language?: string;
  claim_freshness?: Record<string, string>;
  freshness_warnings?: string[];
  verification_expires_at?: string | null;
  sponsoring_institution?: string | null;
  academic_year?: string | null;
  source_name: string;
  source_url: string;
  verified_at: string;
}

export interface StudentCoverageSummary {
  programs_evaluated: number;
  programs_matched: number;
  programs_verified_eligibility: number;
  programs_verified_funding: number;
  programs_open_cycle: number;
  programs_actionable_open_verified: number;
  programs_insufficient_info: number;
  programs_manual_review: number;
  programs_variable_aid_matched: number;
  programs_expired_cycle_matched: number;
  programs_transfer_unconfirmed: number;
  aid_classification_breakdown: Record<string, number>;
  transfer_pathway_breakdown: Record<string, number>;
  gap_codes: string[];
  profile_coverage_gaps: Array<{
    gap_code: string;
    title: string;
    detail: string;
  }>;
  next_steps_for_student: string[];
}

export interface ScholarshipMatchResponse {
  evaluated_profile: Record<string, unknown>;
  total_scholarships: number;
  eligible_count: number;
  conditionally_eligible_count: number;
  insufficient_information_count?: number;
  requires_manual_review_count?: number;
  ineligible_count: number;
  total_active_programs?: number;
  verified_funding_programs?: number;
  verified_funding_coverage?: number;
  student_coverage_summary?: StudentCoverageSummary;
  aggregation_precedence?: string[];
  results: ScholarshipEligibilityResult[];
  disclaimer: string;
}

export interface CostLineItem {
  key: string;
  label: string;
  category: string;
  amount_usd?: number | null;
  currency?: string;
  is_published: boolean;
  notes?: string | null;
}

export interface CategoryAllocationRow {
  category_key: string;
  label: string;
  cost_group: string;
  original_cost_usd?: number | null;
  applied_verified_min_usd: number;
  applied_verified_max_usd: number;
  applied_conditional_max_usd: number;
  remaining_cost_min_usd?: number | null;
  remaining_cost_max_usd?: number | null;
}

export interface AidOffsetItem {
  scholarship_id: string;
  title: string;
  provider_type: string;
  award_type?: string;
  eligibility_status: string;
  funding_bucket?: string;
  freshness_status?: string;
  is_guaranteed_statutory: boolean;
  award_currency?: string;
  native_amount_min?: number | null;
  native_amount_max?: number | null;
  funding_scope?: string[];
  allocated_categories?: Record<string, number>;
  estimated_min_usd: number;
  estimated_max_usd: number;
  funding_duration_years?: number | null;
  is_renewable?: boolean;
  renewal_conditions?: string | null;
  reason?: string | null;
  source_url: string;
}

export interface NetPriceCalculationResponse {
  institution_id: string;
  institution_name: string;
  country_code: string;
  residency_classification: string;
  housing_preference: string;
  applicant_type: string;
  degree_level?: string;
  academic_year?: string | null;
  currency: string;
  direct_billable_items: CostLineItem[];
  indirect_living_items: CostLineItem[];
  category_breakdown?: CategoryAllocationRow[];
  gross_direct_cost_usd?: number | null;
  gross_indirect_cost_usd?: number | null;
  total_coa_usd?: number | null;
  guaranteed_aid_min_usd: number;
  guaranteed_aid_max_usd: number;
  competitive_aid_min_usd: number;
  competitive_aid_max_usd: number;
  eligible_aid_min_usd: number;
  eligible_aid_max_usd: number;
  estimated_net_price_min_usd?: number | null;
  estimated_net_price_max_usd?: number | null;
  multi_year_net_min_usd?: number | null;
  multi_year_net_max_usd?: number | null;
  annual_budget_usd?: number | null;
  budget_gap_min_usd?: number | null;
  budget_gap_max_usd?: number | null;
  affordability_status: string;
  aid_offsets: AidOffsetItem[];
  verified_applicable_aid?: AidOffsetItem[];
  conditional_aid?: AidOffsetItem[];
  insufficient_info_aid?: AidOffsetItem[];
  review_required_aid?: AidOffsetItem[];
  unallocated_potential_aid?: AidOffsetItem[];
  data_confidence: string;
  warnings: string[];
  sources: Array<{ name?: string | null; url?: string | null }>;
  disclaimer: string;
}

export interface GradingSystemOption {
  source_country_code: string;
  grading_system_key: string;
  scale_name: string;
  academic_level: string;
  is_inverted_scale: boolean;
  methodology: string;
  sample_values: string[];
}

export interface CredentialRecognitionRule {
  id: string;
  source_country_code: string;
  destination_country_code: string;
  source_credential_name: string;
  is_directly_recognized: boolean;
  requires_external_evaluation: boolean;
  accepted_evaluation_agencies: string[];
  requires_official_translation: boolean;
  translation_requirements?: string | null;
  requires_apostille_or_legalization: boolean;
  requires_direct_institutional_dispatch: boolean;
  english_waiver_policy?: string | null;
  pathway_notes: string;
  source_name: string;
  source_url: string;
  verified_at: string;
}

export interface CredentialEvaluationResponse {
  conversion: {
    native_record: {
      country_code: string;
      grading_system_key: string;
      scale_name: string;
      raw_input: string;
      classification: string;
      is_passing?: boolean | null;
      is_inverted_scale: boolean;
      academic_level: string;
    };
    informational_equivalency: {
      us_4_0_point?: number | null;
      us_4_0_low?: number | null;
      us_4_0_high?: number | null;
      us_letter_equivalent: string;
      german_bavarian_equivalent?: number | null;
      methodology: string;
      methodology_citation: string;
      percentile_note?: string | null;
      confidence_level: string;
    };
  };
  recognition_rules: CredentialRecognitionRule[];
  country_qualifications: Array<{
    country_code: string;
    qualification_name: string;
    qualification_type: string;
    grading_scale: string;
    passing_threshold: string;
    equivalency_notes: string;
    source_name: string;
    source_url: string;
  }>;
  advisory_disclaimer: string;
}

export interface ProfileEnrollmentCredentialItem {
  enrollment_id: string;
  institution_name: string;
  institution_country: string;
  enrollment_type: string;
  cumulative_gpa?: number | null;
  gpa_scale?: number | null;
  inferred_system_key: string;
  evaluation: CredentialEvaluationResponse;
}

export interface ProfileCredentialEvaluationResponse {
  has_profile: boolean;
  destination_country_code: string;
  enrollments_evaluated: ProfileEnrollmentCredentialItem[];
  advisory_disclaimer: string;
}

export async function matchScholarships(payload: {
  citizenship_country?: string;
  country_of_residence?: string;
  dual_citizenship?: boolean;
  residency_state?: string;
  applicant_type?: string;
  degree_level?: string;
  gpa_4?: number;
  financial_need_level?: string;
  household_income_usd?: number;
  destination_country?: string;
  institution_id?: string;
  include_ineligible?: boolean;
}): Promise<ScholarshipMatchResponse> {
  const res = await fetch(`${API_BASE_URL}/financial/scholarships/match`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to evaluate scholarship eligibility");
  return res.json();
}

export async function calculateNetPrice(payload: {
  institution_id: string;
  residency_classification: string;
  housing_preference: string;
  applicant_type: string;
  degree_level?: string;
  citizenship_country?: string;
  country_of_residence?: string;
  residency_state?: string;
  gpa_4?: number;
  financial_need_level?: string;
  household_income_usd?: number;
  annual_budget_usd?: number;
  program_years?: number;
  include_competitive_aid?: boolean;
}): Promise<NetPriceCalculationResponse> {
  const res = await fetch(`${API_BASE_URL}/financial/net-price`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to calculate institutional net price");
  return res.json();
}

export async function fetchGradingSystems(): Promise<GradingSystemOption[]> {
  const res = await fetch(`${API_BASE_URL}/credentials/systems`);
  if (!res.ok) throw new Error("Failed to fetch international grading systems");
  return res.json();
}

export async function evaluateInternationalCredential(payload: {
  source_country_code: string;
  grading_system_key: string;
  raw_grade: string;
  destination_country_code: string;
  academic_level?: string;
}): Promise<CredentialEvaluationResponse> {
  const res = await fetch(`${API_BASE_URL}/credentials/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to evaluate international credential");
  return res.json();
}

export async function evaluateProfileCredentials(
  destinationCountry = "US"
): Promise<ProfileCredentialEvaluationResponse> {
  const res = await fetch(
    `${API_BASE_URL}/credentials/profile-evaluate?destination_country=${encodeURIComponent(destinationCountry)}`,
    { headers: { ...auth.getAuthHeader() } }
  );
  if (!res.ok) throw new Error("Failed to evaluate student profile credentials");
  return res.json();
}

export interface CatalogCoverageAuditResponse {
  audited_at: string;
  total_catalog_programs: number;
  total_active_programs: number;
  programs_reviewed: number;
  legacy_reviewed_count: number;
  legacy_total_count: number;
  batch1_4_reverified_count: number;
  complete_provenance_count: number;
  complete_provenance_ratio: number;
  verified_eligibility_count: number;
  verified_funding_programs: number;
  verified_funding_coverage: number;
  actionable_coverage_count: number;
  actionable_coverage_ratio: number;
  confirmed_open_verified_programs?: number;
  unknown_eligibility_count: number;
  requires_manual_review_count: number;
  expired_claim_count: number;
  source_unavailable_count: number;
  conflicting_count: number;
  dual_citizenship_restricted_programs: number;
  citizenship_residency_separated_programs: number;
  multi_destination_programs: number;
  citizenships_with_verified_funding_count: number;
  by_pathway: Record<string, number>;
  transfer_pathway_breakdown?: Record<string, number>;
  aid_classification_breakdown?: Record<string, number>;
  cycle_verification_breakdown?: Record<string, number>;
  by_degree_level: Record<string, Record<string, number>>;
  by_citizenship: Array<{
    country_code: string;
    country_name: string;
    eligible_or_conditional_count: number;
    verified_funding_eligible_count: number;
    actionable_eligible_count: number;
  }>;
  by_destination: Array<{
    country_code: string;
    country_name: string;
    catalog_count: number;
    verified_funding_count: number;
    actionable_count: number;
    manual_review_or_unavailable_count: number;
    closed_cycle_count: number;
  }>;
  intersections: Array<{
    key: string;
    label: string;
    matched_count: number;
    verified_funding_count: number;
    sample_titles: string[];
  }>;
  student_archetype_matrix?: Array<{
    profile_id: string;
    label: string;
    programs_evaluated: number;
    programs_matched: number;
    programs_verified_eligibility: number;
    programs_verified_funding: number;
    programs_open_cycle: number;
    programs_actionable_open_verified: number;
    programs_insufficient_info: number;
    programs_manual_review: number;
    gap_codes: string[];
  }>;
  coverage_gaps?: Array<{
    gap_code: string;
    priority: string;
    title: string;
    missing_dimension_significance: string;
    description: string;
    affected_profile_count: number;
    affected_profiles: string[];
  }>;
  deferred_research_queue?: Array<{
    queue_id: string;
    priority: string;
    target_gap: string;
    focus: string;
    official_sources_to_verify: string[];
    why_deferred: string;
    research_objective?: string;
    official_sources_required?: string[];
    existing_evidence?: string;
    missing_evidence?: string;
    verification_priority?: string;
    resolution_mode?: string;
  }>;
  manual_review_programs: Array<{
    title: string;
    country_code: string;
    freshness_status: string;
    amount_classification: string;
    source_url: string;
    reason: string;
  }>;
  unavailable_source_programs: Array<{
    title: string;
    country_code: string;
    freshness_status: string;
    http_status?: number | null;
    source_url: string;
    note: string;
  }>;
}

export async function fetchCatalogCoverageAudit(): Promise<CatalogCoverageAuditResponse> {
  const res = await fetch(`${API_BASE_URL}/financial/coverage-audit`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to fetch catalog coverage audit");
  return res.json();
}

// ============================================================================
// Phase 5 & 6: Common App-Inspired Unified International Application Workspace
// ============================================================================

export interface SavedInstitutionItem {
  id: string;
  institution_id: string;
  official_name: string;
  country_code: string;
  city?: string | null;
  state_province?: string | null;
  institution_type: string;
  is_verified: boolean;
  priority_tier: string;
  notes?: string | null;
  created_at: string;
}

export interface QuestionPromptWithResponse {
  prompt_id: string;
  institution_id?: string | null;
  institution_name?: string | null;
  question_key: string;
  scope: "shared" | "institution_specific" | string;
  applicant_type: string;
  category: string;
  input_type: "short_answer" | "long_essay" | "multiple_choice" | "yes_no" | "date" | string;
  prompt_text: string;
  prompt_translations: Record<string, string>;
  options_json: string[];
  word_limit?: number | null;
  char_limit?: number | null;
  is_required: boolean;
  verification_status: string;
  shared_response_text?: string | null;
  shared_response_json?: unknown;
  application_response_text?: string | null;
  application_response_json?: unknown;
  effective_response_text?: string | null;
  effective_response_json?: unknown;
  is_reused_from_shared: boolean;
  has_application_override: boolean;
  status: string;
}

export interface StudentEssayItem {
  id: string;
  profile_id: string;
  application_id?: string | null;
  institution_name?: string | null;
  parent_essay_id?: string | null;
  essay_type: string;
  title: string;
  prompt_text?: string | null;
  body_text: string;
  word_count: number;
  char_count: number;
  word_limit?: number | null;
  char_limit?: number | null;
  over_word_limit: boolean;
  over_char_limit: boolean;
  status: "draft" | "in_review" | "final" | string;
  required_by_applications: Array<{ application_id: string; institution_name: string; applicant_type: string }>;
  created_at: string;
  updated_at: string;
}

export interface RecommenderItem {
  id: string;
  recommender_type: string;
  full_name: string;
  title_or_subject?: string | null;
  institution_or_organization?: string | null;
  email?: string | null;
  phone?: string | null;
  relationship_description?: string | null;
  years_known?: number | null;
  notes?: string | null;
  created_at: string;
}

export interface ApplicationRecommendationItem {
  id: string;
  application_id: string;
  institution_name?: string | null;
  recommender_id: string;
  recommender_name: string;
  recommender_type: string;
  recommender_email?: string | null;
  requirement_role: string;
  status: string;
  delivery_mode: string;
  submission_instructions?: string | null;
  notes?: string | null;
  updated_at: string;
}

export interface DocumentChecklistRecord {
  id: string;
  document_category: string;
  title: string;
  issuing_institution?: string | null;
  country_code?: string | null;
  document_language?: string | null;
  needs_certified_translation: boolean;
  needs_credential_evaluation: boolean;
  readiness_status: string;
  expiration_or_due_date?: string | null;
  notes?: string | null;
  linked_applications: Array<{
    link_id: string;
    application_id: string;
    institution_name: string;
    portal_submission_status: string;
  }>;
  updated_at: string;
}

export interface UnifiedDeadlineEvent {
  id: string;
  source_kind: string;
  application_id?: string | null;
  institution_id?: string | null;
  institution_name: string;
  country_code?: string | null;
  title: string;
  deadline_type: string;
  intake_term?: string | null;
  deadline_date?: string | null;
  timezone?: string | null;
  days_remaining?: number | null;
  status_bucket: "upcoming" | "urgent" | "overdue" | "rolling" | "not_verified" | string;
  verification_status: string;
  source_name?: string | null;
  source_url?: string | null;
  notes?: string | null;
}

export interface ApplicationReadinessReview {
  application_id: string;
  institution_id: string;
  institution_name: string;
  country_code: string;
  applicant_type: string;
  intended_major?: string | null;
  intended_term?: string | null;
  status: string;
  overall_readiness_pct: number;
  is_ready_for_portal_handoff: boolean;
  completed_requirements: Array<{ id: string; title: string; category: string; verification_status?: string }>;
  missing_requirements: Array<{ id: string; title: string; category: string; importance: string; status: string }>;
  questions_completed: number;
  questions_total: number;
  incomplete_questions: string[];
  essays_linked: number;
  incomplete_essays: Array<{ id: string; title: string; status: string; word_count: number; word_limit?: number | null; over_limit: boolean }>;
  documents_linked: number;
  missing_documents: string[];
  recommendations_summary: Array<{ id: string; recommender_name: string; role: string; status: string }>;
  deadlines: DeadlineCountdownItem[];
  portal_status: string;
  destination_domain?: string | null;
  portal_url?: string | null;
  admissions_website?: string | null;
  fallback_message?: string | null;
  warnings: string[];
}

export interface UnifiedDashboardSummary {
  counters: {
    total_selected: number;
    saved_shortlist: number;
    in_progress: number;
    awaiting_documents: number;
    ready_for_submission: number;
    upcoming_deadlines: number;
    reported_submitted: number;
    requiring_attention: number;
  };
  applications: Array<{
    application_id: string;
    institution_id: string;
    institution_name: string;
    country_code: string;
    city?: string | null;
    degree_level: string;
    applicant_type: string;
    intended_major?: string | null;
    intended_term?: string | null;
    status: string;
    readiness_pct: number;
    requirements_completed: number;
    requirements_total: number;
    missing_documents_count: number;
    next_deadline_date?: string | null;
    next_deadline_days?: number | null;
    deadline_verified: boolean;
    portal_status: string;
    destination_domain?: string | null;
    portal_url?: string | null;
    admissions_website?: string | null;
  }>;
}

export async function fetchSavedInstitutions(): Promise<SavedInstitutionItem[]> {
  if (!auth.getSession().isAuthenticated) return [];
  try {
    const res = await fetch(`${API_BASE_URL}/workspace/saved-institutions`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return [];
    return res.json();
  } catch {
    return [];
  }
}

export async function saveInstitutionToShortlist(
  institutionId: string,
  priorityTier: string = "interested",
  notes?: string
): Promise<SavedInstitutionItem> {
  const res = await fetch(`${API_BASE_URL}/workspace/saved-institutions`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify({ institution_id: institutionId, priority_tier: priorityTier, notes }),
  });
  if (!res.ok) throw new Error("Please sign in to save universities to your shortlist.");
  return res.json();
}

export async function removeSavedInstitution(institutionId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/workspace/saved-institutions/${institutionId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to remove saved university");
}

export async function fetchApplicationQuestions(applicationId?: string): Promise<QuestionPromptWithResponse[]> {
  const url = applicationId
    ? `${API_BASE_URL}/workspace/questions?application_id=${applicationId}`
    : `${API_BASE_URL}/workspace/questions`;
  const res = await fetch(url, { headers: { ...auth.getAuthHeader() } });
  if (!res.ok) return [];
  return res.json();
}

export async function saveQuestionResponse(payload: {
  question_key: string;
  prompt_id?: string;
  application_id?: string;
  response_text?: string;
  response_json?: unknown;
  save_as_shared?: boolean;
  status?: string;
}) {
  const res = await fetch(`${API_BASE_URL}/workspace/questions/respond`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to save question response");
  return res.json();
}

export async function fetchStudentEssays(applicationId?: string): Promise<StudentEssayItem[]> {
  const url = applicationId
    ? `${API_BASE_URL}/workspace/essays?application_id=${applicationId}`
    : `${API_BASE_URL}/workspace/essays`;
  const res = await fetch(url, { headers: { ...auth.getAuthHeader() } });
  if (!res.ok) return [];
  return res.json();
}

export async function createStudentEssay(payload: {
  title: string;
  essay_type?: string;
  prompt_text?: string;
  body_text?: string;
  application_id?: string;
  word_limit?: number;
  char_limit?: number;
  status?: string;
}): Promise<StudentEssayItem> {
  const res = await fetch(`${API_BASE_URL}/workspace/essays`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to create essay draft");
  return res.json();
}

export async function updateStudentEssay(
  essayId: string,
  payload: Partial<{
    title: string;
    essay_type: string;
    prompt_text: string;
    body_text: string;
    application_id: string | null;
    word_limit: number | null;
    char_limit: number | null;
    status: string;
  }>
): Promise<StudentEssayItem> {
  const res = await fetch(`${API_BASE_URL}/workspace/essays/${essayId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to save essay draft");
  return res.json();
}

export async function duplicateStudentEssay(
  essayId: string,
  targetApplicationId?: string,
  newTitle?: string
): Promise<StudentEssayItem> {
  const res = await fetch(`${API_BASE_URL}/workspace/essays/${essayId}/duplicate`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify({ target_application_id: targetApplicationId || null, new_title: newTitle }),
  });
  if (!res.ok) throw new Error("Failed to duplicate essay draft");
  return res.json();
}

export async function deleteStudentEssay(essayId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/workspace/essays/${essayId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to delete essay draft");
}

export async function fetchRecommenders(): Promise<{
  email_delivery_configured: boolean;
  delivery_notice: string;
  items: RecommenderItem[];
}> {
  const res = await fetch(`${API_BASE_URL}/workspace/recommenders`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return { email_delivery_configured: false, delivery_notice: "", items: [] };
  return res.json();
}

export async function createRecommender(payload: {
  recommender_type: string;
  full_name: string;
  title_or_subject?: string;
  institution_or_organization?: string;
  email?: string;
  phone?: string;
  relationship_description?: string;
  years_known?: number;
  notes?: string;
}): Promise<RecommenderItem> {
  const res = await fetch(`${API_BASE_URL}/workspace/recommenders`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to save recommender");
  return res.json();
}

export async function deleteRecommender(recommenderId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/workspace/recommenders/${recommenderId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to remove recommender");
}

export async function fetchApplicationRecommendations(applicationId?: string): Promise<ApplicationRecommendationItem[]> {
  const url = applicationId
    ? `${API_BASE_URL}/workspace/recommendations?application_id=${applicationId}`
    : `${API_BASE_URL}/workspace/recommendations`;
  const res = await fetch(url, { headers: { ...auth.getAuthHeader() } });
  if (!res.ok) return [];
  return res.json();
}

export async function linkRecommenderToApplication(payload: {
  application_id: string;
  recommender_id: string;
  requirement_role: string;
  status?: string;
  submission_instructions?: string;
  notes?: string;
}): Promise<ApplicationRecommendationItem> {
  const res = await fetch(`${API_BASE_URL}/workspace/recommendations`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to assign recommender to application");
  return res.json();
}

export async function updateApplicationRecommendation(
  recommendationId: string,
  payload: Partial<{ status: string; requirement_role: string; submission_instructions: string; notes: string }>
): Promise<ApplicationRecommendationItem> {
  const res = await fetch(`${API_BASE_URL}/workspace/recommendations/${recommendationId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to update recommendation status");
  return res.json();
}

export async function fetchDocumentChecklistRecords(): Promise<{
  uploads_enabled: boolean;
  upload_guard_notice?: string | null;
  items: DocumentChecklistRecord[];
}> {
  const res = await fetch(`${API_BASE_URL}/workspace/document-records`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return { uploads_enabled: false, items: [] };
  return res.json();
}

export async function createDocumentChecklistRecord(payload: {
  document_category: string;
  title: string;
  issuing_institution?: string;
  country_code?: string;
  document_language?: string;
  needs_certified_translation?: boolean;
  needs_credential_evaluation?: boolean;
  readiness_status?: string;
  expiration_or_due_date?: string;
  notes?: string;
  link_application_ids?: string[];
}): Promise<DocumentChecklistRecord> {
  const res = await fetch(`${API_BASE_URL}/workspace/document-records`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to create document checklist record");
  return res.json();
}

export async function updateDocumentChecklistRecord(
  recordId: string,
  payload: Partial<{ readiness_status: string; needs_certified_translation: boolean; needs_credential_evaluation: boolean; notes: string }>
): Promise<DocumentChecklistRecord> {
  const res = await fetch(`${API_BASE_URL}/workspace/document-records/${recordId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to update document record");
  return res.json();
}

export async function linkDocumentRecordToApplication(payload: {
  document_record_id: string;
  application_id: string;
  portal_submission_status?: string;
}) {
  const res = await fetch(`${API_BASE_URL}/workspace/document-links`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to link document to application");
  return res.json();
}

export async function deleteDocumentChecklistRecord(recordId: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/workspace/document-records/${recordId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) throw new Error("Failed to delete document record");
}

export async function fetchUnifiedDeadlines(): Promise<UnifiedDeadlineEvent[]> {
  const res = await fetch(`${API_BASE_URL}/workspace/deadlines`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return [];
  return res.json();
}

export async function fetchApplicationReadinessReview(applicationId: string): Promise<ApplicationReadinessReview | null> {
  const res = await fetch(`${API_BASE_URL}/workspace/applications/${applicationId}/readiness-review`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return null;
  return res.json();
}

export async function fetchUnifiedDashboardSummary(): Promise<UnifiedDashboardSummary | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/workspace/dashboard-summary`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

// ============================================================================
// Applicant Pathway Accounts, First-Year Student OS, and Transfer Student OS
// ============================================================================

export interface AuthSessionPayload {
  authenticated: boolean;
  auth_provider?: string;
  has_profile?: boolean;
  applicant_type?: "first_year" | "transfer" | null;
  requires_pathway_selection?: boolean;
  portal_route?: string | null;
  user?: {
    id: string;
    email: string;
    role: string;
    applicant_type?: "first_year" | "transfer" | null;
    pathway_confirmed_at?: string | null;
    pathway_change_count?: number;
    preferred_language?: string;
  };
}

export interface FirstYearProfileRecord {
  id: string;
  profile_id: string;
  secondary_school_name?: string | null;
  secondary_school_country?: string | null;
  secondary_school_city?: string | null;
  graduation_date?: string | null;
  high_school_curriculum?: string | null;
  examination_system?: string | null;
  predicted_or_final_results?: string | null;
  secondary_gpa?: number | null;
  secondary_gpa_scale?: number | null;
  counselor_name?: string | null;
  counselor_email?: string | null;
}

export interface TransferProfileRecord {
  id: string;
  profile_id: string;
  current_institution_id?: string | null;
  current_institution_name?: string | null;
  current_institution_country?: string | null;
  previous_institutions?: Array<Record<string, unknown>>;
  academic_standing?: string | null;
  cumulative_college_gpa?: number | null;
  gpa_scale?: number | null;
  earned_credits?: number | null;
  credit_system?: string | null;
  intended_transfer_major?: string | null;
  transcript_status?: string | null;
  syllabus_status?: string | null;
}

export interface FirstYearDashboardSummary {
  pathway: "first_year";
  student_name: string;
  profile_completion_pct: number;
  completion_steps?: Record<string, boolean>;
  first_year_profile?: FirstYearProfileRecord | null;
  standardized_tests_count: number;
  extracurriculars_count: number;
  saved_universities_count: number;
  active_applications_count: number;
  upcoming_deadlines: Array<{
    application_id: string;
    institution_name: string;
    intake_term?: string | null;
    deadline_type?: string | null;
    deadline_date?: string | null;
    days_remaining?: number | null;
  }>;
  missing_requirements: Array<{
    application_id: string;
    institution_name: string;
    title: string;
    category: string;
    importance?: string;
    status: string;
  }>;
  essay_progress: {
    total: number;
    completed: number;
    in_progress: number;
  };
  recommendation_progress: {
    recommenders_saved: number;
    assigned_to_applications: number;
    completed: number;
  };
  financial_aid_progress: {
    financial_aid_interest?: string | null;
    annual_budget_amount?: number | null;
    annual_budget_currency?: string | null;
    configured: boolean;
  };
  personalized_recommendations: Array<{
    institution_id: string;
    official_name: string;
    country_code: string;
    city?: string | null;
    match_category?: string;
    composite_score?: number;
  }>;
}

export interface TransferDashboardSummary {
  pathway: "transfer";
  student_name: string;
  profile_completion_pct: number;
  completion_steps?: Record<string, boolean>;
  transfer_profile?: TransferProfileRecord | null;
  institutions_attended: Array<{
    id: string;
    name: string;
    country_code?: string | null;
    enrollment_type: string;
    is_current: boolean;
    credits_earned: number;
    cumulative_gpa?: number | null;
    gpa_scale?: number | null;
    courses_count?: number;
  }>;
  saved_universities_count: number;
  active_applications_count: number;
  transcript_progress: {
    status: string;
    completed_records: number;
    pending_records: number;
    colleges_reported: number;
  };
  credit_evaluation_progress: {
    earned_credits: number;
    credit_system: string;
    completed_courses_count: number;
    courses_with_syllabi: number;
    courses_missing_syllabi: number;
  };
  articulation_status: {
    target_institution_id?: string | null;
    target_institution_name?: string | null;
    tier1_officially_verified: number;
    tier2_historically_observed: number;
    tier3_ai_predicted: number;
    unverified_courses: number;
    officially_transferable_credits: number;
    major_applicable_credits: number;
  };
  upcoming_deadlines: Array<{
    application_id: string;
    institution_name: string;
    intake_term?: string | null;
    deadline_type?: string | null;
    deadline_date?: string | null;
    days_remaining?: number | null;
  }>;
  missing_documents: Array<{
    application_id: string;
    institution_name: string;
    title: string;
    category: string;
    importance?: string;
    status: string;
  }>;
  personalized_recommendations: Array<{
    institution_id: string;
    official_name: string;
    country_code: string;
    city?: string | null;
    match_category?: string;
    composite_score?: number;
  }>;
}

export interface AccountPathwayStatus {
  email: string;
  role: string;
  applicant_type: "first_year" | "transfer" | null;
  requires_pathway_selection: boolean;
  portal_route: string;
  pathway_confirmed_at?: string | null;
  pathway_change_count: number;
  applications_by_pathway: {
    first_year: number;
    transfer: number;
    graduate: number;
  };
  change_history: Array<{
    id: string;
    from_pathway?: string | null;
    to_pathway: string;
    reason?: string | null;
    preserved_applications_count?: number;
    created_at?: string | null;
  }>;
}

export async function fetchAuthSession(): Promise<AuthSessionPayload | null> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 8_000);
  try {
    const base = resolveApiBaseUrl();
    const res = await fetch(`${base}/session`, {
      headers: { ...auth.getAuthHeader() },
      signal: ctrl.signal,
    });
    if (res.status === 401 || res.status === 403) {
      auth.clearSession();
      return null;
    }
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export async function selectInitialPathway(
  applicantType: "first_year" | "transfer"
): Promise<{
  applicant_type: "first_year" | "transfer";
  portal_route: string;
}> {
  const res = await fetch(`${API_BASE_URL}/auth/pathway/select`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify({ applicant_type: applicantType }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.detail || "Could not confirm applicant pathway.");
  }
  return data;
}

export async function requestPathwayChange(payload: {
  target_pathway: "first_year" | "transfer";
  confirm_impact: boolean;
  reason: string;
}): Promise<{
  previous_pathway?: string | null;
  active_pathway: "first_year" | "transfer";
  portal_route: string;
  preserved_applications_count: number;
  message: string;
}> {
  const res = await fetch(`${API_BASE_URL}/auth/pathway/change`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.detail || "Could not update applicant pathway.");
  }
  return data;
}

export async function fetchAccountPathwayStatus(): Promise<AccountPathwayStatus | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/account/pathway-status`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function fetchFirstYearProfile(): Promise<FirstYearProfileRecord | null> {
  const res = await fetch(`${API_BASE_URL}/first-year/profile`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return null;
  return res.json();
}

export async function updateFirstYearProfile(
  payload: Partial<FirstYearProfileRecord>
): Promise<FirstYearProfileRecord> {
  const res = await fetch(`${API_BASE_URL}/first-year/profile`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.detail || "Failed to save First-Year academic profile.");
  }
  return data;
}

export async function fetchFirstYearDashboard(): Promise<FirstYearDashboardSummary | null> {
  const res = await fetch(`${API_BASE_URL}/first-year/dashboard`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return null;
  return res.json();
}

export async function fetchTransferProfile(): Promise<TransferProfileRecord | null> {
  const res = await fetch(`${API_BASE_URL}/transfer/profile`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return null;
  return res.json();
}

export async function updateTransferProfile(
  payload: Partial<TransferProfileRecord>
): Promise<TransferProfileRecord> {
  const res = await fetch(`${API_BASE_URL}/transfer/profile`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.detail || "Failed to save Transfer academic profile.");
  }
  return data;
}

export async function fetchTransferDashboard(): Promise<TransferDashboardSummary | null> {
  const res = await fetch(`${API_BASE_URL}/transfer/dashboard`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return null;
  return res.json();
}

// ============================================================================
// Parts B–G: Native Application Builder, Confidential Recommender Portal,
// Provider-Independent Submission Engine, and University Integration Directory
// ============================================================================

export class NativeBuilderApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "NativeBuilderApiError";
    this.status = status;
  }
}

export interface BuilderDynamicQuestion {
  prompt_id: string;
  institution_id?: string | null;
  question_key: string;
  scope: "shared" | "institution" | string;
  section_key: string;
  applicant_type: string;
  category: string;
  input_type:
    | "text"
    | "short_answer"
    | "long_text"
    | "long_essay"
    | "single_choice"
    | "multiple_choice"
    | "yes_no"
    | "multi_select"
    | "date"
    | "number"
    | "file_attachment"
    | string;
  prompt_text: string;
  prompt_translations: Record<string, string>;
  help_text?: string | null;
  options_json: string[];
  word_limit?: number | null;
  char_limit?: number | null;
  is_required: boolean;
  allow_reuse: boolean;
  conditional_rule?: {
    depends_on_key?: string;
    operator?: string;
    value?: unknown;
  } | null;
  is_currently_visible: boolean;
  verification_status: string;
  source_url?: string | null;
  effective_response_text?: string | null;
  effective_response_json?: unknown;
  document_record_id?: string | null;
  has_shared_saved_answer: boolean;
  shared_answer_preview?: string | null;
  is_reused_from_shared: boolean;
  response_status: "empty" | "draft" | "completed" | string;
}

export interface UniversityIntegrationRecord {
  id?: string | null;
  institution_id: string;
  official_institution_name: string;
  country_code?: string | null;
  supported_applicant_pathways: string[];
  submission_method:
    | "native_api"
    | "authorized_institution_integration"
    | "approved_application_network"
    | "institution_approved_secure_handoff"
    | "external_portal"
    | string;
  integration_provider: string;
  integration_status:
    | "not_integrated"
    | "researching"
    | "in_development"
    | "pending_authorization"
    | "approved"
    | "active"
    | "temporarily_unavailable"
    | "deprecated"
    | string;
  official_source_name?: string | null;
  official_source_url?: string | null;
  authorization_status: string;
  authorization_reference?: string | null;
  has_configured_credentials: boolean;
  direct_native_submission_enabled: boolean;
  last_verified_at?: string | null;
  supported_application_fields: string[];
  supported_attachments: string[];
  supports_status_tracking: boolean;
  supports_cancellation: boolean;
  notes?: string | null;
}

export interface BuilderValidationIssue {
  section: string;
  field: string;
  severity: "blocking" | "warning" | string;
  message: string;
}

export interface BuilderValidationReport {
  application_id: string;
  applicant_type: string;
  is_valid_for_review: boolean;
  is_ready_to_submit: boolean;
  student_confirmed_review: boolean;
  completion_pct: number;
  section_status: Record<string, "completed" | "incomplete" | "attention" | string>;
  blocking_issues: BuilderValidationIssue[];
  warnings: BuilderValidationIssue[];
}

export interface SubmissionAttemptRecord {
  id: string;
  application_id: string;
  institution_id: string;
  applicant_type: string;
  provider_category: string;
  provider_name: string;
  idempotency_key: string;
  result_status: string;
  provider_reference?: string | null;
  error_classification?: string | null;
  error_message?: string | null;
  payload_sha256?: string | null;
  confirmation_details: Record<string, unknown>;
  consent_confirmed: boolean;
  attempted_at: string;
  completed_at?: string | null;
}

export interface SubmissionReceiptRecord {
  id: string;
  application_id: string;
  attempt_id?: string | null;
  institution_id: string;
  institution_name?: string | null;
  applicant_type: string;
  receipt_number: string;
  submission_channel:
    | "uniglobe_native"
    | "institution_confirmed"
    | "external_portal_handoff"
    | "external_self_reported"
    | string;
  status_label: string;
  provider_category: string;
  provider_reference?: string | null;
  external_portal_url?: string | null;
  reentry_fields_required: string[];
  sections_summary: Record<string, unknown>;
  issued_at: string;
}

export interface ApplicationBuilderState {
  application: {
    id: string;
    institution_id: string;
    institution_name: string;
    country_code: string;
    city?: string | null;
    applicant_type: "first_year" | "transfer" | string;
    status: string;
    status_display_label: string;
    readiness_pct: number;
    student_confirmed_review_at?: string | null;
    submission_method?: string | null;
    submission_reference_id?: string | null;
    external_portal_url?: string | null;
    notes?: string | null;
  };
  sections: {
    personal_info: {
      first_name: string;
      middle_name: string;
      last_name: string;
      preferred_first_name: string;
      date_of_birth: string;
      email: string;
      phone_number: string;
      country_code: string;
      country_of_residence: string;
      address_line_1: string;
      city: string;
      state_province: string;
      postal_code: string;
      emergency_contact_name: string;
      emergency_contact_relationship: string;
      emergency_contact_phone: string;
    };
    first_year_education?: {
      secondary_school_name: string;
      secondary_school_country: string;
      secondary_school_city: string;
      graduation_date: string;
      high_school_curriculum: string;
      examination_system: string;
      predicted_or_final_results: string;
      secondary_gpa?: number | null;
      secondary_gpa_scale?: number | null;
      counselor_name: string;
      counselor_email: string;
      secondary_enrollments: Array<{
        id: string;
        school_name?: string | null;
        country: string;
        curriculum?: string | null;
        gpa?: number | null;
        gpa_scale?: number | null;
      }>;
      standardized_tests: Array<{
        id: string;
        test_type: string;
        total_score?: string | null;
        test_date?: string | null;
      }>;
    } | null;
    transfer_education?: {
      current_institution_name: string;
      current_institution_country: string;
      previous_institutions: Array<{ name?: string } | string>;
      academic_standing: string;
      cumulative_college_gpa?: number | null;
      gpa_scale?: number | null;
      earned_credits?: number | null;
      credit_system: string;
      transcript_status: string;
      syllabus_status: string;
      college_enrollments: Array<{
        id: string;
        institution_name?: string | null;
        country: string;
        enrollment_type: string;
        gpa?: number | null;
        gpa_scale?: number | null;
        credits_earned?: number | null;
        courses: Array<{
          id: string;
          course_code?: string | null;
          course_name: string;
          credit_hours?: number | null;
          grade?: string | null;
          has_syllabus: boolean;
        }>;
      }>;
    } | null;
    academic_interests: {
      intended_major: string;
      secondary_major_or_interest: string;
      degree_type: string;
      intended_term: string;
      campus_preference: string;
      program_notes: string;
    };
    activities: Array<{
      id: string;
      category: string;
      activity_name: string;
      organization?: string | null;
      role_title?: string | null;
      description?: string | null;
      hours_per_week?: number | null;
      weeks_per_year?: number | null;
    }>;
    essays: {
      active_and_shared: Array<{
        id: string;
        application_id?: string | null;
        essay_type: string;
        title: string;
        prompt_text?: string | null;
        body_text: string;
        word_count: number;
        char_count: number;
        word_limit?: number | null;
        char_limit?: number | null;
        status: string;
        scope: "application_specific" | "shared_library" | string;
      }>;
      other_application_essays: Array<{
        id: string;
        title: string;
        essay_type: string;
        word_count: number;
        status: string;
      }>;
    };
    recommendations: {
      assigned: Array<{
        id: string;
        recommender_id: string;
        recommender_name: string;
        recommender_email?: string | null;
        recommender_type: string;
        requirement_role: string;
        status: string;
        is_confidential: boolean;
        student_waived_right_of_access: boolean;
        has_active_invite: boolean;
        invite_expires_at?: string | null;
        submitted_via_uniglobe: boolean;
        completed_at?: string | null;
        letter_content_visible_to_student: boolean;
      }>;
      directory: Array<{
        id: string;
        full_name: string;
        email?: string | null;
        recommender_type: string;
        title_or_subject?: string | null;
      }>;
    };
    documents: {
      uploads_enabled: boolean;
      upload_security_notice?: string | null;
      items: Array<{
        id: string;
        document_category: string;
        title: string;
        issuing_institution?: string | null;
        readiness_status: string;
        needs_certified_translation: boolean;
        needs_credential_evaluation: boolean;
        linked_to_this_application: boolean;
      }>;
    };
    university_questions: BuilderDynamicQuestion[];
  };
  integration: UniversityIntegrationRecord;
  validation: BuilderValidationReport;
  attempts: SubmissionAttemptRecord[];
  receipts: SubmissionReceiptRecord[];
}

export interface BuilderQuestionAnswerPatch {
  prompt_id?: string;
  question_key: string;
  response_text?: string | null;
  response_json?: unknown;
  document_record_id?: string | null;
  save_to_shared_profile?: boolean;
  reuse_shared_answer?: boolean;
}

export interface BuilderDraftPatchPayload {
  personal_info?: Record<string, unknown>;
  first_year_education?: Record<string, unknown>;
  transfer_education?: Record<string, unknown>;
  academic_interests?: Record<string, unknown>;
  question_answers?: BuilderQuestionAnswerPatch[];
  notes?: string | null;
}

export interface RecommenderInviteResult {
  recommendation_id: string;
  application_id: string;
  recommender_name: string;
  recommender_email?: string | null;
  is_confidential: boolean;
  student_waived_right_of_access: boolean;
  status: string;
  portal_path: string;
  expires_at: string;
  email_dispatched: boolean;
  delivery_notice: string;
}

export interface RecommenderPortalView {
  recommendation_id: string;
  student_display_name: string;
  institution_name: string;
  applicant_pathway: string;
  requirement_role: string;
  recommender_name: string;
  recommender_title?: string | null;
  is_confidential: boolean;
  student_waived_right_of_access: boolean;
  already_submitted: boolean;
  submitted_at?: string | null;
  submission_instructions?: string | null;
}

export interface ApplicationSubmitResult {
  application_id: string;
  application_status: string;
  status_display_label: string;
  submitted_natively: boolean;
  external_handoff_only: boolean;
  idempotent_replay: boolean;
  attempt: SubmissionAttemptRecord;
  receipt?: SubmissionReceiptRecord | null;
  message: string;
}

export interface IntegrationDirectoryResponse {
  items: UniversityIntegrationRecord[];
  total: number;
  page: number;
  page_size: number;
  status_counts: Record<string, number>;
  policy_notice: string;
}

async function parseBuilderResponse<T>(res: Response, fallbackError: string): Promise<T> {
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : Array.isArray(data?.detail)
          ? data.detail.map((d: { msg?: string }) => d?.msg).filter(Boolean).join("; ")
          : fallbackError;
    throw new NativeBuilderApiError(detail || fallbackError, res.status);
  }
  return data as T;
}

export async function fetchApplicationBuilderState(
  applicationId: string
): Promise<ApplicationBuilderState> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/builder`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseBuilderResponse<ApplicationBuilderState>(
    res,
    "Failed to load Native Application Builder."
  );
}

export async function saveApplicationBuilderDraft(
  applicationId: string,
  payload: BuilderDraftPatchPayload
): Promise<ApplicationBuilderState> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/builder`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseBuilderResponse<ApplicationBuilderState>(
    res,
    "Failed to save application builder draft."
  );
}

export async function validateApplicationBuilder(
  applicationId: string
): Promise<BuilderValidationReport> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/builder/validate`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
  });
  return parseBuilderResponse<BuilderValidationReport>(
    res,
    "Failed to validate application builder."
  );
}

export async function confirmApplicationBuilderReview(
  applicationId: string,
  confirmAnswersAccurate: boolean = true
): Promise<{
  application_id: string;
  status: string;
  status_display_label: string;
  student_confirmed_review_at: string;
  validation: BuilderValidationReport;
}> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/builder/confirm-review`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify({ confirm_answers_accurate: confirmAnswersAccurate }),
  });
  return parseBuilderResponse(res, "Failed to confirm application review.");
}

export async function inviteApplicationRecommender(
  applicationId: string,
  recommendationId: string,
  payload: {
    is_confidential?: boolean;
    student_waived_right_of_access?: boolean;
    custom_note?: string;
  } = {}
): Promise<RecommenderInviteResult> {
  const res = await fetch(
    `${API_BASE_URL}/applications/${applicationId}/recommendations/${recommendationId}/invite`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
      body: JSON.stringify({
        is_confidential: payload.is_confidential ?? true,
        student_waived_right_of_access: payload.student_waived_right_of_access ?? true,
        custom_note: payload.custom_note,
      }),
    }
  );
  return parseBuilderResponse<RecommenderInviteResult>(
    res,
    "Failed to generate secure recommender portal link."
  );
}

export async function fetchRecommenderPortalView(token: string): Promise<RecommenderPortalView> {
  const res = await fetch(`${API_BASE_URL}/recommender-portal/${encodeURIComponent(token)}`);
  return parseBuilderResponse<RecommenderPortalView>(
    res,
    "Invalid or expired recommender invitation link."
  );
}

export async function submitRecommenderPortalLetter(
  token: string,
  payload: {
    letter_text: string;
    recommender_signature: string;
    confirm_original_authorship: boolean;
  }
): Promise<{
  recommendation_id: string;
  status: string;
  is_confidential: boolean;
  submitted_at: string;
  message: string;
}> {
  const res = await fetch(`${API_BASE_URL}/recommender-portal/${encodeURIComponent(token)}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseBuilderResponse(res, "Failed to submit confidential recommendation.");
}

export async function submitApplicationViaEngine(
  applicationId: string,
  payload: {
    idempotency_key: string;
    submission_mode?: "auto" | "native" | "external_handoff";
    confirm_submission_consent: boolean;
    applicant_pathway_assertion?: string;
  }
): Promise<ApplicationSubmitResult> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseBuilderResponse<ApplicationSubmitResult>(
    res,
    "Application submission request failed."
  );
}

export async function reportExternalApplicationSubmission(
  applicationId: string,
  payload: {
    external_confirmation_number?: string;
    submitted_via?: string;
    note?: string;
    confirm_snapshot_lock?: boolean;
  }
): Promise<SubmissionReceiptRecord> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/submit/report-external`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseBuilderResponse<SubmissionReceiptRecord>(
    res,
    "Failed to record external portal submission."
  );
}

export async function fetchApplicationSubmissionStatus(
  applicationId: string
): Promise<Record<string, unknown>> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/submission-status`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseBuilderResponse(res, "Failed to fetch submission status.");
}

export async function fetchApplicationReceipts(
  applicationId: string
): Promise<SubmissionReceiptRecord[]> {
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/receipts`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseBuilderResponse<SubmissionReceiptRecord[]>(res, "Failed to load submission receipts.");
}

export async function withdrawApplication(
  applicationId: string,
  reason?: string
): Promise<Record<string, unknown>> {
  const qs = reason ? `?reason=${encodeURIComponent(reason)}` : "";
  const res = await fetch(`${API_BASE_URL}/applications/${applicationId}/withdraw${qs}`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
  });
  return parseBuilderResponse(res, "Failed to withdraw application.");
}

export async function fetchIntegrationDirectory(params?: {
  q?: string;
  integration_status?: string;
  submission_method?: string;
  pathway?: string;
  country_code?: string;
  page?: number;
  page_size?: number;
}): Promise<IntegrationDirectoryResponse> {
  const qs = new URLSearchParams();
  if (params?.q) qs.set("q", params.q);
  if (params?.integration_status) qs.set("integration_status", params.integration_status);
  if (params?.submission_method) qs.set("submission_method", params.submission_method);
  if (params?.pathway) qs.set("pathway", params.pathway);
  if (params?.country_code) qs.set("country_code", params.country_code);
  qs.set("page", String(params?.page || 1));
  qs.set("page_size", String(params?.page_size || 25));
  const res = await fetch(`${API_BASE_URL}/integrations/directory?${qs.toString()}`);
  return parseBuilderResponse<IntegrationDirectoryResponse>(
    res,
    "Failed to load University Integration Directory."
  );
}

export async function fetchInstitutionIntegration(
  institutionId: string
): Promise<UniversityIntegrationRecord> {
  const res = await fetch(`${API_BASE_URL}/integrations/institutions/${institutionId}`);
  return parseBuilderResponse<UniversityIntegrationRecord>(
    res,
    "Failed to load university integration details."
  );
}

// ============================================================================
// Clean Student Application Destination Action & Admin Verification Management
// ============================================================================

export interface StudentDestinationAction {
  institution_id: string;
  applicant_type: string;
  action_kind: "direct_uniglobe" | "verified_external_portal" | "official_admissions_website" | "none" | string;
  button_label_key: string;
  button_label_default: string;
  target_url?: string | null;
  submission_channel_type:
    | "direct_uniglobe"
    | "external_portal"
    | "admissions_website_reference"
    | "pending_verification"
    | string;
  opens_external_site: boolean;
  route_id?: string | null;
}

export interface InstitutionDestinationAuditItem {
  id: string;
  destination_id?: string | null;
  institution_id: string;
  from_status?: string | null;
  to_status: string;
  action: string;
  actor_role: string;
  actor_email?: string | null;
  previous_destinations_json: Record<string, unknown>;
  updated_destinations_json: Record<string, unknown>;
  verification_source_name?: string | null;
  verification_source_url?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface InstitutionDestinationRecord {
  id: string;
  institution_id: string;
  official_institution_name: string;
  country_code: string;
  official_website?: string | null;
  official_admissions_website?: string | null;
  admissions_website_verified: boolean;
  actual_application_destination?: string | null;
  first_year_application_destination?: string | null;
  transfer_application_destination?: string | null;
  supported_applicant_pathways: string[];
  submission_method: string;
  platform_name?: string | null;
  verification_status: "verified" | "pending_verification" | "temporarily_unavailable" | string;
  first_year_verified: boolean;
  transfer_verified: boolean;
  source_tier?: string | null;
  verification_source_name?: string | null;
  verification_source_url?: string | null;
  last_verified_at?: string | null;
  verification_notes?: string | null;
  audits: InstitutionDestinationAuditItem[];
}

export interface AdminDestinationSummary {
  total_institutions: number;
  verified_institutions: number;
  awaiting_verification_institutions: number;
  temporarily_unavailable_institutions: number;
  first_year_verified_count: number;
  transfer_verified_count: number;
  distinct_first_year_and_transfer_count: number;
  verified_admissions_website_count: number;
  by_submission_method: Record<string, number>;
  by_source_tier: Record<string, number>;
}

export interface AdminDestinationQueueResponse {
  items: InstitutionDestinationRecord[];
  total: number;
  page: number;
  page_size: number;
  summary: AdminDestinationSummary;
}

export async function fetchStudentDestinationAction(
  institutionId: string,
  applicantType: string = "first_year"
): Promise<StudentDestinationAction | null> {
  try {
    const qs = new URLSearchParams({ applicant_type: applicantType });
    const res = await fetch(`${API_BASE_URL}/routing/institutions/${institutionId}/destination-action?${qs.toString()}`);
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function fetchAdminDestinationSummary(
  overrideHeaders?: Record<string, string>
): Promise<AdminDestinationSummary> {
  const headers = overrideHeaders ?? { ...auth.getAuthHeader() };
  const res = await fetch(`${API_BASE_URL}/admin/destinations/summary`, { headers });
  return parseBuilderResponse<AdminDestinationSummary>(res, "Admin destination summary unavailable.");
}

export async function fetchAdminDestinationQueue(
  params?: {
    verification_status?: string;
    country_code?: string;
    q?: string;
    page?: number;
    page_size?: number;
  },
  overrideHeaders?: Record<string, string>
): Promise<AdminDestinationQueueResponse> {
  const headers = overrideHeaders ?? { ...auth.getAuthHeader() };
  const qs = new URLSearchParams();
  if (params?.verification_status) qs.set("verification_status", params.verification_status);
  if (params?.country_code) qs.set("country_code", params.country_code);
  if (params?.q) qs.set("q", params.q);
  qs.set("page", String(params?.page || 1));
  qs.set("page_size", String(params?.page_size || 20));
  const res = await fetch(`${API_BASE_URL}/admin/destinations/queue?${qs.toString()}`, { headers });
  return parseBuilderResponse<AdminDestinationQueueResponse>(res, "Admin destination queue unavailable.");
}

export async function updateAdminInstitutionDestination(
  institutionId: string,
  payload: {
    verification_status: "verified" | "pending_verification" | "temporarily_unavailable";
    official_admissions_website?: string | null;
    admissions_website_verified?: boolean;
    actual_application_destination?: string | null;
    first_year_application_destination?: string | null;
    transfer_application_destination?: string | null;
    first_year_verified?: boolean;
    transfer_verified?: boolean;
    supported_applicant_pathways?: string[];
    submission_method?: string;
    platform_name?: string | null;
    source_tier?: string | null;
    verification_source_name?: string | null;
    verification_source_url?: string | null;
    notes?: string | null;
    reverify?: boolean;
  },
  overrideHeaders?: Record<string, string>
): Promise<InstitutionDestinationRecord> {
  const headers = { "Content-Type": "application/json", ...(overrideHeaders ?? auth.getAuthHeader()) };
  const res = await fetch(`${API_BASE_URL}/admin/destinations/institutions/${institutionId}`, {
    method: "PUT",
    headers,
    body: JSON.stringify(payload),
  });
  return parseBuilderResponse<InstitutionDestinationRecord>(
    res,
    "Failed to update institution destination verification."
  );
}

// ============================================================================
// Milestone 1 — Guided Onboarding, Section Autosave, Awards, & Profile Snapshots
// ============================================================================

export interface ApplicationProfileSnapshotPayload {
  application_id: string;
  applicant_type: string;
  has_approved_snapshot: boolean;
  is_locked: boolean;
  profile_snapshot_version?: number | null;
  profile_snapshot_approved_at?: string | null;
  current_master_profile_version: number;
  has_unapproved_master_changes: boolean;
  approved_snapshot?: Record<string, unknown> | null;
  snapshot_history_count?: number;
  snapshot_history?: Array<Record<string, unknown>>;
  master_preview: Record<string, unknown>;
}

async function parseOnboardingApiResponse<T>(res: Response, fallbackMsg: string): Promise<T> {
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const detail =
      body && typeof body === "object" && typeof (body as Record<string, unknown>).detail === "string"
        ? String((body as Record<string, unknown>).detail)
        : fallbackMsg;
    const err = new Error(detail) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return body as T;
}

export async function fetchProfileCompletion(): Promise<ProfileCompletionReport | null> {
  try {
    const base = resolveApiBaseUrl();
    const res = await fetch(`${base}/profile/completion`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function autosaveOnboardingSection(
  sectionKey: string,
  payload: {
    expected_version?: number | null;
    current_step?: number | null;
    data: Record<string, unknown>;
  }
): Promise<StudentProfile> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/onboarding/${encodeURIComponent(sectionKey)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseOnboardingApiResponse<StudentProfile>(res, "Could not save onboarding progress.");
}

export async function completeStudentOnboarding(expectedVersion?: number | null): Promise<StudentProfile> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/onboarding/complete`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify({ expected_version: expectedVersion ?? undefined }),
  });
  return parseOnboardingApiResponse<StudentProfile>(res, "Could not complete onboarding.");
}

export async function updateEnrollment(
  enrollmentId: string,
  payload: Record<string, unknown>
): Promise<NonNullable<StudentProfile["enrollments"]>[number]> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/enrollments/${enrollmentId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseOnboardingApiResponse(res, "Could not update institution record.");
}

export async function updateCourse(
  courseId: string,
  payload: Record<string, unknown>
): Promise<Record<string, unknown>> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/courses/${courseId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseOnboardingApiResponse(res, "Could not update course record.");
}

export async function updateProfileActivity(
  activityId: string,
  payload: Partial<ExtracurricularActivityItem>
): Promise<ExtracurricularActivityItem> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/activities/${activityId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseOnboardingApiResponse<ExtracurricularActivityItem>(res, "Could not update activity.");
}

export async function reorderProfileActivities(
  orderedIds: string[]
): Promise<ExtracurricularActivityItem[]> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/activities/reorder`, {
    method: "PUT",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify({ ordered_ids: orderedIds }),
  });
  return parseOnboardingApiResponse<ExtracurricularActivityItem[]>(res, "Could not reorder activities.");
}

export async function fetchProfileAwards(): Promise<StudentAwardItem[]> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/awards`, {
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) return [];
  return res.json();
}

export async function addProfileAward(payload: StudentAwardItem): Promise<StudentAwardItem> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/awards`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseOnboardingApiResponse<StudentAwardItem>(res, "Could not save award.");
}

export async function updateProfileAward(
  awardId: string,
  payload: Partial<StudentAwardItem>
): Promise<StudentAwardItem> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/awards/${awardId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseOnboardingApiResponse<StudentAwardItem>(res, "Could not update award.");
}

export async function deleteProfileAward(awardId: string): Promise<void> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/profile/awards/${awardId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) {
    throw new Error("Could not remove award.");
  }
}

export async function fetchApplicationProfileSnapshot(
  applicationId: string
): Promise<ApplicationProfileSnapshotPayload | null> {
  try {
    const base = resolveApiBaseUrl();
    const res = await fetch(`${base}/applications/${applicationId}/profile-snapshot`, {
      headers: { ...auth.getAuthHeader() },
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export async function approveApplicationProfileSnapshot(
  applicationId: string,
  sections?: string[]
): Promise<ApplicationProfileSnapshotPayload> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/applications/${applicationId}/approve-profile-snapshot`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify({ sections: sections ?? null, confirm_approval: true }),
  });
  return parseOnboardingApiResponse<ApplicationProfileSnapshotPayload>(
    res,
    "Could not approve profile snapshot for this application."
  );
}

// ============================================================================
// Milestone 2 — Secure Document Vault, Application Checklists & Recommendations
// ============================================================================

export interface VaultCategoryDescriptor {
  id: string;
  group: "academic" | "testing" | "application" | "financial" | string;
  label_key: string;
  default_label: string;
  pathways: string[];
  is_pathway_priority: boolean;
}

export interface VaultStatusResponse {
  uploads_enabled: boolean;
  environment: string;
  storage_provider: string;
  scanner_backend: string;
  max_upload_size_bytes: number;
  allowed_extensions: string[];
  missing_configuration: string[];
  reason: string;
  applicant_pathway: string;
  categories: VaultCategoryDescriptor[];
}

export interface PaginatedVaultDocumentsResponse {
  items: DocumentSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface UploadAuthorizationPayload {
  upload_session_id: string;
  upload_token: string;
  complete_url: string;
  expires_at: string;
  max_size_bytes: number;
  safe_filename: string;
  document_category: string;
}

export interface DocumentScanStatusPayload {
  document_id: string;
  current_version_number: number;
  scan_status: string;
  scan_engine?: string | null;
  scan_details?: string | null;
  scanned_at?: string | null;
  quarantined_at?: string | null;
  is_usable_in_applications: boolean;
  can_retry_scan: boolean;
}

export interface DocumentPresignedUrlPayload {
  document_id: string;
  version_number: number;
  download_url: string;
  expires_at: string;
  expires_in_seconds: number;
  sha256: string;
  scan_status: string;
}

export interface ApplicationVaultAttachmentItem {
  id: string;
  application_id: string;
  document_id: string;
  approved_version_id?: string | null;
  approved_version_number: number;
  current_master_version_number: number;
  has_newer_master_version: boolean;
  approved_filename: string;
  approved_display_name?: string | null;
  approved_file_sha256: string;
  document_category: string;
  requirement_status_id?: string | null;
  requirement_label?: string | null;
  is_required: boolean;
  status: string;
  master_scan_status: string;
  is_locked_on_submit: boolean;
  student_confirmed_at: string;
}

export interface ApplicationDocumentChecklistItem {
  requirement_id?: string | null;
  requirement_status_id?: string | null;
  title: string;
  category: string;
  importance: string;
  is_required: boolean;
  verification_status: string;
  source_url?: string | null;
  checklist_state: "attached" | "missing" | "awaiting_scan" | "rejected" | "needs_replacement" | string;
  satisfied_by_attachment_id?: string | null;
  satisfied_by_document_id?: string | null;
  satisfied_by_display_name?: string | null;
  approved_version_number?: number | null;
}

export interface ApplicationDocumentChecklistPayload {
  application_id: string;
  institution_id: string;
  institution_name: string;
  applicant_type: string;
  is_submitted_locked: boolean;
  uploads_enabled: boolean;
  upload_guard_notice?: string | null;
  has_verified_institution_requirements: boolean;
  coverage_notice?: string | null;
  readiness_pct: number;
  required_items: ApplicationDocumentChecklistItem[];
  optional_items: ApplicationDocumentChecklistItem[];
  attached_documents: ApplicationVaultAttachmentItem[];
  missing_count: number;
  awaiting_scan_count: number;
  rejected_count: number;
  needs_replacement_count: number;
}

export class VaultApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "VaultApiError";
    this.status = status;
    this.code = code;
  }
}

async function parseVaultResponse<T>(res: Response, fallbackMsg: string): Promise<T> {
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const detail =
      body && typeof body === "object" && typeof (body as Record<string, unknown>).detail === "string"
        ? String((body as Record<string, unknown>).detail)
        : fallbackMsg;
    const code =
      body && typeof body === "object" && typeof (body as Record<string, unknown>).code === "string"
        ? String((body as Record<string, unknown>).code)
        : undefined;
    throw new VaultApiError(detail, res.status, code);
  }
  return body as T;
}

export async function fetchVaultStatus(): Promise<VaultStatusResponse> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/documents/vault-status`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse<VaultStatusResponse>(res, "Could not load Document Vault status.");
}

export async function fetchPaginatedVaultDocuments(params?: {
  q?: string;
  category?: string;
  category_group?: string;
  scan_status?: string;
  sort?: "newest" | "oldest" | "name" | string;
  page?: number;
  page_size?: number;
}): Promise<PaginatedVaultDocumentsResponse> {
  const base = resolveApiBaseUrl();
  const qs = new URLSearchParams();
  if (params?.q) qs.set("q", params.q);
  if (params?.category && params.category !== "all") qs.set("category", params.category);
  if (params?.category_group && params.category_group !== "all") qs.set("category_group", params.category_group);
  if (params?.scan_status && params.scan_status !== "all") qs.set("scan_status", params.scan_status);
  if (params?.sort) qs.set("sort", params.sort);
  qs.set("page", String(params?.page || 1));
  qs.set("page_size", String(params?.page_size || 12));

  const res = await fetch(`${base}/documents/library?${qs.toString()}`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse<PaginatedVaultDocumentsResponse>(
    res,
    "Could not load your Document Vault library."
  );
}

export async function authorizeVaultUpload(payload: {
  filename: string;
  content_type: string;
  size_bytes: number;
  document_category: string;
  display_name?: string;
  institution_id?: string | null;
}): Promise<UploadAuthorizationPayload> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/documents/upload-authorization`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse<UploadAuthorizationPayload>(
    res,
    "Document upload authorization denied."
  );
}

export async function uploadVaultDocumentAuthorized(params: {
  file: File;
  document_category: string;
  display_name?: string;
  institution_id?: string | null;
  expires_at?: string | null;
  prevent_duplicate?: boolean;
  onProgress?: (percent: number) => void;
}): Promise<DocumentDetail> {
  params.onProgress?.(10);
  const authSession = await authorizeVaultUpload({
    filename: params.file.name,
    content_type: params.file.type || "application/octet-stream",
    size_bytes: params.file.size,
    document_category: params.document_category,
    display_name: params.display_name || undefined,
    institution_id: params.institution_id || undefined,
  });
  params.onProgress?.(35);

  const formData = new FormData();
  formData.append("file", params.file);
  formData.append("upload_token", authSession.upload_token);
  formData.append("prevent_duplicate", params.prevent_duplicate === false ? "false" : "true");
  if (params.expires_at) {
    formData.append("expires_at", params.expires_at);
  }

  const base = resolveApiBaseUrl();
  if (typeof XMLHttpRequest !== "undefined" && params.onProgress) {
    return new Promise<DocumentDetail>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${base}/documents/upload-complete/${authSession.upload_session_id}`);
      const headers = auth.getAuthHeader();
      Object.entries(headers).forEach(([k, v]) => {
        if (v) xhr.setRequestHeader(k, v);
      });
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && ev.total > 0) {
          const pct = 35 + Math.round((ev.loaded / ev.total) * 55);
          params.onProgress?.(Math.min(95, pct));
        }
      };
      xhr.onload = () => {
        let parsed: Record<string, unknown> | null = null;
        try {
          parsed = JSON.parse(xhr.responseText);
        } catch {
          parsed = null;
        }
        if (xhr.status >= 200 && xhr.status < 300 && parsed) {
          params.onProgress?.(100);
          resolve(parsed as unknown as DocumentDetail);
        } else {
          const detail =
            parsed && typeof parsed.detail === "string"
              ? parsed.detail
              : `Upload failed (HTTP ${xhr.status}).`;
          reject(new VaultApiError(detail, xhr.status));
        }
      };
      xhr.onerror = () => reject(new VaultApiError("Network error while uploading document.", 0));
      xhr.send(formData);
    });
  }

  const res = await fetch(`${base}/documents/upload-complete/${authSession.upload_session_id}`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
    body: formData,
  });
  params.onProgress?.(100);
  return parseVaultResponse<DocumentDetail>(res, "Could not complete document upload.");
}

export async function fetchDocumentScanStatus(documentId: string): Promise<DocumentScanStatusPayload> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/documents/${documentId}/scan-status`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse<DocumentScanStatusPayload>(res, "Could not check scan status.");
}

export async function updateVaultDocumentMetadata(
  documentId: string,
  payload: {
    display_name?: string;
    document_category?: string;
    expires_at?: string | null;
    institution_id?: string | null;
  }
): Promise<DocumentDetail> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/documents/${documentId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse<DocumentDetail>(res, "Could not update document metadata.");
}

export async function replaceVaultDocumentVersion(
  documentId: string,
  file: File,
  changeNotes?: string
): Promise<DocumentDetail> {
  const base = resolveApiBaseUrl();
  const formData = new FormData();
  formData.append("file", file);
  if (changeNotes && changeNotes.trim()) {
    formData.append("change_notes", changeNotes.trim());
  }
  const res = await fetch(`${base}/documents/${documentId}/replace`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
    body: formData,
  });
  return parseVaultResponse<DocumentDetail>(res, "Could not upload replacement version.");
}

export async function rescanVaultDocument(documentId: string): Promise<DocumentDetail> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/documents/${documentId}/rescan`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse<DocumentDetail>(res, "Could not retry security scan.");
}

export async function deleteVaultDocument(documentId: string): Promise<{
  id: string;
  action: "deleted" | "archived_preserving_submitted_snapshot" | string;
  preserved_submitted_snapshots: boolean;
  message: string;
}> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/documents/${documentId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse(res, "Could not delete document.");
}

export async function fetchVaultPresignedUrl(
  documentId: string,
  options?: { version_number?: number; disposition?: "attachment" | "inline" }
): Promise<DocumentPresignedUrlPayload> {
  const base = resolveApiBaseUrl();
  const qs = new URLSearchParams();
  if (options?.version_number) qs.set("version_number", String(options.version_number));
  if (options?.disposition) qs.set("disposition", options.disposition);
  const res = await fetch(
    `${base}/documents/${documentId}/presigned-url${qs.toString() ? `?${qs.toString()}` : ""}`,
    { headers: { ...auth.getAuthHeader() } }
  );
  return parseVaultResponse<DocumentPresignedUrlPayload>(
    res,
    "Could not generate private pre-signed download link."
  );
}

export async function fetchVaultDocumentBlob(
  documentId: string,
  options?: { version_number?: number; disposition?: "attachment" | "inline" }
): Promise<{ blob: Blob; contentType: string; sha256: string | null }> {
  const presigned = await fetchVaultPresignedUrl(documentId, options);
  const base = resolveApiBaseUrl();
  // Resolve relative `/api/v1/...` signed local URLs against API host; S3/R2 signed HTTPS URLs pass straight through
  let targetUrl = presigned.download_url;
  if (targetUrl.startsWith("/api/v1/")) {
    targetUrl = `${base}${targetUrl.slice("/api/v1".length)}`;
  } else if (targetUrl.startsWith("/")) {
    const apiOrigin = base.replace(/\/api\/v1\/?$/, "");
    targetUrl = `${apiOrigin}${targetUrl}`;
  }
  const isApiBound = targetUrl.startsWith(base) || presigned.download_url.startsWith("/");
  const res = await fetch(targetUrl, {
    headers: isApiBound ? { ...auth.getAuthHeader() } : undefined,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => null);
    const detail =
      errBody && typeof errBody.detail === "string"
        ? errBody.detail
        : `Private document download failed (HTTP ${res.status}).`;
    throw new VaultApiError(detail, res.status);
  }
  const blob = await res.blob();
  return {
    blob,
    contentType: res.headers.get("content-type") || blob.type || "application/octet-stream",
    sha256: res.headers.get("x-document-sha256"),
  };
}

export async function fetchApplicationDocumentChecklist(
  applicationId: string
): Promise<ApplicationDocumentChecklistPayload> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/applications/${applicationId}/documents/checklist`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse<ApplicationDocumentChecklistPayload>(
    res,
    "Could not load application document checklist."
  );
}

export async function attachVaultDocumentToApplication(
  applicationId: string,
  payload: {
    document_id: string;
    requirement_status_id?: string | null;
    requirement_label?: string | null;
    is_required?: boolean;
    confirm_attachment: boolean;
    version_number?: number | null;
  }
): Promise<ApplicationVaultAttachmentItem> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/applications/${applicationId}/documents/attach`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse<ApplicationVaultAttachmentItem>(
    res,
    "Could not attach document to application."
  );
}

export async function detachVaultDocumentFromApplication(
  applicationId: string,
  attachmentId: string
): Promise<void> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/applications/${applicationId}/documents/${attachmentId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) {
    await parseVaultResponse(res, "Could not detach document from application.");
  }
}

// --- Recommendation Management & Scoped Recommender Portal Client APIs ---

export interface EmailProviderStatusInfo {
  configured: boolean;
  provider: string;
  missing_configuration: string[];
  reason: string;
}

export interface RecommenderTypeDescriptor {
  id: string;
  label_key: string;
  default_label: string;
  is_pathway_priority: boolean;
}

export interface RecommenderDirectoryEntry {
  id: string;
  recommender_type: string;
  full_name: string;
  email?: string | null;
  institution_or_organization?: string | null;
  title_or_subject?: string | null;
  relationship_description?: string | null;
  institution_id?: string | null;
  institution_name?: string | null;
  invitation_status: string;
  created_at: string;
  last_invited_at?: string | null;
}

export interface RecommendationStatusHistoryEntry {
  id: string;
  from_status?: string | null;
  to_status: string;
  actor_type: string;
  note?: string | null;
  created_at: string;
}

export interface RecommendationAssignmentSummary {
  assignment_id: string;
  application_id: string;
  institution_id: string;
  institution_name: string;
  applicant_type: string;
  requirement_role: string;
  status: string;
  deadline_date?: string | null;
  days_until_deadline?: number | null;
  is_confidential: boolean;
  allow_reuse: boolean;
  submitted_at?: string | null;
}

export interface RecommendationInvitationRecord {
  id: string;
  recommender_id: string;
  recommender_name: string;
  recommender_email?: string | null;
  recommender_organization?: string | null;
  recommender_title?: string | null;
  recommender_relationship?: string | null;
  application_id?: string | null;
  institution_name?: string | null;
  applicant_pathway: string;
  recommendation_type: string;
  purpose_note?: string | null;
  allow_reuse: boolean;
  is_confidential: boolean;
  student_waived_right_of_access: boolean;
  status:
    | "not_requested"
    | "invitation_pending"
    | "invitation_accepted"
    | "in_progress"
    | "submitted"
    | "expired"
    | "cancelled"
    | "delivery_failed"
    | string;
  email_provider?: string | null;
  email_delivery_status: string;
  email_delivery_error?: string | null;
  email_dispatched: boolean;
  deadline_date?: string | null;
  days_until_deadline?: number | null;
  expires_at: string;
  sent_at?: string | null;
  last_resent_at?: string | null;
  accepted_at?: string | null;
  cancelled_at?: string | null;
  submitted_at?: string | null;
  created_at: string;
  has_submission: boolean;
  submission_method?: string | null;
  confirmation_code?: string | null;
  can_student_view_content: boolean;
  assigned_applications: RecommendationAssignmentSummary[];
  status_history: RecommendationStatusHistoryEntry[];
}

export interface RecommendationDashboardOverview {
  applicant_pathway: string;
  email_status: EmailProviderStatusInfo;
  recommendation_types: RecommenderTypeDescriptor[];
  recommenders: RecommenderDirectoryEntry[];
  invitations: RecommendationInvitationRecord[];
  assignments: RecommendationAssignmentSummary[];
  approaching_deadlines_count: number;
}

export interface InvitationDispatchResult {
  dispatched: boolean;
  httpStatus: number;
  errorDetail?: string;
  invitation: RecommendationInvitationRecord;
}

export interface ScopedRecommenderPortalView {
  invitation_id: string;
  student_display_name: string;
  applicant_pathway: string;
  target_institution_name?: string | null;
  recommendation_type: string;
  purpose_note?: string | null;
  recommender_name: string;
  recommender_title?: string | null;
  recommender_organization?: string | null;
  expected_relationship?: string | null;
  is_confidential: boolean;
  student_waived_right_of_access: boolean;
  allow_reuse: boolean;
  status: string;
  deadline_date?: string | null;
  expires_at: string;
  uploads_enabled: boolean;
  upload_guard_notice?: string | null;
  already_submitted: boolean;
  submitted_at?: string | null;
  confirmation_code?: string | null;
  draft_relationship_confirmed: boolean;
  draft_relationship_details?: string | null;
  draft_letter_text?: string | null;
  draft_recommender_signature?: string | null;
}

export async function fetchRecommendationsOverview(): Promise<RecommendationDashboardOverview> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/overview`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse<RecommendationDashboardOverview>(
    res,
    "Could not load Recommendation Management dashboard."
  );
}

export async function createRecommenderDirectoryEntry(payload: {
  full_name: string;
  email: string;
  institution_or_organization?: string;
  title_or_subject?: string;
  recommender_type: string;
  relationship_description?: string;
  institution_id?: string | null;
}): Promise<RecommenderDirectoryEntry> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/recommenders`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse<RecommenderDirectoryEntry>(res, "Could not add recommender.");
}

export async function sendRecommendationInvitation(payload: {
  recommender_id: string;
  application_id?: string | null;
  recommendation_type: string;
  purpose_note?: string;
  allow_reuse?: boolean;
  is_confidential?: boolean;
  student_waived_right_of_access?: boolean;
  deadline_date?: string | null;
  expires_in_days?: number;
}): Promise<InvitationDispatchResult> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/invitations`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  const body = await res.json().catch(() => null);
  if (res.status === 201 && body) {
    return {
      dispatched: true,
      httpStatus: 201,
      invitation: body as RecommendationInvitationRecord,
    };
  }
  if (
    res.status === 503 &&
    body &&
    typeof body === "object" &&
    (body as Record<string, unknown>).code === "email_delivery_unavailable" &&
    (body as Record<string, unknown>).invitation
  ) {
    return {
      dispatched: false,
      httpStatus: 503,
      errorDetail: String(
        (body as Record<string, unknown>).detail ||
          "Email delivery is unavailable; invitation email was not sent."
      ),
      invitation: (body as Record<string, unknown>).invitation as RecommendationInvitationRecord,
    };
  }
  const detail =
    body && typeof body === "object" && typeof (body as Record<string, unknown>).detail === "string"
      ? String((body as Record<string, unknown>).detail)
      : "Could not create recommendation invitation.";
  throw new VaultApiError(detail, res.status);
}

export async function resendRecommendationInvitation(
  invitationId: string
): Promise<InvitationDispatchResult> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/invitations/${invitationId}/resend`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
  });
  const body = await res.json().catch(() => null);
  if (res.ok && body) {
    return {
      dispatched: true,
      httpStatus: res.status,
      invitation: body as RecommendationInvitationRecord,
    };
  }
  if (
    res.status === 503 &&
    body &&
    typeof body === "object" &&
    (body as Record<string, unknown>).code === "email_delivery_unavailable" &&
    (body as Record<string, unknown>).invitation
  ) {
    return {
      dispatched: false,
      httpStatus: 503,
      errorDetail: String(
        (body as Record<string, unknown>).detail ||
          "Email delivery is unavailable; resend email was not sent."
      ),
      invitation: (body as Record<string, unknown>).invitation as RecommendationInvitationRecord,
    };
  }
  const detail =
    body && typeof body === "object" && typeof (body as Record<string, unknown>).detail === "string"
      ? String((body as Record<string, unknown>).detail)
      : "Could not resend recommendation invitation.";
  throw new VaultApiError(detail, res.status);
}

export async function cancelRecommendationInvitation(
  invitationId: string
): Promise<RecommendationInvitationRecord> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/invitations/${invitationId}/cancel`, {
    method: "POST",
    headers: { ...auth.getAuthHeader() },
  });
  return parseVaultResponse<RecommendationInvitationRecord>(res, "Could not cancel invitation.");
}

export async function deleteRecommendationInvitation(invitationId: string): Promise<void> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/invitations/${invitationId}`, {
    method: "DELETE",
    headers: { ...auth.getAuthHeader() },
  });
  if (!res.ok) {
    await parseVaultResponse(res, "Could not remove unused invitation.");
  }
}

export async function assignRecommendationToApplication(payload: {
  invitation_id: string;
  application_id: string;
  requirement_role?: string;
  deadline_date?: string | null;
  require_confidential?: boolean;
}): Promise<RecommendationAssignmentSummary> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/assignments`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse<RecommendationAssignmentSummary>(
    res,
    "Could not assign recommendation to application."
  );
}

export async function fetchScopedRecommenderPortal(
  token: string
): Promise<ScopedRecommenderPortalView> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/portal/${encodeURIComponent(token)}`);
  return parseVaultResponse<ScopedRecommenderPortalView>(
    res,
    "This recommendation invitation link is invalid, revoked, or expired."
  );
}

export async function acceptScopedRecommenderPortal(
  token: string,
  payload: { confirm_identity: boolean; confirmed_relationship: string }
): Promise<{ invitation_id: string; status: string; accepted_at: string; confirmed_relationship: string }> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/portal/${encodeURIComponent(token)}/accept`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse(res, "Could not confirm recommender identity.");
}

export async function saveScopedRecommenderDraft(
  token: string,
  payload: {
    confirmed_relationship?: string;
    letter_text?: string;
    recommender_signature?: string;
  }
): Promise<ScopedRecommenderPortalView> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/portal/${encodeURIComponent(token)}/draft`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse(res, "Could not save recommendation draft.");
}

export async function submitScopedWrittenRecommendation(
  token: string,
  payload: {
    confirmed_relationship: string;
    letter_text: string;
    recommender_title?: string;
    recommender_organization?: string;
    recommender_signature: string;
    confirm_original_authorship: boolean;
  }
): Promise<{
  invitation_id: string;
  submission_id: string;
  status: string;
  submission_method: string;
  confirmation_code: string;
  submitted_at: string;
  is_confidential: boolean;
}> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/recommendations/portal/${encodeURIComponent(token)}/submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseVaultResponse(res, "Could not submit written recommendation.");
}

export async function submitScopedUploadedRecommendation(
  token: string,
  params: {
    file: File;
    confirmed_relationship: string;
    recommender_signature: string;
    confirm_original_authorship: boolean;
    letter_text?: string;
    recommender_title?: string;
    recommender_organization?: string;
  }
): Promise<{
  invitation_id: string;
  submission_id: string;
  status: string;
  submission_method: string;
  confirmation_code: string;
  submitted_at: string;
  uploaded_filename: string;
  scan_status: string;
}> {
  const base = resolveApiBaseUrl();
  const formData = new FormData();
  formData.append("file", params.file);
  formData.append("confirmed_relationship", params.confirmed_relationship);
  formData.append("recommender_signature", params.recommender_signature);
  formData.append("confirm_original_authorship", params.confirm_original_authorship ? "true" : "false");
  if (params.letter_text) formData.append("letter_text", params.letter_text);
  if (params.recommender_title) formData.append("recommender_title", params.recommender_title);
  if (params.recommender_organization) formData.append("recommender_organization", params.recommender_organization);

  const res = await fetch(`${base}/recommendations/portal/${encodeURIComponent(token)}/submit-upload`, {
    method: "POST",
    body: formData,
  });
  return parseVaultResponse(res, "Could not upload and submit recommendation letter.");
}

// ============================================================================
// Milestone 3: University Requirements Intelligence, Readiness Engine,
// Source Evidence, & Administrative University Requirements Dashboard
// ============================================================================

export interface RequirementSourceItem {
  id: string;
  institution_id?: string | null;
  country_code?: string | null;
  source_title: string;
  official_source_url: string;
  publishing_institution: string;
  evidence_summary?: string | null;
  source_type: string;
  verification_status: string;
  retrieved_at?: string | null;
  verified_at?: string | null;
  reviewer_name?: string | null;
  reviewer_notes?: string | null;
  expires_at?: string | null;
  supported_requirements_count: number;
}

export interface InstitutionApplicationFeeItem {
  id: string;
  institution_id: string;
  country_code?: string | null;
  applicant_pathway: string;
  applicant_classification: string;
  degree_level: string;
  program_name_filter?: string | null;
  academic_year: string;
  intake_term?: string | null;
  application_cycle?: string | null;
  fee_amount?: number | null;
  fee_currency?: string | null;
  is_free_application: boolean;
  fee_waiver_available?: boolean | null;
  fee_waiver_eligibility_notes?: string | null;
  payment_notes?: string | null;
  source_id?: string | null;
  official_source_url: string;
  source_title: string;
  publishing_institution: string;
  verification_status: string;
  retrieved_at?: string | null;
  verified_at?: string | null;
  reviewer_name?: string | null;
  expires_at?: string | null;
}

export interface DeadlineRequirementItem {
  id: string;
  institution_id: string;
  program_name_filter?: string | null;
  applicant_type: string;
  applicant_classification?: string;
  degree_level?: string;
  deadline_type: string;
  intake_term: string;
  intake_date?: string | null;
  application_cycle?: string | null;
  is_rolling?: boolean;
  deadline_date?: string | null;
  deadline_time?: string | null;
  timezone?: string | null;
  is_firm: boolean;
  notification_date?: string | null;
  academic_year: string;
  notes?: string | null;
  days_remaining?: number | null;
  is_past?: boolean | null;
  source_name: string;
  source_url: string;
  verified_at?: string | null;
  verification_status: string;
}

export interface EvaluatedRequirementItem {
  requirement_id: string;
  institution_id: string;
  requirement_category: string;
  readiness_dimension: string;
  title: string;
  description?: string | null;
  applicant_pathway: string;
  applicant_classification: string;
  degree_level: string;
  degree_name?: string | null;
  program_name_filter?: string | null;
  academic_year: string;
  intake_term?: string | null;
  application_cycle?: string | null;
  criticality: "required" | "optional" | "conditional" | "unknown" | "not_applicable" | string;
  evaluation_state:
    | "completed"
    | "missing"
    | "in_progress"
    | "awaiting_verification"
    | "manual_review_required"
    | "deferred_coursework_pending"
    | "unknown"
    | "not_applicable"
    | string;
  reason: string;
  matched_evidence: string[];
  missing_items: string[];
  minimum_value?: string | null;
  maximum_value?: string | null;
  quantity_required: number;
  quantity_satisfied: number;
  connected_feature: string;
  connected_feature_href: string;
  verification_status: string;
  is_verified_official: boolean;
  counts_toward_readiness: boolean;
  source_id?: string | null;
  source_title: string;
  publishing_institution: string;
  official_source_url: string;
  evidence_summary?: string | null;
  retrieved_at?: string | null;
  verified_at?: string | null;
  reviewer_name?: string | null;
}

export interface InternationalQualificationEvaluation {
  system_code: string;
  system_label: string;
  country_code?: string | null;
  education_stage?: string | null;
  curriculum_name?: string | null;
  examination_system?: string | null;
  grading_scale_type?: string | null;
  original_grade_display?: string | null;
  subject_records: Array<Record<string, unknown>>;
  supported_stages: string[];
  policy_status:
    | "documented_direct_recognition"
    | "manual_institutional_evaluation_required"
    | "credential_equivalency_evidence_missing"
    | "profile_qualification_missing"
    | string;
  requires_manual_evaluation: boolean;
  missing_equivalency_evidence: string[];
  explanation: string;
  official_sources: Array<{ source_name: string; source_url: string }>;
}

export interface ReadinessDimensionProgress {
  dimension:
    | "academic_qualifications"
    | "documents"
    | "essays"
    | "recommendations"
    | "examinations"
    | "program_prerequisites"
    | string;
  mandatory_verified_total: number;
  mandatory_verified_completed: number;
  optional_total: number;
  unknown_or_unverified_total: number;
  manual_review_total: number;
  progress_pct?: number | null;
  status: string;
}

export interface ApplicationReadinessReport {
  application_id: string;
  institution_id: string;
  institution_name: string;
  country_code: string;
  program_name?: string | null;
  degree_level: string;
  applicant_pathway: "first_year" | "transfer" | string;
  applicant_classification: "domestic" | "international" | string;
  academic_year: string;
  intake_term?: string | null;
  readiness_status:
    | "not_started"
    | "needs_attention"
    | "in_progress"
    | "nearly_ready"
    | "ready_for_review"
    | "requirements_unavailable"
    | string;
  readiness_percentage: number;
  mandatory_verified_total: number;
  mandatory_verified_completed: number;
  mandatory_verified_missing: number;
  optional_total: number;
  conditional_total: number;
  unknown_total: number;
  awaiting_verification_total: number;
  manual_review_total: number;
  has_verified_requirements: boolean;
  partial_evaluation_warning?: string | null;
  deferred_coursework_notice?: string | null;
  is_snapshot_locked: boolean;
  evaluated_from_frozen_snapshot: boolean;
  most_recent_verification_at?: string | null;
  non_admission_probability_disclaimer: string;
  non_submission_disclaimer: string;
  dimensions: ReadinessDimensionProgress[];
}

export interface ApplicationRequirementsEvaluationPayload {
  readiness: ApplicationReadinessReport;
  international_qualification: InternationalQualificationEvaluation;
  applicable_requirements: EvaluatedRequirementItem[];
  mandatory_requirements: EvaluatedRequirementItem[];
  optional_requirements: EvaluatedRequirementItem[];
  conditional_requirements: EvaluatedRequirementItem[];
  unknown_requirements: EvaluatedRequirementItem[];
  completed_requirements: EvaluatedRequirementItem[];
  missing_requirements: EvaluatedRequirementItem[];
  awaiting_verification_requirements: EvaluatedRequirementItem[];
  manual_review_requirements: EvaluatedRequirementItem[];
  deadlines: DeadlineRequirementItem[];
  application_fees: InstitutionApplicationFeeItem[];
  sources: RequirementSourceItem[];
}

export interface InstitutionRequirementsOverviewSummary {
  institution_id: string;
  official_name: string;
  country_code: string;
  academic_year: string;
  has_researched_requirements: boolean;
  has_verified_requirements: boolean;
  total_requirements: number;
  verified_official_count: number;
  awaiting_review_count: number;
  expired_or_conflicting_count: number;
  first_year_requirements_count: number;
  transfer_requirements_count: number;
  categories_covered: string[];
  most_recent_verification_at?: string | null;
  coverage_notice?: string | null;
  deadlines: DeadlineRequirementItem[];
  application_fees: InstitutionApplicationFeeItem[];
  sources: RequirementSourceItem[];
}

export interface RequirementIssueReportItem {
  id: string;
  application_id?: string | null;
  institution_id: string;
  institution_name?: string | null;
  requirement_id?: string | null;
  requirement_title?: string | null;
  applicant_pathway: string;
  issue_type: string;
  description: string;
  suggested_official_url?: string | null;
  status: string;
  admin_resolution_notes?: string | null;
  reviewed_at?: string | null;
  created_at: string;
}

export interface RequirementChangeAuditItem {
  id: string;
  entity_type: string;
  requirement_id?: string | null;
  source_id?: string | null;
  institution_id?: string | null;
  action: string;
  from_verification_status?: string | null;
  to_verification_status?: string | null;
  actor_user_id?: string | null;
  actor_email?: string | null;
  actor_role: string;
  reason_or_notes?: string | null;
  change_diff: Record<string, unknown>;
  created_at: string;
}

export interface AdminCountryCoverageMetric {
  country_code: string;
  total_catalog_institutions: number;
  researched_institutions: number;
  verified_institutions: number;
  first_year_verified_institutions: number;
  transfer_verified_institutions: number;
}

export interface AdminRequirementRow {
  id: string;
  institution_id: string;
  institution_name: string;
  country_code: string;
  requirement_category: string;
  title: string;
  description?: string | null;
  institution_specific_notes?: string | null;
  applicant_type: string;
  applicant_classification: string;
  degree_level: string;
  degree_name?: string | null;
  program_name_filter?: string | null;
  academic_year: string;
  intake_term?: string | null;
  application_cycle?: string | null;
  importance: string;
  quantity: number;
  minimum_value?: string | null;
  maximum_value?: string | null;
  fee_amount?: number | null;
  fee_currency?: string | null;
  fee_waiver_available?: boolean | null;
  verification_status: string;
  source_id?: string | null;
  source_name: string;
  source_url: string;
  evidence_summary?: string | null;
  retrieved_at?: string | null;
  verified_at?: string | null;
  reviewer_name?: string | null;
  reviewer_notes?: string | null;
  expires_at?: string | null;
  updated_at?: string | null;
}

export interface AdminRequirementsDashboardPayload {
  total_catalog_institutions: number;
  institutions_with_researched_requirements: number;
  institutions_with_verified_requirements: number;
  first_year_researched_institutions: number;
  first_year_verified_institutions: number;
  transfer_researched_institutions: number;
  transfer_verified_institutions: number;
  total_requirement_records: number;
  verified_official_requirements: number;
  requirements_awaiting_review: number;
  expired_requirements: number;
  conflicting_requirements: number;
  rejected_requirements: number;
  missing_source_evidence_count: number;
  open_student_issue_reports: number;
  supported_categories: string[];
  supported_verification_statuses: string[];
  coverage_by_country: AdminCountryCoverageMetric[];
  requirements: AdminRequirementRow[];
  sources: RequirementSourceItem[];
  issue_reports: RequirementIssueReportItem[];
}

export interface AdminRequirementCreatePayload {
  institution_id: string;
  requirement_category: string;
  title: string;
  description?: string | null;
  institution_specific_notes?: string | null;
  applicant_pathway?: string;
  applicant_classification?: string;
  degree_level?: string;
  degree_name?: string | null;
  program_name_filter?: string | null;
  academic_year?: string;
  intake_term?: string | null;
  application_cycle?: string | null;
  importance?: string;
  quantity?: number;
  minimum_value?: string | null;
  maximum_value?: string | null;
  fee_amount?: number | null;
  fee_currency?: string | null;
  fee_waiver_available?: boolean | null;
  fee_waiver_eligibility_notes?: string | null;
  verification_status?: string;
  source: {
    source_title: string;
    official_source_url: string;
    publishing_institution: string;
    evidence_summary?: string | null;
    source_type?: string;
  };
}

export async function fetchInstitutionRequirementsSummary(
  institutionId: string,
  academicYear: string = "2026-2027"
): Promise<InstitutionRequirementsOverviewSummary> {
  const base = resolveApiBaseUrl();
  const res = await fetch(
    `${base}/institutions/${encodeURIComponent(institutionId)}/requirements/summary?academic_year=${encodeURIComponent(academicYear)}`
  );
  return parseBuilderResponse<InstitutionRequirementsOverviewSummary>(
    res,
    "Could not load institution requirements summary."
  );
}

export async function fetchApplicationRequirementsEvaluation(
  applicationId: string
): Promise<ApplicationRequirementsEvaluationPayload> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/applications/${encodeURIComponent(applicationId)}/requirements`, {
    headers: { ...auth.getAuthHeader() },
  });
  return parseBuilderResponse<ApplicationRequirementsEvaluationPayload>(
    res,
    "Could not load application requirements evaluation."
  );
}

export async function fetchApplicationReadinessReport(
  applicationId: string
): Promise<ApplicationReadinessReport> {
  const base = resolveApiBaseUrl();
  const res = await fetch(
    `${base}/applications/${encodeURIComponent(applicationId)}/requirements/readiness`,
    {
      headers: { ...auth.getAuthHeader() },
    }
  );
  return parseBuilderResponse<ApplicationReadinessReport>(
    res,
    "Could not load application readiness report."
  );
}

export async function refreshApplicationRequirementsReadiness(
  applicationId: string
): Promise<ApplicationRequirementsEvaluationPayload> {
  const base = resolveApiBaseUrl();
  const res = await fetch(
    `${base}/applications/${encodeURIComponent(applicationId)}/requirements/refresh`,
    {
      method: "POST",
      headers: { ...auth.getAuthHeader() },
    }
  );
  return parseBuilderResponse<ApplicationRequirementsEvaluationPayload>(
    res,
    "Could not recalculate application readiness."
  );
}

export async function reportApplicationRequirementIssue(
  applicationId: string,
  payload: {
    requirement_id?: string | null;
    issue_type: string;
    description: string;
    suggested_official_url?: string | null;
  }
): Promise<RequirementIssueReportItem> {
  const base = resolveApiBaseUrl();
  const res = await fetch(
    `${base}/applications/${encodeURIComponent(applicationId)}/requirements/report-issue`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json", ...auth.getAuthHeader() },
      body: JSON.stringify(payload),
    }
  );
  return parseBuilderResponse<RequirementIssueReportItem>(
    res,
    "Could not submit requirement issue report."
  );
}

export async function fetchAdminUniversityRequirementsDashboard(
  params: {
    q?: string;
    country?: string;
    applicant_pathway?: string;
    verification_status?: string;
    category?: string;
    limit?: number;
  } = {},
  customHeaders?: Record<string, string>
): Promise<AdminRequirementsDashboardPayload> {
  const base = resolveApiBaseUrl();
  const qs = new URLSearchParams();
  if (params.q) qs.set("q", params.q);
  if (params.country) qs.set("country", params.country);
  if (params.applicant_pathway) qs.set("applicant_pathway", params.applicant_pathway);
  if (params.verification_status) qs.set("verification_status", params.verification_status);
  if (params.category) qs.set("category", params.category);
  if (params.limit) qs.set("limit", String(params.limit));
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const res = await fetch(`${base}/admin/university-requirements${suffix}`, {
    headers: customHeaders ? { ...customHeaders } : { ...auth.getAuthHeader() },
  });
  return parseBuilderResponse<AdminRequirementsDashboardPayload>(
    res,
    "Could not load administrative university requirements dashboard."
  );
}

export async function createAdminUniversityRequirement(
  payload: AdminRequirementCreatePayload,
  customHeaders?: Record<string, string>
): Promise<AdminRequirementRow> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/admin/university-requirements`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(customHeaders ? customHeaders : auth.getAuthHeader()),
    },
    body: JSON.stringify(payload),
  });
  return parseBuilderResponse<AdminRequirementRow>(res, "Could not create university requirement.");
}

export async function updateAdminUniversityRequirement(
  requirementId: string,
  payload: Record<string, unknown>,
  customHeaders?: Record<string, string>
): Promise<AdminRequirementRow> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/admin/university-requirements/${encodeURIComponent(requirementId)}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      ...(customHeaders ? customHeaders : auth.getAuthHeader()),
    },
    body: JSON.stringify(payload),
  });
  return parseBuilderResponse<AdminRequirementRow>(res, "Could not update university requirement.");
}

export async function decideAdminUniversityRequirement(
  requirementId: string,
  action: "verify" | "reject" | "expire",
  reviewerNotes: string,
  customHeaders?: Record<string, string>
): Promise<AdminRequirementRow> {
  const base = resolveApiBaseUrl();
  const res = await fetch(
    `${base}/admin/university-requirements/${encodeURIComponent(requirementId)}/${action}`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(customHeaders ? customHeaders : auth.getAuthHeader()),
      },
      body: JSON.stringify({ reviewer_notes: reviewerNotes }),
    }
  );
  return parseBuilderResponse<AdminRequirementRow>(
    res,
    `Could not ${action} university requirement.`
  );
}

export async function fetchAdminRequirementChangeHistory(
  requirementId: string,
  customHeaders?: Record<string, string>
): Promise<RequirementChangeAuditItem[]> {
  const base = resolveApiBaseUrl();
  const res = await fetch(
    `${base}/admin/university-requirements/${encodeURIComponent(requirementId)}/history`,
    {
      headers: customHeaders ? { ...customHeaders } : { ...auth.getAuthHeader() },
    }
  );
  return parseBuilderResponse<RequirementChangeAuditItem[]>(
    res,
    "Could not load requirement audit history."
  );
}

export async function bulkImportAdminUniversityRequirements(
  items: AdminRequirementCreatePayload[],
  importNotes?: string,
  customHeaders?: Record<string, string>
): Promise<{ imported_count: number; items: AdminRequirementRow[] }> {
  const base = resolveApiBaseUrl();
  const res = await fetch(`${base}/admin/university-requirements/bulk-import`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(customHeaders ? customHeaders : auth.getAuthHeader()),
    },
    body: JSON.stringify({ items, import_notes: importNotes }),
  });
  return parseBuilderResponse(res, "Bulk requirement import failed.");
}

export async function exportAdminUniversityRequirements(
  format: "json" | "csv",
  params: { country?: string; verification_status?: string } = {},
  customHeaders?: Record<string, string>
): Promise<string> {
  const base = resolveApiBaseUrl();
  const qs = new URLSearchParams({ format });
  if (params.country) qs.set("country", params.country);
  if (params.verification_status) qs.set("verification_status", params.verification_status);
  const res = await fetch(`${base}/admin/university-requirements/export?${qs.toString()}`, {
    headers: customHeaders ? { ...customHeaders } : { ...auth.getAuthHeader() },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new NativeBuilderApiError(err?.detail || "Export failed.", res.status);
  }
  return res.text();
}

export async function resolveAdminRequirementIssueReport(
  issueId: string,
  payload: { status: "resolved" | "dismissed" | "under_review"; admin_resolution_notes: string },
  customHeaders?: Record<string, string>
): Promise<RequirementIssueReportItem> {
  const base = resolveApiBaseUrl();
  const res = await fetch(
    `${base}/admin/university-requirements/issues/${encodeURIComponent(issueId)}/resolve`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(customHeaders ? customHeaders : auth.getAuthHeader()),
      },
      body: JSON.stringify(payload),
    }
  );
  return parseBuilderResponse<RequirementIssueReportItem>(
    res,
    "Could not update student issue report."
  );
}
