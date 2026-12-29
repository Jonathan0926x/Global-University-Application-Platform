"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  ArrowRightLeft,
  Award,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Copy,
  ExternalLink,
  FileCheck2,
  FileText,
  GraduationCap,
  HelpCircle,
  Loader2,
  Lock,
  PenLine,
  Plus,
  Save,
  Send,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
  Users,
} from "lucide-react";
import {
  addProfileActivity,
  ApplicationBuilderState,
  BuilderDynamicQuestion,
  BuilderQuestionAnswerPatch,
  confirmApplicationBuilderReview,
  countryCodeToFlag,
  createDocumentChecklistRecord,
  createRecommender,
  createStudentEssay,
  duplicateStudentEssay,
  fetchApplicationBuilderState,
  inviteApplicationRecommender,
  linkDocumentRecordToApplication,
  linkRecommenderToApplication,
  NativeBuilderApiError,
  RecommenderInviteResult,
  reportExternalApplicationSubmission,
  saveApplicationBuilderDraft,
  submitApplicationViaEngine,
  updateStudentEssay,
  validateApplicationBuilder,
  withdrawApplication,
} from "@/lib/api-client";
import { ApplicationDestinationAction } from "@/components/applications/ApplicationDestinationAction";
import { ApplicationDocumentChecklistPanel } from "@/components/applications/ApplicationDocumentChecklistPanel";
import { ApplicationProfileSnapshotPanel } from "@/components/applications/ApplicationProfileSnapshotPanel";
import { auth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";

type BuilderSectionKey =
  | "personal_info"
  | "education"
  | "academic_interests"
  | "activities"
  | "essays"
  | "recommendations"
  | "documents"
  | "university_questions"
  | "review_submit";

interface QuestionDraftValue {
  text: string;
  multi: string[];
  documentId: string;
  saveShared: boolean;
  reuseShared: boolean;
}

function evaluateClientConditionalRule(
  rule: BuilderDynamicQuestion["conditional_rule"],
  answersByKey: Record<string, unknown>
): boolean {
  if (!rule || !rule.depends_on_key) return true;
  const depKey = rule.depends_on_key;
  if (!(depKey in answersByKey)) return false;
  const actual = answersByKey[depKey];
  if (actual === null || actual === undefined || actual === "") return false;
  const op = (rule.operator || "equals").toLowerCase();
  const expected = rule.value;

  if (op === "truthy") {
    if (typeof actual === "string") {
      return ["yes", "true", "1"].includes(actual.trim().toLowerCase());
    }
    return Boolean(actual);
  }
  if (op === "equals") {
    if (typeof actual === "string" && typeof expected === "string") {
      return actual.trim().toLowerCase() === expected.trim().toLowerCase();
    }
    return actual === expected;
  }
  if (op === "not_equals") {
    if (typeof actual === "string" && typeof expected === "string") {
      return actual.trim().toLowerCase() !== expected.trim().toLowerCase();
    }
    return actual !== expected;
  }
  if (op === "in") {
    if (Array.isArray(expected)) {
      if (Array.isArray(actual)) {
        return actual.some((item) => expected.includes(item));
      }
      return expected.map((v) => String(v).toLowerCase()).includes(String(actual).toLowerCase());
    }
  }
  return true;
}

function countWords(text: string): number {
  const clean = text.trim();
  if (!clean) return 0;
  return clean.split(/\s+/).length;
}

export default function NativeApplicationBuilderPage() {
  const params = useParams<{ applicationId: string }>();
  const applicationId = typeof params?.applicationId === "string" ? params.applicationId : "";
  const { t, language } = useI18n();

  const [mounted, setMounted] = useState(false);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(false);
  const [state, setState] = useState<ApplicationBuilderState | null>(null);
  const [loading, setLoading] = useState(true);
  const [pathwayDeniedMessage, setPathwayDeniedMessage] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [activeSection, setActiveSection] = useState<BuilderSectionKey>("personal_info");

  // Draft form states for Sections 1, 2, 3, and 8
  const [personalDraft, setPersonalDraft] = useState<Record<string, string>>({});
  const [fyEduDraft, setFyEduDraft] = useState<Record<string, string>>({});
  const [trEduDraft, setTrEduDraft] = useState<Record<string, string>>({});
  const [academicDraft, setAcademicDraft] = useState<Record<string, string>>({});
  const [questionDrafts, setQuestionDrafts] = useState<Record<string, QuestionDraftValue>>({});

  // Section 4 inline quick-add activity
  const [actName, setActName] = useState("");
  const [actCategory, setActCategory] = useState("leadership");
  const [actOrg, setActOrg] = useState("");
  const [actRole, setActRole] = useState("");
  const [actDesc, setActDesc] = useState("");
  const [addingActivity, setAddingActivity] = useState(false);

  // Section 5 inline essay editor
  const [editingEssayId, setEditingEssayId] = useState<string>("");
  const [essayTitle, setEssayTitle] = useState("");
  const [essayType, setEssayType] = useState("personal_statement");
  const [essayScope, setEssayScope] = useState<"application_specific" | "shared_library">("application_specific");
  const [essayWordLimit, setEssayWordLimit] = useState("650");
  const [essayBody, setEssayBody] = useState("");
  const [savingEssay, setSavingEssay] = useState(false);

  // Section 6 inline recommender + invite token display
  const [recName, setRecName] = useState("");
  const [recEmail, setRecEmail] = useState("");
  const [recType, setRecType] = useState("teacher");
  const [recSubject, setRecSubject] = useState("");
  const [recRole, setRecRole] = useState("Academic Teacher Recommendation");
  const [addingRec, setAddingRec] = useState(false);
  const [generatedInvites, setGeneratedInvites] = useState<Record<string, RecommenderInviteResult>>({});
  const [copiedInviteId, setCopiedInviteId] = useState<string | null>(null);

  // Section 7 inline document checklist record
  const [docCategory, setDocCategory] = useState("transcripts");
  const [docTitle, setDocTitle] = useState("");
  const [docIssuer, setDocIssuer] = useState("");
  const [docStatus, setDocStatus] = useState("ready");
  const [addingDoc, setAddingDoc] = useState(false);

  // Section 9 review confirmation & submission engine
  const [confirmAccurateChecked, setConfirmAccurateChecked] = useState(false);
  const [confirmSubmitConsent, setConfirmSubmitConsent] = useState(false);
  const [extConfNumber, setExtConfNumber] = useState("");
  const [extSubmittedVia, setExtSubmittedVia] = useState("Official External University Portal");
  const [extNote, setExtNote] = useState("");
  const [confirmExternalLock, setConfirmExternalLock] = useState(false);

  // Action feedback banners
  const [savingDraft, setSavingDraft] = useState(false);
  const [confirmingReview, setConfirmingReview] = useState(false);
  const [submittingEngine, setSubmittingEngine] = useState(false);
  const [reportingExternal, setReportingExternal] = useState(false);
  const [feedback, setFeedback] = useState<{ kind: "success" | "error" | "info"; text: string } | null>(null);

  useEffect(() => {
    setMounted(true);
    const sync = () => setIsAuthenticated(auth.getSession().isAuthenticated);
    sync();
    return auth.onAuthChange(sync);
  }, []);

  const hydrateFromBuilderState = useCallback((data: ApplicationBuilderState) => {
    setState(data);
    const pi = data.sections.personal_info;
    setPersonalDraft({
      first_name: pi.first_name || "",
      middle_name: pi.middle_name || "",
      last_name: pi.last_name || "",
      preferred_first_name: pi.preferred_first_name || "",
      date_of_birth: pi.date_of_birth || "",
      phone_number: pi.phone_number || "",
      country_code: pi.country_code || "",
      country_of_residence: pi.country_of_residence || "",
      address_line_1: pi.address_line_1 || "",
      city: pi.city || "",
      state_province: pi.state_province || "",
      postal_code: pi.postal_code || "",
      emergency_contact_name: pi.emergency_contact_name || "",
      emergency_contact_relationship: pi.emergency_contact_relationship || "",
      emergency_contact_phone: pi.emergency_contact_phone || "",
    });

    if (data.sections.first_year_education) {
      const fy = data.sections.first_year_education;
      setFyEduDraft({
        secondary_school_name: fy.secondary_school_name || "",
        secondary_school_country: fy.secondary_school_country || "",
        secondary_school_city: fy.secondary_school_city || "",
        graduation_date: fy.graduation_date || "",
        high_school_curriculum: fy.high_school_curriculum || "",
        examination_system: fy.examination_system || "",
        predicted_or_final_results: fy.predicted_or_final_results || "",
        secondary_gpa: fy.secondary_gpa !== null && fy.secondary_gpa !== undefined ? String(fy.secondary_gpa) : "",
        secondary_gpa_scale:
          fy.secondary_gpa_scale !== null && fy.secondary_gpa_scale !== undefined
            ? String(fy.secondary_gpa_scale)
            : "20",
        counselor_name: fy.counselor_name || "",
        counselor_email: fy.counselor_email || "",
      });
    }

    if (data.sections.transfer_education) {
      const tr = data.sections.transfer_education;
      setTrEduDraft({
        current_institution_name: tr.current_institution_name || "",
        current_institution_country: tr.current_institution_country || "",
        academic_standing: tr.academic_standing || "good_standing",
        cumulative_college_gpa:
          tr.cumulative_college_gpa !== null && tr.cumulative_college_gpa !== undefined
            ? String(tr.cumulative_college_gpa)
            : "",
        gpa_scale: tr.gpa_scale !== null && tr.gpa_scale !== undefined ? String(tr.gpa_scale) : "4.0",
        earned_credits:
          tr.earned_credits !== null && tr.earned_credits !== undefined ? String(tr.earned_credits) : "0",
        credit_system: tr.credit_system || "semester_hours",
        transcript_status: tr.transcript_status || "pending",
        syllabus_status: tr.syllabus_status || "not_started",
      });
    }

    const ac = data.sections.academic_interests;
    setAcademicDraft({
      intended_major: ac.intended_major || "",
      secondary_major_or_interest: ac.secondary_major_or_interest || "",
      degree_type: ac.degree_type || "bachelors",
      intended_term: ac.intended_term || "Fall 2027",
      campus_preference: ac.campus_preference || "Main Campus",
      program_notes: ac.program_notes || "",
    });

    const qMap: Record<string, QuestionDraftValue> = {};
    for (const q of data.sections.university_questions) {
      const multiVal = Array.isArray(q.effective_response_json)
        ? (q.effective_response_json as unknown[]).map((v) => String(v))
        : [];
      qMap[q.question_key] = {
        text: q.effective_response_text || "",
        multi: multiVal,
        documentId: q.document_record_id || "",
        saveShared: false,
        reuseShared: false,
      };
    }
    setQuestionDrafts(qMap);
    setConfirmAccurateChecked(Boolean(data.validation.student_confirmed_review));
  }, []);

  const loadBuilder = useCallback(async () => {
    if (!applicationId || !auth.getSession().isAuthenticated) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setLoadError(null);
    setPathwayDeniedMessage(null);
    try {
      const res = await fetchApplicationBuilderState(applicationId);
      hydrateFromBuilderState(res);
    } catch (err) {
      if (err instanceof NativeBuilderApiError && err.status === 403) {
        setPathwayDeniedMessage(err.message);
      } else {
        setLoadError(
          err instanceof Error ? err.message : "Could not load Native Application Builder."
        );
      }
    } finally {
      setLoading(false);
    }
  }, [applicationId, hydrateFromBuilderState]);

  useEffect(() => {
    loadBuilder();
  }, [loadBuilder, isAuthenticated]);

  // Live conditional evaluation for Section 8 Dynamic Question Engine
  const liveAnswersByKey = useMemo(() => {
    const map: Record<string, unknown> = {};
    if (!state) return map;
    for (const q of state.sections.university_questions) {
      const d = questionDrafts[q.question_key];
      if (!d) continue;
      if (q.input_type === "multi_select") {
        if (d.multi.length > 0) map[q.question_key] = d.multi;
      } else if (q.input_type === "file_attachment") {
        if (d.documentId) map[q.question_key] = d.documentId;
      } else if (d.text.trim() !== "") {
        map[q.question_key] = d.text.trim();
      }
    }
    return map;
  }, [state, questionDrafts]);

  const visibleDynamicQuestions = useMemo(() => {
    if (!state) return [];
    return state.sections.university_questions.filter((q) =>
      evaluateClientConditionalRule(q.conditional_rule, liveAnswersByKey)
    );
  }, [state, liveAnswersByKey]);

  const buildDraftPatchPayload = useCallback(() => {
    if (!state) return {};
    const pathway = state.application.applicant_type;
    const questionAnswers: BuilderQuestionAnswerPatch[] = state.sections.university_questions.map((q) => {
      const d = questionDrafts[q.question_key] || {
        text: "",
        multi: [],
        documentId: "",
        saveShared: false,
        reuseShared: false,
      };
      if (q.input_type === "multi_select") {
        return {
          prompt_id: q.prompt_id,
          question_key: q.question_key,
          response_text: d.multi.join(", ") || null,
          response_json: d.multi,
          save_to_shared_profile: d.saveShared && q.allow_reuse && q.scope === "shared",
          reuse_shared_answer: d.reuseShared,
        };
      }
      if (q.input_type === "file_attachment") {
        return {
          prompt_id: q.prompt_id,
          question_key: q.question_key,
          response_text: d.documentId ? "Attached credential record" : null,
          document_record_id: d.documentId || null,
          save_to_shared_profile: false,
          reuse_shared_answer: false,
        };
      }
      return {
        prompt_id: q.prompt_id,
        question_key: q.question_key,
        response_text: d.text,
        save_to_shared_profile: d.saveShared && q.allow_reuse && q.scope === "shared",
        reuse_shared_answer: d.reuseShared,
      };
    });

    return {
      personal_info: personalDraft,
      first_year_education:
        pathway === "first_year"
          ? {
              ...fyEduDraft,
              secondary_gpa: fyEduDraft.secondary_gpa ? Number(fyEduDraft.secondary_gpa) : null,
              secondary_gpa_scale: fyEduDraft.secondary_gpa_scale
                ? Number(fyEduDraft.secondary_gpa_scale)
                : 20,
            }
          : undefined,
      transfer_education:
        pathway === "transfer"
          ? {
              ...trEduDraft,
              cumulative_college_gpa: trEduDraft.cumulative_college_gpa
                ? Number(trEduDraft.cumulative_college_gpa)
                : null,
              gpa_scale: trEduDraft.gpa_scale ? Number(trEduDraft.gpa_scale) : 4.0,
              earned_credits: trEduDraft.earned_credits ? Number(trEduDraft.earned_credits) : 0,
            }
          : undefined,
      academic_interests: academicDraft,
      question_answers: questionAnswers,
    };
  }, [state, personalDraft, fyEduDraft, trEduDraft, academicDraft, questionDrafts]);

  const handleSaveDraft = async () => {
    if (!state || savingDraft) return;
    setSavingDraft(true);
    setFeedback(null);
    try {
      const updated = await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
      hydrateFromBuilderState(updated);
      setFeedback({
        kind: "success",
        text: `Application draft saved (${updated.validation.completion_pct}% complete).`,
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Failed to save application draft.",
      });
    } finally {
      setSavingDraft(false);
    }
  };

  const handleReuseSharedQuestionAnswer = async (q: BuilderDynamicQuestion) => {
    if (!q.allow_reuse || q.scope !== "shared") return;
    setSavingDraft(true);
    setFeedback(null);
    try {
      const updated = await saveApplicationBuilderDraft(applicationId, {
        question_answers: [
          {
            prompt_id: q.prompt_id,
            question_key: q.question_key,
            reuse_shared_answer: true,
          },
        ],
      });
      hydrateFromBuilderState(updated);
      setFeedback({
        kind: "success",
        text: "Reused your saved Universal Profile answer for this question.",
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not reuse saved answer.",
      });
    } finally {
      setSavingDraft(false);
    }
  };

  const handleAddActivity = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!actName.trim() || addingActivity) return;
    setAddingActivity(true);
    setFeedback(null);
    try {
      await addProfileActivity({
        category: actCategory,
        activity_name: actName.trim(),
        organization: actOrg.trim() || undefined,
        role_title: actRole.trim() || undefined,
        description: actDesc.trim() || undefined,
      });
      setActName("");
      setActOrg("");
      setActRole("");
      setActDesc("");
      const refreshed = await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
      hydrateFromBuilderState(refreshed);
      setFeedback({ kind: "success", text: "Activity added to your reusable student profile and draft saved." });
    } catch (err) {
      setFeedback({ kind: "error", text: err instanceof Error ? err.message : "Could not save activity." });
    } finally {
      setAddingActivity(false);
    }
  };

  const handleSaveEssay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!essayTitle.trim() || savingEssay) return;
    setSavingEssay(true);
    setFeedback(null);
    try {
      const wl = essayWordLimit.trim() ? Number(essayWordLimit) : undefined;
      if (editingEssayId) {
        await updateStudentEssay(editingEssayId, {
          title: essayTitle.trim(),
          essay_type: essayType,
          body_text: essayBody,
          word_limit: wl ?? null,
          application_id: essayScope === "application_specific" ? applicationId : null,
        });
      } else {
        await createStudentEssay({
          title: essayTitle.trim(),
          essay_type: essayType,
          body_text: essayBody,
          word_limit: wl,
          application_id: essayScope === "application_specific" ? applicationId : undefined,
        });
      }
      setEditingEssayId("");
      setEssayTitle("");
      setEssayBody("");
      const refreshed = await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
      hydrateFromBuilderState(refreshed);
      setFeedback({ kind: "success", text: "Essay draft and application sections saved." });
    } catch (err) {
      setFeedback({ kind: "error", text: err instanceof Error ? err.message : "Could not save essay." });
    } finally {
      setSavingEssay(false);
    }
  };

  const handleAddAndAssignRecommender = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recName.trim() || addingRec) return;
    setAddingRec(true);
    setFeedback(null);
    try {
      const created = await createRecommender({
        recommender_type: recType,
        full_name: recName.trim(),
        email: recEmail.trim() || undefined,
        title_or_subject: recSubject.trim() || undefined,
      });
      await linkRecommenderToApplication({
        application_id: applicationId,
        recommender_id: created.id,
        requirement_role: recRole,
      });
      setRecName("");
      setRecEmail("");
      setRecSubject("");
      const refreshed = await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
      hydrateFromBuilderState(refreshed);
      setFeedback({
        kind: "success",
        text: "Recommender assigned and draft saved. Generate their isolated one-time Recommender Portal link below.",
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not assign recommender.",
      });
    } finally {
      setAddingRec(false);
    }
  };

  const handleGenerateRecommenderInvite = async (recommendationId: string) => {
    setFeedback(null);
    try {
      const inv = await inviteApplicationRecommender(applicationId, recommendationId, {
        is_confidential: true,
        student_waived_right_of_access: true,
      });
      setGeneratedInvites((prev) => ({ ...prev, [recommendationId]: inv }));
      const refreshed = await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
      hydrateFromBuilderState(refreshed);
      setFeedback({
        kind: "success",
        text: "Generated isolated one-time Confidential Recommender Portal link.",
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not generate recommender invitation.",
      });
    }
  };

  const handleAddAndLinkDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!docTitle.trim() || addingDoc) return;
    setAddingDoc(true);
    setFeedback(null);
    try {
      await createDocumentChecklistRecord({
        document_category: docCategory,
        title: docTitle.trim(),
        issuing_institution: docIssuer.trim() || undefined,
        readiness_status: docStatus,
        link_application_ids: [applicationId],
      });
      setDocTitle("");
      setDocIssuer("");
      const refreshed = await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
      hydrateFromBuilderState(refreshed);
      setFeedback({
        kind: "success",
        text: "Credential checklist record linked and application draft saved.",
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not add document checklist record.",
      });
    } finally {
      setAddingDoc(false);
    }
  };

  const handleConfirmReview = async () => {
    if (!state || confirmingReview) return;
    setConfirmingReview(true);
    setFeedback(null);
    try {
      // Save latest unsaved edits first if needed, then validate & confirm review
      await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
      await confirmApplicationBuilderReview(applicationId, confirmAccurateChecked);
      const refreshed = await fetchApplicationBuilderState(applicationId);
      hydrateFromBuilderState(refreshed);
      setFeedback({
        kind: "success",
        text: "Application review confirmed! Your application is now Ready to Submit.",
      });
    } catch (err) {
      const refreshed = await fetchApplicationBuilderState(applicationId).catch(() => null);
      if (refreshed) hydrateFromBuilderState(refreshed);
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not confirm application review.",
      });
    } finally {
      setConfirmingReview(false);
    }
  };

  const handleEngineSubmit = async (mode: "native" | "external_handoff") => {
    if (!state || submittingEngine) return;
    setSubmittingEngine(true);
    setFeedback(null);
    try {
      const idemKey = `ug-${applicationId.slice(0, 8)}-${mode}-${Date.now()}`;
      const res = await submitApplicationViaEngine(applicationId, {
        idempotency_key: idemKey,
        submission_mode: mode,
        confirm_submission_consent: confirmSubmitConsent,
        applicant_pathway_assertion: state.application.applicant_type,
      });
      const refreshed = await fetchApplicationBuilderState(applicationId);
      hydrateFromBuilderState(refreshed);
      setFeedback({
        kind: res.submitted_natively || res.external_handoff_only ? "success" : "error",
        text: res.message,
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Submission operation failed.",
      });
    } finally {
      setSubmittingEngine(false);
    }
  };

  const handleSelfReportExternal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!state || reportingExternal) return;
    if (!confirmExternalLock) {
      setFeedback({
        kind: "error",
        text: "Please check the confirmation box acknowledging that recording an external submission locks this application's snapshot.",
      });
      return;
    }
    setReportingExternal(true);
    setFeedback(null);
    try {
      await reportExternalApplicationSubmission(applicationId, {
        external_confirmation_number: extConfNumber.trim() || undefined,
        submitted_via: extSubmittedVia.trim() || undefined,
        note: extNote.trim() || undefined,
        confirm_snapshot_lock: true,
      });
      setExtConfNumber("");
      setExtNote("");
      const refreshed = await fetchApplicationBuilderState(applicationId);
      hydrateFromBuilderState(refreshed);
      setFeedback({
        kind: "success",
        text: "Recorded self-reported external submission (clearly distinguished from UniGlobe native submission and institutional confirmation).",
      });
    } catch (err) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Could not record external submission.",
      });
    } finally {
      setReportingExternal(false);
    }
  };

  if (!mounted || (isAuthenticated && loading)) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-16 text-center">
        <Loader2 className="mx-auto h-7 w-7 animate-spin text-indigo-600" />
        <p className="mt-3 text-sm font-medium text-zinc-600">
          Loading 9-Section Native Application Builder...
        </p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <div
          data-testid="builder-auth-required"
          className="rounded-3xl border border-zinc-200 bg-white p-8 text-center shadow-2xs space-y-3"
        >
          <Lock className="mx-auto h-8 w-8 text-indigo-600" />
          <h1 className="text-xl font-extrabold text-zinc-950">Sign In Required</h1>
          <p className="text-xs text-zinc-600">
            Please sign in to your First-Year or Transfer student account to open your Native Application Builder.
          </p>
          <Link
            href="/login"
            className="inline-flex items-center rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-indigo-700"
          >
            Sign In to UniGlobe
          </Link>
        </div>
      </div>
    );
  }

  if (pathwayDeniedMessage) {
    const activeSessionPw = auth.getSession().user?.applicantType;
    const portalHref = activeSessionPw === "transfer" ? "/transfer" : "/first-year";
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <div
          role="alert"
          data-testid="pathway-access-denied"
          className="rounded-3xl border border-amber-200 bg-amber-50 p-8 space-y-4"
        >
          <div className="flex items-center gap-2.5 text-amber-950">
            <ShieldAlert className="h-6 w-6 text-amber-700 shrink-0" />
            <h1 className="text-lg font-extrabold">
              Separate Student Pathway Boundary Enforced
            </h1>
          </div>
          <p className="text-xs text-amber-900 leading-relaxed">{pathwayDeniedMessage}</p>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href={portalHref}
              className="rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
            >
              Return to My Student OS
            </Link>
            <Link
              href="/settings"
              className="rounded-xl border border-amber-300 bg-white px-4 py-2 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              Account Pathway Settings
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (loadError || !state) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <div
          role="alert"
          data-testid="builder-load-error"
          className="rounded-3xl border border-red-200 bg-red-50 p-8 text-center space-y-3"
        >
          <AlertCircle className="mx-auto h-8 w-8 text-red-600" />
          <h1 className="text-lg font-extrabold text-red-950">Application Builder Unavailable</h1>
          <p className="text-xs text-red-900">{loadError || "Application workspace not found."}</p>
          <div className="flex justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={loadBuilder}
              className="rounded-xl bg-red-700 px-4 py-2 text-xs font-bold text-white"
            >
              Retry
            </button>
            <Link
              href="/applications"
              className="rounded-xl border border-zinc-200 bg-white px-4 py-2 text-xs font-semibold text-zinc-800"
            >
              My Applications
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const isTransfer = state.application.applicant_type === "transfer";
  const isLockedSubmitted =
    state.application.status === "submitted_through_uniglobe" ||
    state.application.status === "submission_confirmed";

  const sectionsMeta: Array<{
    key: BuilderSectionKey;
    label: string;
    statusKey: string;
    icon: React.ComponentType<{ className?: string }>;
  }> = [
    {
      key: "personal_info",
      label: t("builder.sec1_title", "1. Personal Information"),
      statusKey: "personal_info",
      icon: UserCheck,
    },
    {
      key: "education",
      label: isTransfer
        ? t("builder.sec2_tr_title", "2. College History & Transfer Credits")
        : t("builder.sec2_fy_title", "2. Secondary School & Exam History"),
      statusKey: "education",
      icon: isTransfer ? ArrowRightLeft : GraduationCap,
    },
    {
      key: "academic_interests",
      label: t("builder.sec3_title", "3. Academic Interests"),
      statusKey: "academic_interests",
      icon: BookOpen,
    },
    {
      key: "activities",
      label: t("builder.sec4_title", "4. Activities & Experience"),
      statusKey: "activities",
      icon: Award,
    },
    {
      key: "essays",
      label: t("builder.sec5_title", "5. Essays & Written Responses"),
      statusKey: "essays",
      icon: PenLine,
    },
    {
      key: "recommendations",
      label: t("builder.sec6_title", "6. Confidential Recommendations"),
      statusKey: "recommendations",
      icon: Users,
    },
    {
      key: "documents",
      label: t("builder.sec7_title", "7. Documents & Credentials"),
      statusKey: "documents",
      icon: FileText,
    },
    {
      key: "university_questions",
      label: t("builder.sec8_title", "8. University Questions"),
      statusKey: "university_questions",
      icon: HelpCircle,
    },
    {
      key: "review_submit",
      label: t("builder.sec9_title", "9. Review & Submission"),
      statusKey: "review_submit",
      icon: ClipboardCheck,
    },
  ];

  const currentSectionIndex = sectionsMeta.findIndex((s) => s.key === activeSection);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      {/* Top Application Header */}
      <div
        className={`rounded-3xl border p-6 sm:p-7 shadow-2xs ${
          isTransfer
            ? "border-sky-200 bg-gradient-to-r from-sky-50 via-white to-cyan-50/60"
            : "border-indigo-200 bg-gradient-to-r from-indigo-50 via-white to-violet-50/60"
        }`}
      >
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-2">
              <Link
                href={isTransfer ? "/transfer" : "/first-year"}
                className="inline-flex items-center gap-1 text-xs font-bold text-zinc-700 hover:underline mr-2"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>{isTransfer ? "Transfer Student OS" : "First-Year Student OS"}</span>
              </Link>
              <span
                data-testid="builder-pathway-badge"
                className={`inline-flex items-center gap-1 rounded-full px-3 py-0.5 text-[11px] font-bold ${
                  isTransfer ? "bg-sky-100 text-sky-900" : "bg-indigo-100 text-indigo-900"
                }`}
              >
                {isTransfer
                  ? t("builder.eyebrow_transfer", "Transfer Native Application Builder")
                  : t("builder.eyebrow_fy", "First-Year Native Application Builder")}
              </span>
              <span
                data-testid="builder-status-badge"
                className="inline-flex items-center rounded-full border border-zinc-300 bg-white px-3 py-0.5 text-[11px] font-bold text-zinc-900"
              >
                {state.application.status_display_label}
              </span>
            </div>

            <h1
              data-testid="builder-institution-heading"
              className="text-2xl sm:text-3xl font-extrabold text-zinc-950 flex items-center gap-2.5"
            >
              <span>{countryCodeToFlag(state.application.country_code)}</span>
              <span>{state.application.institution_name}</span>
            </h1>
            <p className="mt-1 text-xs text-zinc-600">
              Major: <strong className="text-zinc-900">{academicDraft.intended_major || "Undeclared"}</strong> •
              Term: <strong className="text-zinc-900">{academicDraft.intended_term || "Fall 2027"}</strong> •
              Completion:{" "}
              <strong data-testid="builder-readiness-pct" className="text-emerald-700">
                {state.validation.completion_pct}%
              </strong>
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href={`/applications/${state.application.id}/requirements`}
              data-testid="builder-open-requirements-link"
              className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-300 bg-emerald-50 px-3.5 py-2.5 text-xs font-bold text-emerald-950 shadow-2xs hover:bg-emerald-100"
            >
              <ClipboardCheck className="h-4 w-4 text-emerald-700" />
              <span>{t("m3.open_requirements_btn", "Requirements & Readiness")}</span>
            </Link>
            {!isLockedSubmitted && (
              <button
                type="button"
                data-testid="builder-save-draft-btn"
                disabled={savingDraft}
                onClick={handleSaveDraft}
                className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-zinc-800 disabled:opacity-50"
              >
                {savingDraft ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                <span>{t("builder.save_draft", "Save Application Draft")}</span>
              </button>
            )}
            <ApplicationDestinationAction
              institutionId={state.application.institution_id}
              pathway={state.application.applicant_type}
              applicationId={state.application.id}
            />
          </div>
        </div>

        <div className="mt-4">
          <ApplicationProfileSnapshotPanel
            applicationId={state.application.id}
            onApproved={() => void loadBuilder()}
          />
        </div>
      </div>

      {feedback && (
        <div
          role={feedback.kind === "error" ? "alert" : "status"}
          data-testid="builder-feedback-banner"
          className={`rounded-2xl border px-4 py-3 text-xs font-semibold flex items-center justify-between gap-3 ${
            feedback.kind === "error"
              ? "border-red-200 bg-red-50 text-red-950"
              : "border-emerald-200 bg-emerald-50 text-emerald-950"
          }`}
        >
          <span>{feedback.text}</span>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="text-[11px] underline shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Main 2-Column Layout: 9-Section Stepper + Active Section Editor */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left 9-Section Progress Stepper */}
        <aside className="lg:col-span-4 xl:col-span-3">
          <nav
            aria-label="Application Builder Sections"
            data-testid="builder-section-nav"
            className="rounded-2xl border border-zinc-200 bg-white p-3 shadow-2xs space-y-1 sticky top-24"
          >
            {sectionsMeta.map((sec) => {
              const Icon = sec.icon;
              const isCurrent = activeSection === sec.key;
              const st =
                sec.key === "review_submit"
                  ? state.validation.is_ready_to_submit
                    ? "completed"
                    : "incomplete"
                  : state.validation.section_status[sec.statusKey] || "incomplete";
              return (
                <button
                  key={sec.key}
                  type="button"
                  data-testid={`builder-step-${sec.key}`}
                  onClick={() => setActiveSection(sec.key)}
                  className={`w-full flex items-center justify-between gap-2 rounded-xl px-3 py-2.5 text-left text-xs font-bold transition-colors ${
                    isCurrent
                      ? "bg-zinc-900 text-white"
                      : "text-zinc-700 hover:bg-zinc-50 hover:text-zinc-950"
                  }`}
                >
                  <span className="inline-flex items-center gap-2 truncate">
                    <Icon className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{sec.label}</span>
                  </span>
                  <span
                    className={`h-2 w-2 rounded-full shrink-0 ${
                      st === "completed"
                        ? "bg-emerald-500"
                        : st === "attention"
                          ? "bg-amber-400"
                          : "bg-zinc-300"
                    }`}
                  />
                </button>
              );
            })}
          </nav>
        </aside>

        {/* Right Active Section Workspace */}
        <main className="lg:col-span-8 xl:col-span-9 space-y-6">
          {/* =============================================================== */}
          {/* SECTION 1: PERSONAL INFORMATION                                 */}
          {/* =============================================================== */}
          {activeSection === "personal_info" && (
            <section
              data-testid="builder-personal-info-section"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 1 — Personal Information (Reused from Universal Profile)
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Pre-populated automatically from your Universal Student Profile so you never re-enter core
                  biographical details across universities.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Legal First Name *</label>
                  <input
                    type="text"
                    data-testid="builder-pi-first-name"
                    value={personalDraft.first_name || ""}
                    onChange={(e) => setPersonalDraft((p) => ({ ...p, first_name: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Middle Name</label>
                  <input
                    type="text"
                    value={personalDraft.middle_name || ""}
                    onChange={(e) => setPersonalDraft((p) => ({ ...p, middle_name: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Legal Last Name *</label>
                  <input
                    type="text"
                    data-testid="builder-pi-last-name"
                    value={personalDraft.last_name || ""}
                    onChange={(e) => setPersonalDraft((p) => ({ ...p, last_name: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Date of Birth *</label>
                  <input
                    type="date"
                    data-testid="builder-pi-dob"
                    value={personalDraft.date_of_birth || ""}
                    onChange={(e) => setPersonalDraft((p) => ({ ...p, date_of_birth: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Citizenship (ISO-2) *
                  </label>
                  <input
                    type="text"
                    maxLength={2}
                    data-testid="builder-pi-citizenship"
                    value={personalDraft.country_code || ""}
                    onChange={(e) =>
                      setPersonalDraft((p) => ({ ...p, country_code: e.target.value.toUpperCase() }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Country of Residence (ISO-2) *
                  </label>
                  <input
                    type="text"
                    maxLength={2}
                    data-testid="builder-pi-residence"
                    value={personalDraft.country_of_residence || ""}
                    onChange={(e) =>
                      setPersonalDraft((p) => ({ ...p, country_of_residence: e.target.value.toUpperCase() }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Phone Number</label>
                  <input
                    type="text"
                    value={personalDraft.phone_number || ""}
                    onChange={(e) => setPersonalDraft((p) => ({ ...p, phone_number: e.target.value }))}
                    placeholder="+509 ..."
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Current City</label>
                  <input
                    type="text"
                    value={personalDraft.city || ""}
                    onChange={(e) => setPersonalDraft((p) => ({ ...p, city: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Street Address</label>
                  <input
                    type="text"
                    value={personalDraft.address_line_1 || ""}
                    onChange={(e) => setPersonalDraft((p) => ({ ...p, address_line_1: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Emergency Contact Name
                  </label>
                  <input
                    type="text"
                    value={personalDraft.emergency_contact_name || ""}
                    onChange={(e) =>
                      setPersonalDraft((p) => ({ ...p, emergency_contact_name: e.target.value }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Emergency Contact Relationship
                  </label>
                  <input
                    type="text"
                    value={personalDraft.emergency_contact_relationship || ""}
                    onChange={(e) =>
                      setPersonalDraft((p) => ({ ...p, emergency_contact_relationship: e.target.value }))
                    }
                    placeholder="Parent / Guardian"
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Emergency Contact Phone
                  </label>
                  <input
                    type="text"
                    value={personalDraft.emergency_contact_phone || ""}
                    onChange={(e) =>
                      setPersonalDraft((p) => ({ ...p, emergency_contact_phone: e.target.value }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
              </div>
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 2: STRICTLY PATHWAY-SEPARATED EDUCATIONAL HISTORY       */}
          {/* =============================================================== */}
          {activeSection === "education" && !isTransfer && (
            <section
              data-testid="builder-fy-education-section"
              className="rounded-2xl border border-indigo-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 2 — First-Year Secondary School, National Exams & Counselor
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Dedicated First-Year undergraduate academic section (strictly separated from Transfer
                  post-secondary credit workflows).
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Secondary / High School Name *
                  </label>
                  <input
                    type="text"
                    data-testid="builder-fy-school-name"
                    value={fyEduDraft.secondary_school_name || ""}
                    onChange={(e) =>
                      setFyEduDraft((p) => ({ ...p, secondary_school_name: e.target.value }))
                    }
                    placeholder="e.g. Collège Saint-Louis de Bourdon"
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    School Country (ISO-2) *
                  </label>
                  <input
                    type="text"
                    maxLength={2}
                    value={fyEduDraft.secondary_school_country || ""}
                    onChange={(e) =>
                      setFyEduDraft((p) => ({
                        ...p,
                        secondary_school_country: e.target.value.toUpperCase(),
                      }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Expected / Actual Graduation Date *
                  </label>
                  <input
                    type="date"
                    data-testid="builder-fy-grad-date"
                    value={fyEduDraft.graduation_date || ""}
                    onChange={(e) => setFyEduDraft((p) => ({ ...p, graduation_date: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Secondary Curriculum *
                  </label>
                  <input
                    type="text"
                    data-testid="builder-fy-curriculum"
                    value={fyEduDraft.high_school_curriculum || ""}
                    onChange={(e) =>
                      setFyEduDraft((p) => ({ ...p, high_school_curriculum: e.target.value }))
                    }
                    placeholder="e.g. Baccalauréat Haïtien (NS4), French Bac, IB..."
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    National / Leaving Examination System
                  </label>
                  <input
                    type="text"
                    value={fyEduDraft.examination_system || ""}
                    onChange={(e) =>
                      setFyEduDraft((p) => ({ ...p, examination_system: e.target.value }))
                    }
                    placeholder="e.g. MENFP Baccalauréat Unique"
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Cumulative Secondary GPA / Average
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    value={fyEduDraft.secondary_gpa || ""}
                    onChange={(e) => setFyEduDraft((p) => ({ ...p, secondary_gpa: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Grading Scale</label>
                  <input
                    type="number"
                    step="0.1"
                    value={fyEduDraft.secondary_gpa_scale || "20"}
                    onChange={(e) =>
                      setFyEduDraft((p) => ({ ...p, secondary_gpa_scale: e.target.value }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Predicted or Final Exam Results
                  </label>
                  <input
                    type="text"
                    value={fyEduDraft.predicted_or_final_results || ""}
                    onChange={(e) =>
                      setFyEduDraft((p) => ({ ...p, predicted_or_final_results: e.target.value }))
                    }
                    placeholder="e.g. 16.4 / 20 (Mention Très Bien)"
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    School Counselor Name
                  </label>
                  <input
                    type="text"
                    value={fyEduDraft.counselor_name || ""}
                    onChange={(e) => setFyEduDraft((p) => ({ ...p, counselor_name: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    School Counselor Official Email
                  </label>
                  <input
                    type="email"
                    value={fyEduDraft.counselor_email || ""}
                    onChange={(e) => setFyEduDraft((p) => ({ ...p, counselor_email: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
              </div>
            </section>
          )}

          {activeSection === "education" && isTransfer && (
            <section
              data-testid="builder-transfer-education-section"
              className="rounded-2xl border border-sky-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 2 — Transfer College Enrollment, Earned Credits & Academic Standing
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Dedicated Transfer post-secondary record (strictly separated from First-Year high school
                  application workflows).
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Current or Most Recent College / University *
                  </label>
                  <input
                    type="text"
                    data-testid="builder-tr-college-name"
                    value={trEduDraft.current_institution_name || ""}
                    onChange={(e) =>
                      setTrEduDraft((p) => ({ ...p, current_institution_name: e.target.value }))
                    }
                    placeholder="e.g. Université d'État d'Haïti, Miami Dade College..."
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Institution Country (ISO-2) *
                  </label>
                  <input
                    type="text"
                    maxLength={2}
                    value={trEduDraft.current_institution_country || ""}
                    onChange={(e) =>
                      setTrEduDraft((p) => ({
                        ...p,
                        current_institution_country: e.target.value.toUpperCase(),
                      }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Cumulative College GPA *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    data-testid="builder-tr-college-gpa"
                    value={trEduDraft.cumulative_college_gpa || ""}
                    onChange={(e) =>
                      setTrEduDraft((p) => ({ ...p, cumulative_college_gpa: e.target.value }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">GPA Scale</label>
                  <input
                    type="number"
                    step="0.1"
                    value={trEduDraft.gpa_scale || "4.0"}
                    onChange={(e) => setTrEduDraft((p) => ({ ...p, gpa_scale: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Earned Post-Secondary Credits *
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    data-testid="builder-tr-earned-credits"
                    value={trEduDraft.earned_credits || ""}
                    onChange={(e) => setTrEduDraft((p) => ({ ...p, earned_credits: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">Credit System</label>
                  <select
                    value={trEduDraft.credit_system || "semester_hours"}
                    onChange={(e) => setTrEduDraft((p) => ({ ...p, credit_system: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="semester_hours">US Semester Credit Hours</option>
                    <option value="quarter_hours">US Quarter Credit Hours</option>
                    <option value="ects">European ECTS Credits</option>
                    <option value="uk_cats">UK CATS Credits</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Academic Standing
                  </label>
                  <select
                    value={trEduDraft.academic_standing || "good_standing"}
                    onChange={(e) => setTrEduDraft((p) => ({ ...p, academic_standing: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="good_standing">Good Academic &amp; Disciplinary Standing</option>
                    <option value="deans_list">Dean&apos;s List / Honors Standing</option>
                    <option value="probation">Academic Probation (Explanation Required)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Official College Transcript Status
                  </label>
                  <select
                    value={trEduDraft.transcript_status || "pending"}
                    onChange={(e) => setTrEduDraft((p) => ({ ...p, transcript_status: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="pending">Pending Request</option>
                    <option value="requested">Requested from Registrar</option>
                    <option value="official_ready">Official Transcript Ready</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Course Syllabi Readiness (for Credit Articulation)
                  </label>
                  <select
                    value={trEduDraft.syllabus_status || "not_started"}
                    onChange={(e) => setTrEduDraft((p) => ({ ...p, syllabus_status: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="not_started">Collecting Course Syllabi</option>
                    <option value="in_progress">Partial Syllabi Compiled</option>
                    <option value="ready">All Course Syllabi Ready</option>
                  </select>
                </div>
              </div>
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 3: ACADEMIC INTERESTS                                   */}
          {/* =============================================================== */}
          {activeSection === "academic_interests" && (
            <section
              data-testid="builder-academic-interests-section"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 3 — Academic Interests &amp; Program Selection
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Specify your intended major, secondary academic interest, degree level, and entry term for{" "}
                  {state.application.institution_name}.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Primary Intended Major / Program *
                  </label>
                  <input
                    type="text"
                    data-testid="builder-intended-major"
                    value={academicDraft.intended_major || ""}
                    onChange={(e) =>
                      setAcademicDraft((p) => ({ ...p, intended_major: e.target.value }))
                    }
                    placeholder="e.g. Computer Science, Civil Engineering, Economics..."
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Secondary Major or Academic Interest
                  </label>
                  <input
                    type="text"
                    value={academicDraft.secondary_major_or_interest || ""}
                    onChange={(e) =>
                      setAcademicDraft((p) => ({
                        ...p,
                        secondary_major_or_interest: e.target.value,
                      }))
                    }
                    placeholder="Optional alternate major or minor"
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Degree Objective *
                  </label>
                  <select
                    value={academicDraft.degree_type || "bachelors"}
                    onChange={(e) => setAcademicDraft((p) => ({ ...p, degree_type: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="bachelors">Bachelor&apos;s / Licence (Undergraduate)</option>
                    <option value="associate">Associate / Diploma</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Intended Entry Term *
                  </label>
                  <select
                    data-testid="builder-intended-term"
                    value={academicDraft.intended_term || "Fall 2027"}
                    onChange={(e) => setAcademicDraft((p) => ({ ...p, intended_term: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="Fall 2027">Fall 2027</option>
                    <option value="Spring 2028">Spring 2028</option>
                    <option value="Fall 2028">Fall 2028</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Campus Preference
                  </label>
                  <input
                    type="text"
                    value={academicDraft.campus_preference || ""}
                    onChange={(e) =>
                      setAcademicDraft((p) => ({ ...p, campus_preference: e.target.value }))
                    }
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-zinc-700 mb-1">
                    Faculty / Track Notes (Optional)
                  </label>
                  <input
                    type="text"
                    value={academicDraft.program_notes || ""}
                    onChange={(e) => setAcademicDraft((p) => ({ ...p, program_notes: e.target.value }))}
                    className="w-full rounded-xl border border-zinc-300 px-3 py-2 text-xs"
                  />
                </div>
              </div>
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 4: ACTIVITIES & EXPERIENCE                              */}
          {/* =============================================================== */}
          {activeSection === "activities" && (
            <section
              data-testid="builder-activities-section"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 4 — Extracurricular Activities, Leadership, Work &amp; Awards
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Shared across all your university applications from your Universal Student Profile.
                </p>
              </div>

              {state.sections.activities.length === 0 ? (
                <div className="rounded-xl border border-dashed border-zinc-300 p-6 text-center text-xs text-zinc-500">
                  No extracurricular activities recorded yet. Add an activity below or in your Student Profile.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {state.sections.activities.map((act) => (
                    <div
                      key={act.id}
                      className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div>
                        <span className="rounded bg-indigo-50 px-2 py-0.5 text-[10px] font-bold uppercase text-indigo-700 mr-2">
                          {act.category}
                        </span>
                        <strong className="text-zinc-900">{act.activity_name}</strong>
                        {act.role_title ? ` — ${act.role_title}` : ""}
                        {act.organization ? ` (${act.organization})` : ""}
                        {act.description && <p className="mt-1 text-zinc-600">{act.description}</p>}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {!isLockedSubmitted && (
                <form
                  onSubmit={handleAddActivity}
                  className="rounded-xl border border-zinc-200 bg-zinc-50/50 p-4 space-y-3"
                >
                  <h3 className="text-xs font-bold text-zinc-900">Quick-Add Reusable Activity</h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <select
                      value={actCategory}
                      onChange={(e) => setActCategory(e.target.value)}
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="leadership">Leadership</option>
                      <option value="volunteering">Volunteering &amp; Community</option>
                      <option value="work">Work / Internship</option>
                      <option value="research">Academic Research</option>
                      <option value="awards">Honors &amp; Awards</option>
                      <option value="clubs">Student Clubs</option>
                    </select>
                    <input
                      type="text"
                      value={actName}
                      onChange={(e) => setActName(e.target.value)}
                      placeholder="Activity or award title *"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <input
                      type="text"
                      value={actOrg}
                      onChange={(e) => setActOrg(e.target.value)}
                      placeholder="Organization / School"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <input
                      type="text"
                      value={actRole}
                      onChange={(e) => setActRole(e.target.value)}
                      placeholder="Position / Role"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <textarea
                    rows={2}
                    value={actDesc}
                    onChange={(e) => setActDesc(e.target.value)}
                    placeholder="Impact and responsibilities..."
                    className="w-full rounded-xl border border-zinc-300 bg-white p-2.5 text-xs"
                  />
                  <button
                    type="submit"
                    disabled={addingActivity || !actName.trim()}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white disabled:opacity-50"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Add Activity</span>
                  </button>
                </form>
              )}
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 5: ESSAYS & WRITTEN RESPONSES                           */}
          {/* =============================================================== */}
          {activeSection === "essays" && (
            <section
              data-testid="builder-essays-section"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 5 — Personal Statement, University Supplements &amp; Reusable Essay Library
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Shared personal statements are available automatically; university-specific supplements
                  are isolated to {state.application.institution_name} and never auto-reused across schools.
                </p>
              </div>

              {state.sections.essays.active_and_shared.length > 0 && (
                <div className="space-y-2.5">
                  {state.sections.essays.active_and_shared.map((es) => {
                    const overLimit = Boolean(es.word_limit && es.word_count > es.word_limit);
                    return (
                      <div
                        key={es.id}
                        data-testid={`builder-essay-card-${es.id}`}
                        className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-4 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                      >
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <strong className="text-zinc-950">{es.title}</strong>
                            <span className="rounded bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-800">
                              {es.scope === "application_specific"
                                ? "Institution-Specific Supplement"
                                : "Shared Personal Statement"}
                            </span>
                            <span
                              className={`text-[11px] font-semibold ${
                                overLimit ? "text-red-700" : "text-zinc-600"
                              }`}
                            >
                              {es.word_count}
                              {es.word_limit ? ` / ${es.word_limit}` : ""} words
                            </span>
                          </div>
                          <p className="mt-1 text-zinc-600 line-clamp-2">{es.body_text}</p>
                        </div>
                        {!isLockedSubmitted && (
                          <button
                            type="button"
                            onClick={() => {
                              setEditingEssayId(es.id);
                              setEssayTitle(es.title);
                              setEssayType(es.essay_type);
                              setEssayScope(
                                es.scope === "application_specific"
                                  ? "application_specific"
                                  : "shared_library"
                              );
                              setEssayWordLimit(es.word_limit ? String(es.word_limit) : "650");
                              setEssayBody(es.body_text);
                            }}
                            className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-bold text-zinc-800 hover:bg-zinc-50 shrink-0"
                          >
                            Edit Essay
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {state.sections.essays.other_application_essays.length > 0 && !isLockedSubmitted && (
                <div className="rounded-xl border border-indigo-100 bg-indigo-50/40 p-3.5 space-y-2">
                  <p className="text-xs font-bold text-indigo-950">
                    Other University Drafts (Explicit Adaptation Required — Never Auto-Reused):
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {state.sections.essays.other_application_essays.map((oe) => (
                      <button
                        key={oe.id}
                        type="button"
                        onClick={async () => {
                          await duplicateStudentEssay(
                            oe.id,
                            applicationId,
                            `${oe.title} (${state.application.institution_name})`
                          );
                          const refreshed = await fetchApplicationBuilderState(applicationId);
                          hydrateFromBuilderState(refreshed);
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-indigo-800 hover:bg-indigo-50"
                      >
                        <Copy className="h-3 w-3" />
                        <span>Fork &amp; Adapt &ldquo;{oe.title}&rdquo;</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {!isLockedSubmitted && (
                <form
                  onSubmit={handleSaveEssay}
                  data-testid="builder-essay-form"
                  className="rounded-xl border border-zinc-200 bg-zinc-50/50 p-4 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-bold text-zinc-900">
                      {editingEssayId ? "Edit Essay Draft" : "Write Application Essay / Statement"}
                    </h3>
                    {editingEssayId && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingEssayId("");
                          setEssayTitle("");
                          setEssayBody("");
                        }}
                        className="text-[11px] font-semibold text-zinc-500 underline"
                      >
                        New Draft
                      </button>
                    )}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <input
                      type="text"
                      data-testid="builder-essay-title-input"
                      value={essayTitle}
                      onChange={(e) => setEssayTitle(e.target.value)}
                      placeholder="Essay title *"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <select
                      value={essayScope}
                      onChange={(e) =>
                        setEssayScope(e.target.value as "application_specific" | "shared_library")
                      }
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="application_specific">
                        Specific to {state.application.institution_name}
                      </option>
                      <option value="shared_library">Shared Reusable Essay Library</option>
                    </select>
                    <input
                      type="number"
                      value={essayWordLimit}
                      onChange={(e) => setEssayWordLimit(e.target.value)}
                      placeholder="Word limit (e.g. 650)"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <textarea
                    rows={7}
                    data-testid="builder-essay-body-textarea"
                    value={essayBody}
                    onChange={(e) => setEssayBody(e.target.value)}
                    placeholder="Compose your authentic statement or supplemental essay..."
                    className="w-full rounded-xl border border-zinc-300 bg-white p-3 text-xs leading-relaxed"
                  />
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-zinc-500">
                      Word count: <strong>{countWords(essayBody)}</strong>
                      {essayWordLimit ? ` / ${essayWordLimit}` : ""}
                    </span>
                    <button
                      type="submit"
                      data-testid="builder-save-essay-btn"
                      disabled={savingEssay || !essayTitle.trim()}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                      <Save className="h-3.5 w-3.5" />
                      <span>Save Essay Draft</span>
                    </button>
                  </div>
                </form>
              )}
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 6: CONFIDENTIAL RECOMMENDATIONS                         */}
          {/* =============================================================== */}
          {activeSection === "recommendations" && (
            <section
              data-testid="builder-recommendations-section"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 6 — Confidential Teacher, Counselor &amp; Faculty Recommendations
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Recommenders submit letters through an isolated token-authenticated Recommender Portal
                  without ever needing your student password. Confidential letter contents are sealed and
                  never exposed to students.
                </p>
              </div>

              {state.sections.recommendations.assigned.length === 0 ? (
                <div className="rounded-xl border border-dashed border-zinc-300 p-6 text-center text-xs text-zinc-500">
                  No recommenders assigned to this application yet. Add and assign a recommender below.
                </div>
              ) : (
                <div className="space-y-3">
                  {state.sections.recommendations.assigned.map((rec) => {
                    const inv = generatedInvites[rec.id];
                    return (
                      <div
                        key={rec.id}
                        data-testid={`builder-rec-card-${rec.id}`}
                        className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-4 text-xs space-y-3"
                      >
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <strong className="text-zinc-950">{rec.recommender_name}</strong>
                              <span className="text-zinc-500">({rec.requirement_role})</span>
                              {rec.submitted_via_uniglobe ? (
                                <span
                                  data-testid={`rec-sealed-badge-${rec.id}`}
                                  className="inline-flex items-center gap-1 rounded-full bg-emerald-100 border border-emerald-300 px-2.5 py-0.5 text-[10px] font-bold text-emerald-900"
                                >
                                  <Lock className="h-3 w-3" />
                                  Confidential — Sealed &amp; Submitted
                                </span>
                              ) : (
                                <span className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[10px] font-bold text-amber-900">
                                  Status: {rec.status}
                                </span>
                              )}
                            </div>
                            {rec.recommender_email && (
                              <p className="text-[11px] text-zinc-500 mt-0.5">{rec.recommender_email}</p>
                            )}
                          </div>

                          {!rec.submitted_via_uniglobe && !isLockedSubmitted && (
                            <button
                              type="button"
                              data-testid={`invite-recommender-btn-${rec.id}`}
                              onClick={() => handleGenerateRecommenderInvite(rec.id)}
                              className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-indigo-700 shrink-0"
                            >
                              <Send className="h-3.5 w-3.5" />
                              <span>Generate Secure Recommender Portal Link</span>
                            </button>
                          )}
                        </div>

                        {inv && (
                          <div
                            data-testid="generated-recommender-portal-box"
                            className="rounded-xl border border-indigo-200 bg-white p-3 space-y-2"
                          >
                            <p className="text-[11px] text-indigo-950 font-semibold">
                              {inv.delivery_notice}
                            </p>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <code
                                data-testid="generated-recommender-portal-link"
                                className="rounded bg-zinc-100 px-2 py-1 text-[11px] font-mono text-zinc-900 break-all"
                              >
                                {inv.portal_path}
                              </code>
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={() => {
                                    const fullUrl =
                                      typeof window !== "undefined"
                                        ? `${window.location.origin}${inv.portal_path}`
                                        : inv.portal_path;
                                    navigator.clipboard?.writeText(fullUrl);
                                    setCopiedInviteId(rec.id);
                                  }}
                                  className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 px-2.5 py-1 text-[11px] font-bold text-zinc-800 hover:bg-zinc-50"
                                >
                                  <Copy className="h-3 w-3" />
                                  <span>{copiedInviteId === rec.id ? "Copied!" : "Copy Link"}</span>
                                </button>
                                <Link
                                  href={inv.portal_path}
                                  data-testid="open-recommender-portal-link"
                                  className="inline-flex items-center gap-1 rounded-lg bg-zinc-900 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-zinc-800"
                                >
                                  <span>Open Portal</span>
                                  <ExternalLink className="h-3 w-3" />
                                </Link>
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {!isLockedSubmitted && (
                <form
                  onSubmit={handleAddAndAssignRecommender}
                  data-testid="builder-add-recommender-form"
                  className="rounded-xl border border-zinc-200 bg-zinc-50/50 p-4 space-y-3"
                >
                  <h3 className="text-xs font-bold text-zinc-900">
                    Add &amp; Assign Recommender to {state.application.institution_name}
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <input
                      type="text"
                      data-testid="builder-rec-name-input"
                      value={recName}
                      onChange={(e) => setRecName(e.target.value)}
                      placeholder="Recommender full name *"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <input
                      type="email"
                      data-testid="builder-rec-email-input"
                      value={recEmail}
                      onChange={(e) => setRecEmail(e.target.value)}
                      placeholder="Official institutional email"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <select
                      value={recType}
                      onChange={(e) => setRecType(e.target.value)}
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="teacher">Teacher / Professor</option>
                      <option value="counselor">School Counselor / Principal</option>
                      <option value="employer">Supervisor / Employer</option>
                    </select>
                    <input
                      type="text"
                      value={recRole}
                      onChange={(e) => setRecRole(e.target.value)}
                      placeholder="Requirement role"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <button
                    type="submit"
                    data-testid="builder-assign-recommender-btn"
                    disabled={addingRec || !recName.trim()}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white disabled:opacity-50"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Save &amp; Assign Recommender</span>
                  </button>
                </form>
              )}
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 7: DOCUMENTS & CREDENTIAL RECORDS                       */}
          {/* =============================================================== */}
          {activeSection === "documents" && (
            <section
              data-testid="builder-documents-section"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 7 — Transcripts, Test Results, Identification &amp; Supporting Documents
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Attach verified files from your Document Vault or organize credential planning records across applications.
                </p>
              </div>

              <ApplicationDocumentChecklistPanel
                applicationId={applicationId}
                compact={false}
                onChanged={async () => {
                  const refreshed = await fetchApplicationBuilderState(applicationId);
                  hydrateFromBuilderState(refreshed);
                }}
              />

              {!state.sections.documents.uploads_enabled && (
                <div
                  data-testid="builder-upload-guard-notice"
                  className="rounded-xl border border-amber-200 bg-amber-50/80 p-3.5 text-xs text-amber-950 flex items-start gap-2.5"
                >
                  <Lock className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                  <div>
                    <strong>Fail-Closed Binary Upload Protection Active:</strong>{" "}
                    {state.sections.documents.upload_security_notice}
                  </div>
                </div>
              )}

              {state.sections.documents.items.length > 0 && (
                <div className="space-y-2.5">
                  {state.sections.documents.items.map((doc) => (
                    <div
                      key={doc.id}
                      className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div>
                        <span className="rounded bg-zinc-200 px-2 py-0.5 text-[10px] font-bold uppercase text-zinc-800 mr-2">
                          {doc.document_category}
                        </span>
                        <strong className="text-zinc-950">{doc.title}</strong>
                        {doc.issuing_institution ? ` • ${doc.issuing_institution}` : ""}
                      </div>
                      <div>
                        {doc.linked_to_this_application ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                            <CheckCircle2 className="h-3 w-3" />
                            Linked to Application
                          </span>
                        ) : (
                          !isLockedSubmitted && (
                            <button
                              type="button"
                              onClick={async () => {
                                await linkDocumentRecordToApplication({
                                  document_record_id: doc.id,
                                  application_id: applicationId,
                                });
                                const refreshed = await fetchApplicationBuilderState(applicationId);
                                hydrateFromBuilderState(refreshed);
                              }}
                              className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-bold text-indigo-800 hover:bg-indigo-100"
                            >
                              + Link to This Application
                            </button>
                          )
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {!isLockedSubmitted && (
                <form
                  onSubmit={handleAddAndLinkDocument}
                  data-testid="builder-add-document-form"
                  className="rounded-xl border border-zinc-200 bg-zinc-50/50 p-4 space-y-3"
                >
                  <h3 className="text-xs font-bold text-zinc-900">
                    Add &amp; Link Credential Checklist Item
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <select
                      value={docCategory}
                      onChange={(e) => setDocCategory(e.target.value)}
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="transcripts">Official Academic Transcripts</option>
                      <option value="diplomas">Diplomas / National Exam Certificates</option>
                      <option value="language">Language Proficiency Results</option>
                      <option value="identification">Passport / National ID</option>
                      <option value="financial">Financial Support Documentation</option>
                    </select>
                    <input
                      type="text"
                      data-testid="builder-doc-title-input"
                      value={docTitle}
                      onChange={(e) => setDocTitle(e.target.value)}
                      placeholder="Document title (e.g. Relevé Baccalauréat NS4) *"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <input
                      type="text"
                      value={docIssuer}
                      onChange={(e) => setDocIssuer(e.target.value)}
                      placeholder="Issuing school / ministry"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <button
                    type="submit"
                    data-testid="builder-save-doc-btn"
                    disabled={addingDoc || !docTitle.trim()}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white disabled:opacity-50"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Add &amp; Link Document Record</span>
                  </button>
                </form>
              )}
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 8: DYNAMIC UNIVERSITY-SPECIFIC QUESTION ENGINE          */}
          {/* =============================================================== */}
          {activeSection === "university_questions" && (
            <section
              data-testid="builder-dynamic-questions"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-5"
            >
              <div>
                <h2 className="text-lg font-extrabold text-zinc-950">
                  Section 8 — Dynamic University &amp; Shared Application Questions
                </h2>
                <p className="text-xs text-zinc-500 mt-0.5">
                  Supports conditional questions, single/multi-select, numeric/date fields, and strict
                  reuse boundaries (never fabricates unverified official university prompts).
                </p>
              </div>

              <div className="space-y-4">
                {visibleDynamicQuestions.map((q) => {
                  const localizedPrompt =
                    q.prompt_translations?.[language.tag] || q.prompt_text;
                  const draft = questionDrafts[q.question_key] || {
                    text: "",
                    multi: [],
                    documentId: "",
                    saveShared: false,
                    reuseShared: false,
                  };
                  const canReuse = q.allow_reuse && q.scope === "shared";

                  return (
                    <div
                      key={q.question_key}
                      data-testid={`question-card-${q.question_key}`}
                      className="rounded-2xl border border-zinc-200 bg-zinc-50/50 p-4 space-y-2.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                              canReuse
                                ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                                : "bg-indigo-50 text-indigo-800 border border-indigo-200"
                            }`}
                          >
                            {canReuse
                              ? "Shared Reusable Question"
                              : "Institution-Specific Prompt (No Auto-Reuse)"}
                          </span>
                          {q.conditional_rule && (
                            <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[10px] font-semibold text-amber-900">
                              Conditional Follow-Up
                            </span>
                          )}
                          {q.is_required && (
                            <span className="text-[10px] font-bold text-red-700 uppercase">
                              Required *
                            </span>
                          )}
                        </div>

                        {canReuse && q.has_shared_saved_answer && !isLockedSubmitted && (
                          <button
                            type="button"
                            onClick={() => handleReuseSharedQuestionAnswer(q)}
                            className="text-[11px] font-bold text-indigo-700 hover:underline"
                          >
                            Reuse Saved Profile Answer
                          </button>
                        )}
                      </div>

                      <label className="block text-xs font-bold text-zinc-900">
                        {localizedPrompt}
                      </label>
                      {q.help_text && <p className="text-[11px] text-zinc-500">{q.help_text}</p>}

                      {/* Input Type Switch */}
                      {(q.input_type === "long_essay" || q.input_type === "long_text") && (
                        <textarea
                          rows={4}
                          data-testid={`question-input-${q.question_key}`}
                          value={draft.text}
                          disabled={isLockedSubmitted}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({
                              ...prev,
                              [q.question_key]: { ...draft, text: e.target.value },
                            }))
                          }
                          className="w-full rounded-xl border border-zinc-300 bg-white p-3 text-xs"
                        />
                      )}

                      {(q.input_type === "yes_no" ||
                        q.input_type === "single_choice" ||
                        q.input_type === "multiple_choice") && (
                        <select
                          data-testid={`question-input-${q.question_key}`}
                          value={draft.text}
                          disabled={isLockedSubmitted}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({
                              ...prev,
                              [q.question_key]: { ...draft, text: e.target.value },
                            }))
                          }
                          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                        >
                          <option value="">Select an answer...</option>
                          {(q.options_json.length > 0 ? q.options_json : ["Yes", "No"]).map((opt) => (
                            <option key={String(opt)} value={String(opt)}>
                              {String(opt)}
                            </option>
                          ))}
                        </select>
                      )}

                      {q.input_type === "multi_select" && (
                        <div
                          data-testid={`question-input-${q.question_key}`}
                          className="flex flex-wrap gap-2"
                        >
                          {q.options_json.map((opt) => {
                            const val = String(opt);
                            const checked = draft.multi.includes(val);
                            return (
                              <label
                                key={val}
                                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs cursor-pointer ${
                                  checked
                                    ? "border-indigo-600 bg-indigo-50 text-indigo-900 font-semibold"
                                    : "border-zinc-300 bg-white text-zinc-700"
                                }`}
                              >
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  disabled={isLockedSubmitted}
                                  onChange={(e) => {
                                    const nextMulti = e.target.checked
                                      ? [...draft.multi, val]
                                      : draft.multi.filter((item) => item !== val);
                                    setQuestionDrafts((prev) => ({
                                      ...prev,
                                      [q.question_key]: { ...draft, multi: nextMulti },
                                    }));
                                  }}
                                />
                                <span>{val}</span>
                              </label>
                            );
                          })}
                        </div>
                      )}

                      {q.input_type === "date" && (
                        <input
                          type="date"
                          data-testid={`question-input-${q.question_key}`}
                          value={draft.text}
                          disabled={isLockedSubmitted}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({
                              ...prev,
                              [q.question_key]: { ...draft, text: e.target.value },
                            }))
                          }
                          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                        />
                      )}

                      {q.input_type === "number" && (
                        <input
                          type="number"
                          data-testid={`question-input-${q.question_key}`}
                          value={draft.text}
                          disabled={isLockedSubmitted}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({
                              ...prev,
                              [q.question_key]: { ...draft, text: e.target.value },
                            }))
                          }
                          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                        />
                      )}

                      {q.input_type === "file_attachment" && (
                        <select
                          data-testid={`question-input-${q.question_key}`}
                          value={draft.documentId}
                          disabled={isLockedSubmitted}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({
                              ...prev,
                              [q.question_key]: { ...draft, documentId: e.target.value },
                            }))
                          }
                          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                        >
                          <option value="">Optional: Link a credential checklist record...</option>
                          {state.sections.documents.items.map((doc) => (
                            <option key={doc.id} value={doc.id}>
                              {doc.title} ({doc.document_category})
                            </option>
                          ))}
                        </select>
                      )}

                      {(q.input_type === "short_answer" || q.input_type === "text") && (
                        <input
                          type="text"
                          data-testid={`question-input-${q.question_key}`}
                          value={draft.text}
                          disabled={isLockedSubmitted}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({
                              ...prev,
                              [q.question_key]: { ...draft, text: e.target.value },
                            }))
                          }
                          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                        />
                      )}

                      {canReuse && !isLockedSubmitted && (
                        <label className="inline-flex items-center gap-2 text-[11px] text-zinc-600 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={draft.saveShared}
                            onChange={(e) =>
                              setQuestionDrafts((prev) => ({
                                ...prev,
                                [q.question_key]: { ...draft, saveShared: e.target.checked },
                              }))
                            }
                          />
                          <span>Also save to my reusable Universal Profile answers</span>
                        </label>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          {/* =============================================================== */}
          {/* SECTION 9: REVIEW, VALIDATION, CONFIRMATION & SUBMISSION ENGINE */}
          {/* =============================================================== */}
          {activeSection === "review_submit" && (
            <section
              data-testid="builder-review-submit-section"
              className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-2xs space-y-6"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-zinc-100 pb-4">
                <div>
                  <h2 className="text-lg font-extrabold text-zinc-950">
                    Section 9 — Application Preview, Validation &amp; Submission Engine
                  </h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Review all sections, resolve blocking issues, explicitly attest accuracy, and either
                    transmit via an authorized integration or prepare an Official External Portal Handoff.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await saveApplicationBuilderDraft(applicationId, buildDraftPatchPayload());
                    await validateApplicationBuilder(applicationId);
                    const refreshed = await fetchApplicationBuilderState(applicationId);
                    hydrateFromBuilderState(refreshed);
                  }}
                  className="rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50 shrink-0"
                >
                  Save &amp; Run Full Validation
                </button>
              </div>

              {/* Preview Summary Grid */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
                  <div className="font-bold text-zinc-900">Applicant Identity</div>
                  <div className="text-zinc-600 mt-1">
                    {personalDraft.first_name} {personalDraft.last_name} ({personalDraft.country_code || "—"})
                  </div>
                </div>
                <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
                  <div className="font-bold text-zinc-900">
                    {isTransfer ? "Transfer College Record" : "First-Year Secondary Record"}
                  </div>
                  <div className="text-zinc-600 mt-1 truncate">
                    {isTransfer
                      ? `${trEduDraft.current_institution_name || "Missing"} (${trEduDraft.earned_credits || 0} cr)`
                      : fyEduDraft.secondary_school_name || "Missing secondary school"}
                  </div>
                </div>
                <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
                  <div className="font-bold text-zinc-900">Essays &amp; Recommendations</div>
                  <div className="text-zinc-600 mt-1">
                    {state.sections.essays.active_and_shared.length} essay(s) •{" "}
                    {state.sections.recommendations.assigned.length} recommender(s)
                  </div>
                </div>
                <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3">
                  <div className="font-bold text-zinc-900">Documents &amp; Questions</div>
                  <div className="text-zinc-600 mt-1">
                    {state.sections.documents.items.filter((d) => d.linked_to_this_application).length}{" "}
                    linked doc(s) • {visibleDynamicQuestions.length} visible question(s)
                  </div>
                </div>
              </div>

              {/* Blocking Validation Issues */}
              {state.validation.blocking_issues.length > 0 ? (
                <div
                  data-testid="builder-blocking-issues"
                  className="rounded-2xl border border-red-200 bg-red-50 p-4 space-y-2"
                >
                  <div className="flex items-center gap-2 text-xs font-extrabold text-red-950">
                    <AlertCircle className="h-4 w-4 text-red-600" />
                    <span>
                      {state.validation.blocking_issues.length} Required Item(s) Must Be Completed Before
                      Review Confirmation
                    </span>
                  </div>
                  <ul className="list-disc pl-5 text-xs text-red-900 space-y-1">
                    {state.validation.blocking_issues.map((iss, idx) => (
                      <li key={`${iss.field}-${idx}`}>
                        <strong>[{iss.section}]</strong> {iss.message}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <div
                  data-testid="builder-validation-passed"
                  className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-950 flex items-center gap-2.5"
                >
                  <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0" />
                  <span className="font-bold">
                    All required sections and dynamic university questions passed validation!
                  </span>
                </div>
              )}

              {state.validation.warnings.length > 0 && (
                <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 space-y-1.5 text-xs text-amber-950">
                  <div className="font-bold flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4 text-amber-700" />
                    <span>Advisory Warnings (Non-Blocking):</span>
                  </div>
                  <ul className="list-disc pl-5 space-y-0.5">
                    {state.validation.warnings.map((w, idx) => (
                      <li key={`${w.field}-${idx}`}>{w.message}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Step 9A: Explicit Student Review Confirmation */}
              {!isLockedSubmitted && (
                <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-4 space-y-3">
                  <h3 className="text-xs font-extrabold text-zinc-950">
                    Step 9A — Explicit Student Accuracy Attestation
                  </h3>
                  <label className="flex items-start gap-2.5 text-xs text-zinc-800 cursor-pointer">
                    <input
                      type="checkbox"
                      data-testid="confirm-review-checkbox"
                      checked={confirmAccurateChecked}
                      onChange={(e) => setConfirmAccurateChecked(e.target.checked)}
                      className="mt-0.5"
                    />
                    <span>
                      I have reviewed every section of my {isTransfer ? "Transfer" : "First-Year"}{" "}
                      application to <strong>{state.application.institution_name}</strong> and confirm that
                      all responses and academic records are my own accurate work.
                    </span>
                  </label>
                  <button
                    type="button"
                    data-testid="confirm-review-btn"
                    disabled={confirmingReview || !confirmAccurateChecked}
                    onClick={handleConfirmReview}
                    className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {confirmingReview ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <FileCheck2 className="h-4 w-4" />
                    )}
                    <span>
                      {state.validation.student_confirmed_review
                        ? "Review Confirmed (Ready to Submit)"
                        : "Confirm Application Review"}
                    </span>
                  </button>
                </div>
              )}

              {/* Step 9B: Submission Engine Action Panel */}
              {!isLockedSubmitted && (
                <div className="rounded-2xl border border-indigo-200 bg-indigo-50/30 p-5 space-y-4">
                  <h3 className="text-xs font-extrabold text-zinc-950">
                    Step 9B — Submission Channel &amp; Consent
                  </h3>
                  <label className="flex items-start gap-2.5 text-xs text-zinc-800 cursor-pointer">
                    <input
                      type="checkbox"
                      data-testid="confirm-submission-consent-checkbox"
                      checked={confirmSubmitConsent}
                      onChange={(e) => setConfirmSubmitConsent(e.target.checked)}
                      className="mt-0.5"
                    />
                    <span>
                      I explicitly authorize UniGlobe to{" "}
                      {state.integration.direct_native_submission_enabled
                        ? `transmit my application package directly to ${state.application.institution_name}.`
                        : `generate my completed Official External Portal Handoff package for ${state.application.institution_name} (understanding that external portal submission requires completing final submission on the university's official portal).`}
                    </span>
                  </label>

                  <div className="flex flex-wrap items-center gap-3">
                    {state.integration.direct_native_submission_enabled ? (
                      <button
                        type="button"
                        data-testid="submit-native-uniglobe-btn"
                        disabled={
                          submittingEngine ||
                          !state.validation.is_ready_to_submit ||
                          !confirmSubmitConsent
                        }
                        onClick={() => handleEngineSubmit("native")}
                        className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-emerald-700 disabled:opacity-50"
                      >
                        {submittingEngine ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Send className="h-4 w-4" />
                        )}
                        <span>Submit Directly Through UniGlobe</span>
                      </button>
                    ) : (
                      <button
                        type="button"
                        data-testid="prepare-external-handoff-btn"
                        disabled={
                          submittingEngine ||
                          !state.validation.is_ready_to_submit ||
                          !confirmSubmitConsent
                        }
                        onClick={() => handleEngineSubmit("external_handoff")}
                        className="inline-flex items-center gap-2 rounded-xl bg-zinc-900 px-5 py-2.5 text-xs font-bold text-white shadow-2xs hover:bg-zinc-800 disabled:opacity-50"
                      >
                        {submittingEngine ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Send className="h-4 w-4" />
                        )}
                        <span>Prepare Official External Portal Handoff Package</span>
                      </button>
                    )}

                    {state.application.status !== "withdrawn" && (
                      <button
                        type="button"
                        onClick={async () => {
                          await withdrawApplication(applicationId, "Withdrawn by applicant in builder");
                          const refreshed = await fetchApplicationBuilderState(applicationId);
                          hydrateFromBuilderState(refreshed);
                        }}
                        className="rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                      >
                        Withdraw Application
                      </button>
                    )}
                  </div>
                </div>
              )}

              {/* Honest External Self-Reported Submission Form (only when no active direct native integration) */}
              {!state.integration.direct_native_submission_enabled && !isLockedSubmitted && (
                <form
                  onSubmit={handleSelfReportExternal}
                  data-testid="self-report-external-submit-form"
                  className="rounded-2xl border border-violet-200 bg-violet-50/40 p-4 space-y-3"
                >
                  <h3 className="text-xs font-extrabold text-violet-950">
                    Completed Submission on the University&apos;s Official External Portal? Record It Here:
                  </h3>
                  <p className="text-[11px] text-violet-900">
                    Recorded honestly as{" "}
                    <strong>Submitted externally — student reported</strong> (never misrepresented as a
                    UniGlobe native transmission or institutional confirmation).
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <input
                      type="text"
                      data-testid="external-conf-number-input"
                      value={extConfNumber}
                      onChange={(e) => setExtConfNumber(e.target.value)}
                      placeholder="Portal confirmation # (optional)"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <input
                      type="text"
                      value={extSubmittedVia}
                      onChange={(e) => setExtSubmittedVia(e.target.value)}
                      placeholder="Official portal name"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                    <input
                      type="text"
                      value={extNote}
                      onChange={(e) => setExtNote(e.target.value)}
                      placeholder="Submission note (optional)"
                      className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <label className="flex items-start gap-2 rounded-xl border border-violet-200 bg-white p-3 text-[11px] text-violet-950 cursor-pointer">
                    <input
                      type="checkbox"
                      data-testid="confirm-external-lock-checkbox"
                      checked={confirmExternalLock}
                      onChange={(e) => setConfirmExternalLock(e.target.checked)}
                      className="mt-0.5 h-4 w-4 rounded border-violet-300 text-violet-700"
                    />
                    <span>
                      {t(
                        "app.confirm_ext_lock_warning",
                        "I confirm that I submitted this application on the university's official external portal, and I understand that recording this permanently locks this application's profile snapshot and responses (marked honestly as Student-Reported External Submission, unverified by the institution)."
                      )}
                    </span>
                  </label>
                  <button
                    type="submit"
                    data-testid="record-external-submission-btn"
                    disabled={reportingExternal || !confirmExternalLock}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-violet-700 px-4 py-2 text-xs font-bold text-white hover:bg-violet-800 disabled:opacity-50"
                  >
                    <span>Record Self-Reported External Submission</span>
                  </button>
                </form>
              )}

              {/* Immutable Submission Receipts & Handoff Summaries */}
              {state.receipts.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-xs font-extrabold uppercase tracking-wide text-zinc-500">
                    Submission Receipts &amp; External Portal Handoff Packages
                  </h3>
                  {state.receipts.map((rc) => (
                    <div
                      key={rc.id}
                      data-testid="builder-receipt-card"
                      className="rounded-2xl border border-zinc-200 bg-zinc-50 p-4 text-xs space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono font-extrabold text-zinc-950">
                          {rc.receipt_number}
                        </span>
                        <span className="rounded-full border border-zinc-300 bg-white px-2.5 py-0.5 text-[11px] font-bold text-zinc-900">
                          {rc.status_label}
                        </span>
                      </div>
                      <p className="text-zinc-600">
                        Channel: <strong>{rc.submission_channel}</strong>
                        {rc.provider_reference ? ` • Reference: ${rc.provider_reference}` : ""} • Issued:{" "}
                        {rc.issued_at.slice(0, 19).replace("T", " ")} UTC
                      </p>
                      {rc.reentry_fields_required.length > 0 && (
                        <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-2.5 text-[11px] text-amber-950">
                          <strong>Fields to enter on the official university portal:</strong>{" "}
                          {rc.reentry_fields_required.join(" • ")}
                        </div>
                      )}
                      {rc.external_portal_url && (
                        <a
                          href={rc.external_portal_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-bold text-indigo-700 hover:underline"
                        >
                          <span>Open Official University Portal ({rc.external_portal_url})</span>
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* Previous / Next Section Footer Controls */}
          <div className="flex items-center justify-between pt-2">
            <button
              type="button"
              disabled={currentSectionIndex <= 0}
              onClick={() => {
                if (currentSectionIndex > 0) {
                  setActiveSection(sectionsMeta[currentSectionIndex - 1].key);
                }
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200 bg-white px-4 py-2 text-xs font-bold text-zinc-800 hover:bg-zinc-50 disabled:opacity-40"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Previous Section</span>
            </button>

            <button
              type="button"
              disabled={currentSectionIndex >= sectionsMeta.length - 1}
              onClick={() => {
                if (currentSectionIndex < sectionsMeta.length - 1) {
                  setActiveSection(sectionsMeta[currentSectionIndex + 1].key);
                }
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-40"
            >
              <span>Next Section</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </main>
      </div>
    </div>
  );
}
