"use client";

import React, { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowRightLeft,
  Bot,
  Building2,
  Calendar,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Compass,
  Copy,
  ExternalLink,
  FileCheck2,
  FileText,
  Globe2,
  GraduationCap,
  HelpCircle,
  History,
  ListChecks,
  PenLine,
  Plus,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  Users,
} from "lucide-react";
import {
  ApplicationReadinessReview,
  ApplicationRecommendationItem,
  ApplicationRouteItem,
  ApplicationWorkspace,
  CountryItem,
  countryCodeToFlag,
  createApplication,
  createRecommender,
  createStudentEssay,
  deleteApplicationWorkspace,
  deleteRecommender,
  deleteStudentEssay,
  duplicateStudentEssay,
  fetchApplicationQuestions,
  fetchApplicationReadinessReview,
  fetchApplicationRecommendations,
  fetchApplications,
  fetchCountries,
  fetchInstitutionRouting,
  fetchRecommenders,
  fetchRoutingDirectory,
  fetchStudentEssays,
  fetchUnifiedDeadlines,
  InstitutionAutocompleteItem,
  InstitutionRoutingResolution,
  linkRecommenderToApplication,
  QuestionPromptWithResponse,
  RecommenderItem,
  recordExternalRedirect,
  refreshApplicationChecklist,
  reportExternalSubmission,
  saveQuestionResponse,
  searchInstitutions,
  StudentEssayItem,
  UnifiedDeadlineEvent,
  updateApplicationRecommendation,
  updateApplicationStatus,
  updateRequirementItemStatus,
  updateStudentEssay,
  uploadSubmissionEvidence,
} from "@/lib/api-client";
import { OfficialPortalCard } from "@/components/universities/OfficialPortalCard";
import { CountryUniversityFilterBar } from "@/components/universities/CountryUniversityFilterBar";
import { detectCountryUniversityConflict, normalizeCountryTokenClient, splitCsvUnique } from "@/lib/filter-state";
import { auth } from "@/lib/auth";
import { isStudentPathway, StudentPathway } from "@/lib/pathway-routing";
import { useI18n } from "@/lib/i18n/context";

type WorkspaceTab =
  | "tracker"
  | "questions"
  | "essays"
  | "recommendations"
  | "deadlines"
  | "review"
  | "directory";

const VALID_TABS: WorkspaceTab[] = [
  "tracker",
  "questions",
  "essays",
  "recommendations",
  "deadlines",
  "review",
  "directory",
];

const LIFECYCLE_STEP_KEYS = [
  "not_started",
  "interested",
  "researching",
  "preparing",
  "ready_to_apply",
  "redirected_to_external_portal",
  "student_reported_submitted",
  "submission_confirmed",
  "under_review",
  "accepted",
  "rejected",
  "withdrawn",
] as const;

const STATUS_BADGE_STYLE: Record<string, { bg: string; text: string; border: string }> = {
  not_started: { bg: "bg-zinc-100", text: "text-zinc-700", border: "border-zinc-200" },
  draft: { bg: "bg-zinc-100", text: "text-zinc-700", border: "border-zinc-200" },
  interested: { bg: "bg-cyan-50", text: "text-cyan-800", border: "border-cyan-200" },
  researching: { bg: "bg-blue-50", text: "text-blue-800", border: "border-blue-200" },
  preparing: { bg: "bg-sky-50", text: "text-sky-800", border: "border-sky-200" },
  in_progress: { bg: "bg-sky-50", text: "text-sky-800", border: "border-sky-200" },
  ready_for_review: { bg: "bg-indigo-50", text: "text-indigo-800", border: "border-indigo-200" },
  awaiting_student_confirmation: { bg: "bg-amber-50", text: "text-amber-800", border: "border-amber-200" },
  ready_to_apply: { bg: "bg-indigo-50", text: "text-indigo-800", border: "border-indigo-200" },
  ready_to_submit: { bg: "bg-indigo-50", text: "text-indigo-800", border: "border-indigo-200" },
  submitting: { bg: "bg-amber-50", text: "text-amber-900", border: "border-amber-300" },
  redirected_to_external_portal: { bg: "bg-amber-50", text: "text-amber-800", border: "border-amber-200" },
  submitted_through_uniglobe: { bg: "bg-emerald-50", text: "text-emerald-900", border: "border-emerald-300" },
  student_reported_submitted: { bg: "bg-violet-50", text: "text-violet-800", border: "border-violet-200" },
  submitted_externally_self_reported: { bg: "bg-violet-50", text: "text-violet-800", border: "border-violet-200" },
  submission_confirmed: { bg: "bg-emerald-50", text: "text-emerald-800", border: "border-emerald-200" },
  submission_failed: { bg: "bg-red-50", text: "text-red-800", border: "border-red-200" },
  under_review: { bg: "bg-orange-50", text: "text-orange-800", border: "border-orange-200" },
  accepted: { bg: "bg-green-50", text: "text-green-800", border: "border-green-200" },
  rejected: { bg: "bg-red-50", text: "text-red-800", border: "border-red-200" },
  withdrawn: { bg: "bg-stone-100", text: "text-stone-700", border: "border-stone-200" },
};

function formatDateShort(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toISOString().slice(0, 10);
}

function countWordsClient(text: string): number {
  const trimmed = text.trim();
  if (!trimmed) return 0;
  return trimmed.split(/\s+/).length;
}

function ApplicationsWorkspaceContent() {
  const { direction, t, language } = useI18n();
  const searchParams = useSearchParams();

  const paramTab = searchParams.get("tab") as WorkspaceTab | null;
  const initialTab: WorkspaceTab = paramTab && VALID_TABS.includes(paramTab) ? paramTab : "tracker";
  const paramAppId = searchParams.get("app_id") || "";
  const prefillInstitutionId = searchParams.get("institution_id") || searchParams.get("institution") || "";
  const rawPathway = searchParams.get("pathway");
  const prefillPathway: "first_year" | "transfer" | "graduate" =
    rawPathway === "transfer" ? "transfer" : rawPathway === "graduate" ? "graduate" : "first_year";

  const [activeTab, setActiveTab] = useState<WorkspaceTab>(initialTab);
  const [applications, setApplications] = useState<ApplicationWorkspace[]>([]);
  const [activeAppId, setActiveAppId] = useState<string>(paramAppId);
  const [lockedPathway, setLockedPathway] = useState<StudentPathway | null>(null);
  const [pathwayFilter, setPathwayFilter] = useState<"all" | "first_year" | "transfer" | "graduate">("all");
  const [loadingApps, setLoadingApps] = useState(true);

  // Quick Launch / Start New Application controls
  const [countries, setCountries] = useState<CountryItem[]>([]);
  const [quickLaunchCountries, setQuickLaunchCountries] = useState<string[]>(
    Array.from(
      new Set(
        splitCsvUnique(searchParams.get("country_codes") || searchParams.get("country"))
          .map((c) => normalizeCountryTokenClient(c))
          .filter(Boolean)
      )
    )
  );
  const [selectedInstId, setSelectedInstId] = useState(
    prefillInstitutionId || splitCsvUnique(searchParams.get("institution_ids"))[0] || ""
  );
  const [selectedInstItem, setSelectedInstItem] = useState<InstitutionAutocompleteItem | null>(null);
  const [newPathway, setNewPathway] = useState<"first_year" | "transfer" | "graduate">(prefillPathway);
  const [newMajor, setNewMajor] = useState("");
  const [newTerm, setNewTerm] = useState("Fall 2027");
  const [instResolution, setInstResolution] = useState<InstitutionRoutingResolution | null>(null);
  const [creatingApp, setCreatingApp] = useState(false);

  // Interactive per-application tracker panels
  const [expandedHistory, setExpandedHistory] = useState<Record<string, boolean>>({});
  const [submissionFormOpen, setSubmissionFormOpen] = useState<Record<string, boolean>>({});
  const [confNumByApp, setConfNumByApp] = useState<Record<string, string>>({});
  const [submittedViaByApp, setSubmittedViaByApp] = useState<Record<string, string>>({});
  const [subNoteByApp, setSubNoteByApp] = useState<Record<string, string>>({});
  const [evidenceFileByApp, setEvidenceFileByApp] = useState<Record<string, File | null>>({});
  const [evidenceTypeByApp, setEvidenceTypeByApp] = useState<Record<string, string>>({});
  const [actionBusy, setActionBusy] = useState<Record<string, boolean>>({});
  const [banner, setBanner] = useState<{ type: "info" | "warning" | "error"; text: string } | null>(null);

  // Stage 6: Application Questions state
  const [questions, setQuestions] = useState<QuestionPromptWithResponse[]>([]);
  const [questionDrafts, setQuestionDrafts] = useState<Record<string, string>>({});
  const [loadingQuestions, setLoadingQuestions] = useState(false);
  const [savingQuestionKey, setSavingQuestionKey] = useState<string | null>(null);

  // Stage 7: Essay Workspace state
  const [essays, setEssays] = useState<StudentEssayItem[]>([]);
  const [selectedEssayId, setSelectedEssayId] = useState<string>("");
  const [essayTitle, setEssayTitle] = useState("");
  const [essayType, setEssayType] = useState("personal_statement");
  const [essayPrompt, setEssayPrompt] = useState("");
  const [essayBody, setEssayBody] = useState("");
  const [essayAppId, setEssayAppId] = useState<string>("");
  const [essayWordLimit, setEssayWordLimit] = useState<string>("650");
  const [essayCharLimit, setEssayCharLimit] = useState<string>("4000");
  const [essayStatus, setEssayStatus] = useState<string>("draft");
  const [savingEssay, setSavingEssay] = useState(false);
  const [dupTargetAppId, setDupTargetAppId] = useState<string>("");

  // Stage 8: Recommendations state
  const [recommenders, setRecommenders] = useState<RecommenderItem[]>([]);
  const [recEmailConfigured, setRecEmailConfigured] = useState(false);
  const [recDeliveryNotice, setRecDeliveryNotice] = useState("");
  const [appRecs, setAppRecs] = useState<ApplicationRecommendationItem[]>([]);
  const [recType, setRecType] = useState("teacher");
  const [recName, setRecName] = useState("");
  const [recSubject, setRecSubject] = useState("");
  const [recOrg, setRecOrg] = useState("");
  const [recEmail, setRecEmail] = useState("");
  const [assignRecId, setAssignRecId] = useState("");
  const [assignAppId, setAssignAppId] = useState("");
  const [assignRole, setAssignRole] = useState("Academic Teacher Recommendation");
  const [assignInstructions, setAssignInstructions] = useState("");

  // Stage 10: Deadlines Calendar & List state
  const [deadlineEvents, setDeadlineEvents] = useState<UnifiedDeadlineEvent[]>([]);
  const [deadlineViewMode, setDeadlineViewMode] = useState<"list" | "calendar">("list");
  const [deadlineBucketFilter, setDeadlineBucketFilter] = useState<string>("all");
  const [calendarMonth, setCalendarMonth] = useState<Date>(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });

  // Stage 11: Application Readiness Review state
  const [readinessReview, setReadinessReview] = useState<ApplicationReadinessReview | null>(null);
  const [loadingReview, setLoadingReview] = useState(false);

  // Stage 12: Official Routing Directory state
  const [routes, setRoutes] = useState<ApplicationRouteItem[]>([]);
  const [loadingRoutes, setLoadingRoutes] = useState(false);
  const [dirSearch, setDirSearch] = useState("");
  const [dirCountry, setDirCountry] = useState("");
  const [dirPathway, setDirPathway] = useState<"all" | "first_year" | "transfer" | "graduate">("all");
  const [dirVerifiedOnly, setDirVerifiedOnly] = useState(true);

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

  const loadApplications = useCallback(async () => {
    setLoadingApps(true);
    try {
      const data = await fetchApplications();
      setApplications(data);
      if (data.length > 0) {
        setActiveAppId((prev) => (prev && data.some((a) => a.id === prev) ? prev : paramAppId || data[0].id));
        setAssignAppId((prev) => prev || data[0].id);
      }
    } catch (e) {
      setBanner({
        type: "error",
        text: e instanceof Error ? e.message : t("app.notice_load_error", "Failed to load applications."),
      });
    } finally {
      setLoadingApps(false);
    }
  }, [paramAppId, t]);

  useEffect(() => {
    const syncPw = () => {
      const sess = auth.getSession();
      if (auth.hasRealSession() && isStudentPathway(sess.user?.applicantType)) {
        const pw = sess.user!.applicantType;
        setLockedPathway(pw);
        setNewPathway(pw);
        setPathwayFilter(pw);
        setDirPathway(pw);
      } else {
        setLockedPathway(null);
      }
    };
    syncPw();
    return auth.onAuthChange(syncPw);
  }, []);

  useEffect(() => {
    loadApplications();
    fetchCountries().then(setCountries).catch(() => {});
    if (!prefillInstitutionId) {
      searchInstitutions({ q: "McGill University", limit: 1 })
        .then((res) => {
          if (res.items[0]) setSelectedInstId(res.items[0].id);
        })
        .catch(() => {});
    }
  }, [loadApplications, prefillInstitutionId]);

  useEffect(() => {
    if (!selectedInstId) {
      setInstResolution(null);
      return;
    }
    fetchInstitutionRouting(selectedInstId, newPathway)
      .then(setInstResolution)
      .catch(() => setInstResolution(null));
  }, [selectedInstId, newPathway]);

  // Load Questions when tab === "questions" or activeAppId changes
  const loadQuestions = useCallback(async (appId?: string) => {
    setLoadingQuestions(true);
    try {
      const items = await fetchApplicationQuestions(appId || undefined);
      setQuestions(items);
      const nextDrafts: Record<string, string> = {};
      for (const q of items) {
        nextDrafts[q.prompt_id] = q.effective_response_text || "";
      }
      setQuestionDrafts(nextDrafts);
    } finally {
      setLoadingQuestions(false);
    }
  }, []);

  // Load Essays
  const hydrateEssayEditor = (essay: StudentEssayItem) => {
    setSelectedEssayId(essay.id);
    setEssayTitle(essay.title);
    setEssayType(essay.essay_type);
    setEssayPrompt(essay.prompt_text || "");
    setEssayBody(essay.body_text || "");
    setEssayAppId(essay.application_id || "");
    setEssayWordLimit(essay.word_limit ? String(essay.word_limit) : "");
    setEssayCharLimit(essay.char_limit ? String(essay.char_limit) : "");
    setEssayStatus(essay.status || "draft");
  };

  const loadEssays = useCallback(async () => {
    const list = await fetchStudentEssays();
    setEssays(list);
    if (list.length > 0 && !selectedEssayId) {
      hydrateEssayEditor(list[0]);
    }
  }, [selectedEssayId]);

  // Load Recommendations
  const loadRecommendations = useCallback(async () => {
    const [recData, linkData] = await Promise.all([
      fetchRecommenders(),
      fetchApplicationRecommendations(),
    ]);
    setRecommenders(recData.items || []);
    setRecEmailConfigured(Boolean(recData.email_delivery_configured));
    setRecDeliveryNotice(recData.delivery_notice || "");
    setAppRecs(linkData);
    if (recData.items?.[0] && !assignRecId) {
      setAssignRecId(recData.items[0].id);
    }
  }, [assignRecId]);

  // Load Deadlines
  const loadDeadlines = useCallback(async () => {
    const evs = await fetchUnifiedDeadlines();
    setDeadlineEvents(evs);
    const firstDated = evs.find((e) => e.deadline_date);
    if (firstDated?.deadline_date) {
      const dt = new Date(firstDated.deadline_date);
      if (!Number.isNaN(dt.getTime())) {
        setCalendarMonth(new Date(dt.getFullYear(), dt.getMonth(), 1));
      }
    }
  }, []);

  // Load Readiness Review
  const loadReadinessReview = useCallback(async (appId: string) => {
    if (!appId) {
      setReadinessReview(null);
      return;
    }
    setLoadingReview(true);
    try {
      const rev = await fetchApplicationReadinessReview(appId);
      setReadinessReview(rev);
    } finally {
      setLoadingReview(false);
    }
  }, []);

  // Load Official Directory
  const loadDirectory = useCallback(async () => {
    setLoadingRoutes(true);
    try {
      const data = await fetchRoutingDirectory({
        q: dirSearch || undefined,
        country: dirCountry || undefined,
        applicant_type: dirPathway === "graduate" ? "all" : dirPathway,
        verified_only: dirVerifiedOnly,
        limit: 120,
      });
      setRoutes(
        dirPathway === "graduate" ? data.filter((r) => r.applicant_type === "graduate") : data
      );
    } catch {
      setRoutes([]);
    } finally {
      setLoadingRoutes(false);
    }
  }, [dirSearch, dirCountry, dirPathway, dirVerifiedOnly]);

  useEffect(() => {
    if (activeTab === "questions") loadQuestions(activeAppId);
    if (activeTab === "essays") loadEssays();
    if (activeTab === "recommendations") loadRecommendations();
    if (activeTab === "deadlines") loadDeadlines();
    if (activeTab === "review" && activeAppId) loadReadinessReview(activeAppId);
    if (activeTab === "directory") loadDirectory();
  }, [
    activeTab,
    activeAppId,
    loadQuestions,
    loadEssays,
    loadRecommendations,
    loadDeadlines,
    loadReadinessReview,
    loadDirectory,
  ]);

  const filteredApplications = useMemo(() => {
    if (pathwayFilter === "all") return applications;
    return applications.filter((a) => a.applicant_type === pathwayFilter);
  }, [applications, pathwayFilter]);

  const updateOneApplication = (updated: ApplicationWorkspace) => {
    setApplications((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
  };

  const handleStartWorkspace = async (
    institutionId: string,
    pathway: "first_year" | "transfer" | "graduate",
    routeId?: string
  ) => {
    if (!institutionId) return;
    setCreatingApp(true);
    setBanner(null);
    try {
      const created = await createApplication(
        institutionId,
        pathway,
        newMajor || undefined,
        newTerm || undefined,
        routeId
      );
      setApplications((prev) => {
        const exists = prev.some((a) => a.id === created.id);
        return exists ? prev.map((a) => (a.id === created.id ? created : a)) : [created, ...prev];
      });
      setActiveAppId(created.id);
      setActiveTab("tracker");
      setBanner({
        type: "info",
        text: t("app.notice_workspace_active", "Application workspace active for {name} ({pathway}).")
          .replace("{name}", created.institution?.official_name || t("dash.institution_fallback", "Institution"))
          .replace(
            "{pathway}",
            pathway === "transfer"
              ? t("common.transfer", "Transfer")
              : pathway === "graduate"
                ? t("common.graduate", "Graduate")
                : t("common.first_year", "First-Year")
          ),
      });
    } catch (e) {
      setBanner({
        type: "error",
        text: e instanceof Error ? e.message : t("app.notice_create_error", "Could not start workspace."),
      });
    } finally {
      setCreatingApp(false);
    }
  };

  const handlePortalLaunchFromCard = async (
    app: ApplicationWorkspace,
    route: ApplicationRouteItem | null,
    targetUrl: string,
    ackUnverified: boolean
  ) => {
    setActionBusy((prev) => ({ ...prev, [app.id]: true }));
    setBanner(null);
    try {
      const result = await recordExternalRedirect(app.id, {
        route_id: route?.id,
        acknowledge_unverified: ackUnverified,
      });
      updateOneApplication(result.application);
      setBanner({
        type: "info",
        text: t(
          "app.redirect_recorded_notice",
          result.notice ||
            "External redirect recorded. UniGlobe never submits on external portals and has NOT marked your application submitted."
        ),
      });
      window.open(result.redirect_url || targetUrl, "_blank", "noopener,noreferrer");
    } catch (e) {
      setBanner({
        type: "warning",
        text:
          e instanceof Error
            ? e.message
            : t("app.notice_redirect_blocked", "External redirect blocked until destination is verified."),
      });
    } finally {
      setActionBusy((prev) => ({ ...prev, [app.id]: false }));
    }
  };

  const handleReportSubmissionAndEvidence = async (app: ApplicationWorkspace) => {
    const file = evidenceFileByApp[app.id];
    const confNum = (confNumByApp[app.id] || "").trim();
    const via = (submittedViaByApp[app.id] || "").trim() || app.external_platform_name || undefined;
    const note = (subNoteByApp[app.id] || "").trim();

    if (!confNum && !file && !note) {
      setBanner({
        type: "warning",
        text: t(
          "app.notice_evidence_required",
          "Enter your confirmation number, a note, or upload a confirmation screenshot/PDF."
        ),
      });
      return;
    }

    setActionBusy((prev) => ({ ...prev, [app.id]: true }));
    setBanner(null);
    try {
      let latest = await reportExternalSubmission(app.id, {
        external_confirmation_number: confNum || undefined,
        submitted_via: via,
        note: note || undefined,
      });

      if (file) {
        try {
          await uploadSubmissionEvidence(app.id, {
            file,
            evidence_type: evidenceTypeByApp[app.id] || "portal_screenshot",
            external_confirmation_number: confNum || undefined,
            submitted_note: note || undefined,
          });
          const refreshed = await fetchApplications();
          const found = refreshed.find((a) => a.id === app.id);
          if (found) latest = found;
        } catch (uploadErr) {
          setBanner({
            type: "warning",
            text:
              uploadErr instanceof Error
                ? `Self-report saved; file upload skipped (${uploadErr.message})`
                : "Self-report saved; binary upload currently disabled.",
          });
        }
      }

      updateOneApplication(latest);
      setEvidenceFileByApp((prev) => ({ ...prev, [app.id]: null }));
      setSubmissionFormOpen((prev) => ({ ...prev, [app.id]: false }));
      setBanner((prev) =>
        prev || {
          type: "info",
          text: t(
            "app.notice_report_saved",
            "Self-reported external submission saved. Final confirmation awaits institutional or verifier proof."
          ),
        }
      );
    } catch (e) {
      setBanner({ type: "error", text: e instanceof Error ? e.message : "Failed to save submission report" });
    } finally {
      setActionBusy((prev) => ({ ...prev, [app.id]: false }));
    }
  };

  // Stage 6 Save Question Handler
  const handleSaveQuestion = async (q: QuestionPromptWithResponse, saveAsShared: boolean) => {
    setSavingQuestionKey(q.prompt_id);
    setBanner(null);
    try {
      const val = questionDrafts[q.prompt_id] ?? "";
      await saveQuestionResponse({
        question_key: q.question_key,
        prompt_id: q.prompt_id,
        application_id: saveAsShared ? undefined : activeAppId || undefined,
        response_text: val,
        save_as_shared: saveAsShared,
        status: val.trim() ? "completed" : "draft",
      });
      await loadQuestions(activeAppId);
      setBanner({
        type: "info",
        text: saveAsShared
          ? t("q.saved_shared", "Saved reusable response across all matching university applications.")
          : t("q.saved_override", "Saved university-specific response for this application."),
      });
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to save response",
      });
    } finally {
      setSavingQuestionKey(null);
    }
  };

  // Stage 7 Essay Handlers
  const handleNewEssayBlank = () => {
    setSelectedEssayId("");
    setEssayTitle("");
    setEssayType("personal_statement");
    setEssayPrompt("");
    setEssayBody("");
    setEssayAppId(activeAppId || "");
    setEssayWordLimit("650");
    setEssayCharLimit("4000");
    setEssayStatus("draft");
  };

  const handleSaveEssay = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!essayTitle.trim()) return;
    setSavingEssay(true);
    setBanner(null);
    try {
      const wl = essayWordLimit.trim() ? parseInt(essayWordLimit, 10) : undefined;
      const cl = essayCharLimit.trim() ? parseInt(essayCharLimit, 10) : undefined;
      if (selectedEssayId) {
        const updated = await updateStudentEssay(selectedEssayId, {
          title: essayTitle.trim(),
          essay_type: essayType,
          prompt_text: essayPrompt || "",
          body_text: essayBody,
          application_id: essayAppId || null,
          word_limit: wl ?? null,
          char_limit: cl ?? null,
          status: essayStatus,
        });
        setEssays((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
        hydrateEssayEditor(updated);
      } else {
        const created = await createStudentEssay({
          title: essayTitle.trim(),
          essay_type: essayType,
          prompt_text: essayPrompt || undefined,
          body_text: essayBody,
          application_id: essayAppId || undefined,
          word_limit: wl,
          char_limit: cl,
          status: essayStatus,
        });
        setEssays((prev) => [created, ...prev]);
        hydrateEssayEditor(created);
      }
      setBanner({ type: "info", text: t("essay.saved_notice", "Essay draft saved under your full editorial control.") });
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to save essay" });
    } finally {
      setSavingEssay(false);
    }
  };

  const handleDuplicateEssay = async (forAppId?: string) => {
    if (!selectedEssayId) return;
    setSavingEssay(true);
    try {
      const targetApp = applications.find((a) => a.id === forAppId);
      const suffix = targetApp?.institution?.official_name ? ` (${targetApp.institution.official_name})` : " (Copy)";
      const copy = await duplicateStudentEssay(selectedEssayId, forAppId || undefined, `${essayTitle}${suffix}`);
      setEssays((prev) => [copy, ...prev]);
      hydrateEssayEditor(copy);
      setBanner({
        type: "info",
        text: t("essay.duplicated_notice", "Created independent essay version."),
      });
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to duplicate essay" });
    } finally {
      setSavingEssay(false);
    }
  };

  // Stage 8 Recommendation Handlers
  const handleAddRecommender = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recName.trim()) return;
    try {
      const created = await createRecommender({
        recommender_type: recType,
        full_name: recName.trim(),
        title_or_subject: recSubject.trim() || undefined,
        institution_or_organization: recOrg.trim() || undefined,
        email: recEmail.trim() || undefined,
      });
      setRecommenders((prev) => [created, ...prev]);
      setAssignRecId(created.id);
      setRecName("");
      setRecSubject("");
      setRecOrg("");
      setRecEmail("");
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to save recommender" });
    }
  };

  const handleAssignRecommender = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignRecId || !assignAppId) return;
    try {
      await linkRecommenderToApplication({
        application_id: assignAppId,
        recommender_id: assignRecId,
        requirement_role: assignRole,
        submission_instructions: assignInstructions || undefined,
        status: "planned",
      });
      setAssignInstructions("");
      await loadRecommendations();
    } catch (err) {
      setBanner({ type: "error", text: err instanceof Error ? err.message : "Failed to assign recommender" });
    }
  };

  // Live Essay metrics
  const liveWords = countWordsClient(essayBody);
  const liveChars = essayBody.length;
  const parsedWl = essayWordLimit ? parseInt(essayWordLimit, 10) : null;
  const parsedCl = essayCharLimit ? parseInt(essayCharLimit, 10) : null;
  const overWl = Boolean(parsedWl && liveWords > parsedWl);
  const overCl = Boolean(parsedCl && liveChars > parsedCl);

  // Calendar grid computation for Stage 10
  const calendarDays = useMemo(() => {
    const year = calendarMonth.getFullYear();
    const month = calendarMonth.getMonth();
    const firstWeekday = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const cells: Array<{ day: number | null; isoDate: string | null; events: UnifiedDeadlineEvent[] }> = [];

    for (let i = 0; i < firstWeekday; i++) {
      cells.push({ day: null, isoDate: null, events: [] });
    }
    for (let d = 1; d <= daysInMonth; d++) {
      const iso = `${year}-${String(month + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      const evs = deadlineEvents.filter((e) => e.deadline_date === iso);
      cells.push({ day: d, isoDate: iso, events: evs });
    }
    return cells;
  }, [calendarMonth, deadlineEvents]);

  const quickLaunchConflict = useMemo(
    () =>
      detectCountryUniversityConflict(
        quickLaunchCountries,
        selectedInstItem ? [selectedInstItem] : []
      ),
    [quickLaunchCountries, selectedInstItem]
  );

  const filteredDeadlines = useMemo(() => {
    if (deadlineBucketFilter === "all") return deadlineEvents;
    return deadlineEvents.filter((d) => d.status_bucket === deadlineBucketFilter);
  }, [deadlineEvents, deadlineBucketFilter]);

  return (
    <div dir={direction} className="min-h-screen bg-[#fafafc] text-zinc-900 pb-20">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 pt-8">
        {/* Top Header */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 border-b border-zinc-200 pb-6">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-[11px] font-semibold text-emerald-800">
              <ShieldCheck className="h-3.5 w-3.5" />
              {t("app.badge_honest", "Unified Global Application Workspace & Official Portal Handoff")}
            </div>
            <h1 className="mt-2.5 text-2xl sm:text-3xl font-extrabold tracking-tight text-zinc-900">
              {t("applications.title", "My University Applications & Preparation Workspace")}
            </h1>
            <p className="mt-1.5 text-sm text-zinc-600 max-w-3xl">
              {t(
                "applications.subtitle",
                "Reuse your universal student profile across multiple universities, answer shared and school-specific prompts, draft essays, track deadlines, and open verified official portals."
              )}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <Link
              href="/universities"
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
            >
              <Compass className="h-3.5 w-3.5 text-indigo-600" />
              {t("univ.title", "Global Universities")}
            </Link>
            <Link
              href="/documents"
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
            >
              <FileText className="h-3.5 w-3.5 text-emerald-600" />
              {t("nav.documents", "Documents")}
            </Link>
            <Link
              href="/integrations"
              data-testid="open-integrations-directory-link"
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 py-2 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
            >
              <ShieldCheck className="h-3.5 w-3.5 text-indigo-600" />
              {t("integrations.link_label", "Integration Directory")}
            </Link>
            <Link
              href="/counselor"
              className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-2 text-xs font-semibold text-white hover:bg-zinc-800"
            >
              <Bot className="h-3.5 w-3.5" />
              {t("nav.counselor", "AI Counselor")}
            </Link>
          </div>
        </div>

        {/* Honesty Banner */}
        <div className="mt-5 rounded-xl border border-indigo-200 bg-indigo-50/70 p-3.5 text-xs text-indigo-950 flex items-start gap-3">
          <ShieldAlert className="h-4 w-4 text-indigo-700 mt-0.5 shrink-0" />
          <div>
            <span className="font-semibold">
              {t("app.honesty_title", "Transparent External Submission Policy:")}
            </span>{" "}
            {t(
              "app.honesty_body",
              "UniGlobe never submits applications automatically on your behalf and never fabricates portal URLs. Clicking an official portal link moves your tracker to"
            )}{" "}
            <code className="font-mono text-[11px] bg-white px-1 py-0.5 rounded border border-indigo-200">
              redirected_to_external_portal
            </code>
            , {t("app.honesty_then", "then")}{" "}
            <code className="font-mono text-[11px] bg-white px-1 py-0.5 rounded border border-indigo-200">
              student_reported_submitted
            </code>{" "}
            {t("app.honesty_confirm", "when you report it, and")}{" "}
            <code className="font-mono text-[11px] bg-white px-1 py-0.5 rounded border border-indigo-200">
              submission_confirmed
            </code>{" "}
            {t("app.honesty_end", "only after institutional or verifier confirmation.")}
          </div>
        </div>

        {banner && (
          <div
            role="status"
            className={`mt-4 rounded-xl border p-3.5 text-xs font-medium flex items-center justify-between gap-3 ${
              banner.type === "error"
                ? "bg-red-50 border-red-200 text-red-900"
                : banner.type === "warning"
                  ? "bg-amber-50 border-amber-200 text-amber-900"
                  : "bg-emerald-50 border-emerald-200 text-emerald-900"
            }`}
          >
            <span>{banner.text}</span>
            <button
              type="button"
              onClick={() => setBanner(null)}
              className="text-[11px] font-bold underline shrink-0"
            >
              {t("common.dismiss", "Dismiss")}
            </button>
          </div>
        )}

        {/* 7-Tab Unified Workspace Bar */}
        <div className="mt-6 flex flex-wrap items-center gap-1.5 rounded-2xl border border-zinc-200 bg-white p-1.5 shadow-xs">
          {(
            [
              {
                id: "tracker",
                icon: ListChecks,
                label: `${t("applications.tracker_tab", "My Applications")} (${applications.length})`,
              },
              {
                id: "questions",
                icon: HelpCircle,
                label: t("app.tab_questions", "Application Questions"),
              },
              {
                id: "essays",
                icon: PenLine,
                label: t("app.tab_essays", "Essay Workspace"),
              },
              {
                id: "recommendations",
                icon: Users,
                label: t("app.tab_recommendations", "Recommendations"),
              },
              {
                id: "deadlines",
                icon: Calendar,
                label: t("app.tab_deadlines", "Deadlines Calendar"),
              },
              {
                id: "review",
                icon: FileCheck2,
                label: t("app.tab_review", "Readiness Review"),
              },
              {
                id: "directory",
                icon: Globe2,
                label: t("applications.directory_tab", "Official Portal Directory"),
              },
            ] as const
          ).map((tb) => {
            const Icon = tb.icon;
            const active = activeTab === tb.id;
            return (
              <button
                key={tb.id}
                type="button"
                data-testid={`workspace-tab-${tb.id}`}
                onClick={() => setActiveTab(tb.id)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold transition-colors ${
                  active ? "bg-zinc-900 text-white" : "text-zinc-600 hover:text-zinc-900 hover:bg-zinc-50"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{tb.label}</span>
              </button>
            );
          })}
        </div>

        {/* =================================================================== */}
        {/* TAB 1: MY APPLICATIONS TRACKER (STAGES 4, 5 & 12)                   */}
        {/* =================================================================== */}
        {activeTab === "tracker" && (
          <div className="mt-6 space-y-6">
            {/* Quick Launch / Add University to My Applications (Stage 4) */}
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-4">
              <CountryUniversityFilterBar
                countryCodes={quickLaunchCountries}
                onCountryCodesChange={(codes) => setQuickLaunchCountries(codes)}
                institutionIds={selectedInstId ? [selectedInstId] : []}
                onInstitutionIdsChange={(ids, items) => {
                  setSelectedInstId(ids[0] || "");
                  setSelectedInstItem(items[0] || null);
                }}
                multipleCountries={true}
                multipleUniversities={false}
                acceptsFirstYear={newPathway === "first_year" ? true : undefined}
                acceptsTransfer={newPathway === "transfer" ? true : undefined}
                onClearAll={() => {
                  setQuickLaunchCountries([]);
                  setSelectedInstId("");
                  setSelectedInstItem(null);
                }}
              />

              <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pt-2 border-t border-zinc-100">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 flex-1">
                  <div>
                    <label className="block text-[11px] font-bold uppercase tracking-wide text-zinc-500 mb-1">
                      {t("app.applicant_pathway", "Applicant Pathway")}
                    </label>
                    {lockedPathway ? (
                      <div
                        data-testid="applications-locked-pathway"
                        className="w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs font-bold text-zinc-900"
                      >
                        {lockedPathway === "transfer"
                          ? t("common.transfer_applicant", "Transfer Applicant")
                          : t("common.first_year_applicant", "First-Year Applicant")}
                      </div>
                    ) : (
                      <select
                        aria-label={t("app.applicant_pathway", "Applicant Pathway")}
                        value={newPathway}
                        onChange={(e) => setNewPathway(e.target.value as "first_year" | "transfer" | "graduate")}
                        className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                      >
                        <option value="first_year">{t("common.first_year_applicant", "First-Year Applicant")}</option>
                        <option value="transfer">{t("common.transfer_applicant", "Transfer Applicant")}</option>
                        <option value="graduate">{t("common.graduate_applicant", "Graduate Applicant")}</option>
                      </select>
                    )}
                  </div>

                  <div>
                    <label className="block text-[11px] font-bold uppercase tracking-wide text-zinc-500 mb-1">
                      {t("app.intended_major", "Intended Program / Major")}
                    </label>
                    <input
                      type="text"
                      value={newMajor}
                      onChange={(e) => setNewMajor(e.target.value)}
                      placeholder={t("prof.intended_major_placeholder", "e.g. Computer Science, Law...")}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                    />
                  </div>

                  <div>
                    <label className="block text-[11px] font-bold uppercase tracking-wide text-zinc-500 mb-1">
                      {t("app.intended_term", "Enrollment Term")}
                    </label>
                    <select
                      value={newTerm}
                      onChange={(e) => setNewTerm(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                    >
                      <option value="Fall 2027">{t("term.fall_2027", "Fall 2027")}</option>
                      <option value="Spring 2028">{t("term.spring_2028", "Spring 2028")}</option>
                      <option value="Fall 2028">{t("term.fall_2028", "Fall 2028")}</option>
                    </select>
                  </div>
                </div>

                <button
                  type="button"
                  data-testid="add-university-workspace-btn"
                  disabled={!selectedInstId || creatingApp || quickLaunchConflict.conflict}
                  onClick={() =>
                    handleStartWorkspace(selectedInstId, newPathway, instResolution?.verified_routes?.[0]?.id)
                  }
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50 shrink-0"
                >
                  <Plus className="h-4 w-4" />
                  {creatingApp
                    ? t("common.creating", "Creating...")
                    : t("app.start_workspace", "Start Application Workspace")}
                </button>
              </div>

              {instResolution && (
                <div className="mt-3 pt-3 border-t border-zinc-100 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-600">
                  {instResolution.has_verified_destination ? (
                    <span className="inline-flex items-center gap-1.5 text-emerald-800 font-medium">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                      {t("app.verified_portal_available", "Verified portal available:")}{" "}
                      <strong>{instResolution.verified_routes[0]?.platform_name}</strong> (
                      <span dir="ltr" className="font-mono text-[11px]">
                        {instResolution.destination_domain || instResolution.verified_routes[0]?.official_url}
                      </span>
                      )
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-amber-800 font-medium">
                      <AlertTriangle className="h-3.5 w-3.5 text-amber-600" />
                      {instResolution.fallback_message || instResolution.notice}
                    </span>
                  )}
                </div>
              )}
            </div>

            {/* Pathway Filter Pills (hidden when student account is locked to a dedicated pathway) */}
            {!lockedPathway && (
              <div className="flex flex-wrap items-center gap-1.5">
                {(
                  [
                    { id: "all", label: t("app.all_pathways", "All Pathways") },
                    { id: "first_year", label: t("common.first_year", "First-Year") },
                    { id: "transfer", label: t("common.transfer", "Transfer") },
                    { id: "graduate", label: t("common.graduate", "Graduate") },
                  ] as const
                ).map((pill) => (
                  <button
                    key={pill.id}
                    type="button"
                    onClick={() => setPathwayFilter(pill.id)}
                    className={`rounded-full px-3 py-1.5 text-xs font-semibold border transition-colors ${
                      pathwayFilter === pill.id
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : "bg-white text-zinc-700 border-zinc-200 hover:bg-zinc-50"
                    }`}
                  >
                    {pill.label}
                  </button>
                ))}
              </div>
            )}

            {/* Active Application Cards */}
            {loadingApps ? (
              <div className="rounded-2xl border border-zinc-200 bg-white p-10 text-center text-sm text-zinc-500">
                {t("dash.loading", "Loading your application workspaces...")}
              </div>
            ) : filteredApplications.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center">
                <Compass className="h-8 w-8 text-zinc-400 mx-auto" />
                <p className="mt-2 text-sm font-semibold text-zinc-900">
                  {t("app.empty_tracker_title", "No application workspaces in this view yet")}
                </p>
                <p className="mt-1 text-xs text-zinc-500">
                  {t(
                    "app.empty_tracker_desc",
                    "Search any university above to generate a dedicated workspace with dynamic checklists, reusable questions, essays, and official portal access."
                  )}
                </p>
              </div>
            ) : (
              filteredApplications.map((app) => {
                const badge = STATUS_BADGE_STYLE[app.status] || STATUS_BADGE_STYLE.not_started;
                const currentStepIndex = LIFECYCLE_STEP_KEYS.findIndex((k) => k === app.status);
                const deadlines = app.deadlines || [];
                const history = app.status_history || [];
                const evidence = app.submission_evidence || [];
                const instName =
                  app.institution?.official_name || t("dash.institution_fallback", "Institution");

                return (
                  <div
                    key={app.id}
                    data-testid={`application-card-${app.id}`}
                    className={`rounded-2xl border bg-white p-6 shadow-xs space-y-5 ${
                      activeAppId === app.id ? "border-indigo-300 ring-1 ring-indigo-500/20" : "border-zinc-200"
                    }`}
                  >
                    {/* Card Header */}
                    <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4 border-b border-zinc-100 pb-4">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-bold uppercase ${
                              app.applicant_type === "transfer"
                                ? "bg-sky-50 text-sky-800 border border-sky-200"
                                : app.applicant_type === "graduate"
                                  ? "bg-violet-50 text-violet-800 border border-violet-200"
                                  : "bg-indigo-50 text-indigo-800 border border-indigo-200"
                            }`}
                          >
                            {app.applicant_type === "transfer" ? (
                              <ArrowRightLeft className="h-3 w-3" />
                            ) : (
                              <GraduationCap className="h-3 w-3" />
                            )}
                            {app.applicant_type === "transfer"
                              ? t("common.transfer", "Transfer")
                              : app.applicant_type === "graduate"
                                ? t("common.graduate", "Graduate")
                                : t("common.first_year", "First-Year")}
                          </span>

                          <span
                            className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${badge.bg} ${badge.text} ${badge.border}`}
                          >
                            {t(`app.status.${app.status}`, app.status)}
                          </span>

                          <span className="text-[11px] font-semibold text-zinc-500">
                            {t("app.readiness_label", "Readiness")}:{" "}
                            <strong className="text-zinc-900">{app.readiness_pct}%</strong>
                          </span>
                        </div>

                        <h2 className="mt-2 text-lg font-extrabold text-zinc-900 flex items-center gap-2">
                          <span>{countryCodeToFlag(app.institution?.country_code)}</span>
                          <span>{instName}</span>
                        </h2>
                        <p className="text-xs text-zinc-600 mt-0.5">
                          {t("dash.intended_major", "Intended Major")}:{" "}
                          <strong className="text-zinc-800">
                            {app.intended_major || t("common.undeclared", "Undeclared")}
                          </strong>{" "}
                          • {t("dash.target_term", "Target Term")}:{" "}
                          <strong className="text-zinc-800">{localizeTerm(app.intended_term)}</strong> •{" "}
                          {t("app.country_label", "Country")}:{" "}
                          <span dir="ltr">{app.institution?.country_code || "—"}</span>
                        </p>
                      </div>

                      {/* Workspace Deep-Action Buttons */}
                      <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                        <Link
                          href={`/applications/${app.id}/builder`}
                          data-testid={`open-native-builder-${app.id}`}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-bold text-white shadow-2xs hover:bg-indigo-700"
                        >
                          <Send className="h-3 w-3" />
                          <span>{t("builder.open_btn", "Open Native Application Builder")}</span>
                        </Link>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveAppId(app.id);
                            setActiveTab("questions");
                          }}
                          className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-zinc-800 hover:bg-zinc-50"
                        >
                          {t("app.tab_questions", "Questions")}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveAppId(app.id);
                            setEssayAppId(app.id);
                            setActiveTab("essays");
                          }}
                          className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-zinc-800 hover:bg-zinc-50"
                        >
                          {t("dash.link_essays", "Essays")}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setActiveAppId(app.id);
                            setActiveTab("review");
                          }}
                          className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-[11px] font-bold text-indigo-800 hover:bg-indigo-100"
                        >
                          {t("app.tab_review", "Readiness Review")}
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            const updated = await refreshApplicationChecklist(app.id);
                            if (updated) updateOneApplication(updated);
                          }}
                          className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-zinc-700 hover:bg-zinc-50"
                        >
                          {t("app.sync_checklist", "Sync Checklist")}
                        </button>
                        <Link
                          href={`/universities/${app.institution_id}`}
                          className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
                        >
                          {t("dash.link_univ_profile", "University Profile")}
                        </Link>
                        <button
                          type="button"
                          aria-label={`${t("app.remove_workspace", "Remove workspace")} ${instName}`}
                          onClick={async () => {
                            await deleteApplicationWorkspace(app.id);
                            setApplications((prev) => prev.filter((item) => item.id !== app.id));
                          }}
                          className="rounded-lg border border-zinc-200 bg-white p-1.5 text-zinc-500 hover:text-red-700 hover:border-red-200"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* 12-State Honest Lifecycle Stepper */}
                    <div>
                      <div className="text-[11px] font-bold uppercase tracking-wider text-zinc-500 mb-2">
                        {t("app.lifecycle_heading", "Application Lifecycle")}
                      </div>
                      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-1.5">
                        {LIFECYCLE_STEP_KEYS.map((stepKey, idx) => {
                          const isCurrent = stepKey === app.status;
                          const isDone = currentStepIndex >= idx && currentStepIndex !== -1;
                          return (
                            <div
                              key={stepKey}
                              className={`rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold flex items-center gap-1.5 ${
                                isCurrent
                                  ? "border-zinc-900 bg-zinc-900 text-white"
                                  : isDone
                                    ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                                    : "border-zinc-200 bg-zinc-50 text-zinc-500"
                              }`}
                            >
                              <span className="h-4 w-4 rounded-full bg-black/10 flex items-center justify-center text-[10px] shrink-0">
                                {idx + 1}
                              </span>
                              <span className="truncate">{t(`app.status.${stepKey}`, stepKey)}</span>
                            </div>
                          );
                        })}
                      </div>
                    </div>

                    {/* Deadlines Summary (Honest: Verified or Not Verified) */}
                    <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5">
                      <div className="text-[11px] font-bold uppercase tracking-wider text-zinc-500 mb-2 flex items-center justify-between">
                        <span className="flex items-center gap-1.5">
                          <Calendar className="h-3.5 w-3.5" />
                          {t("app.deadlines_heading", "Application Deadlines")}
                        </span>
                        <button
                          type="button"
                          onClick={() => setActiveTab("deadlines")}
                          className="text-[11px] font-bold text-indigo-700 hover:underline normal-case"
                        >
                          {t("app.open_calendar_link", "Open Full Calendar →")}
                        </button>
                      </div>
                      {deadlines.length > 0 ? (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                          {deadlines.map((dl) => (
                            <div
                              key={dl.id}
                              className="flex items-center justify-between gap-2 rounded-lg border border-zinc-200 bg-white px-3 py-2 text-xs"
                            >
                              <div>
                                <div className="font-semibold text-zinc-900">
                                  {localizeTerm(dl.intake_term)} —{" "}
                                  {t(`dl.type.${dl.deadline_type}`, dl.deadline_type.replace(/_/g, " "))}
                                </div>
                                <div className="text-[11px] text-zinc-500">
                                  <span dir="ltr">
                                    {dl.deadline_date || t("common.not_verified", "Not verified")}
                                  </span>{" "}
                                  • {t("app.source_label", "Source")}: {dl.source_name}
                                </div>
                              </div>
                              <span
                                dir="ltr"
                                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold shrink-0 ${
                                  dl.is_passed
                                    ? "bg-zinc-100 text-zinc-600"
                                    : dl.is_urgent
                                      ? "bg-red-50 text-red-700 border border-red-200"
                                      : "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                }`}
                              >
                                {dl.days_remaining === null || dl.days_remaining === undefined
                                  ? t("common.not_verified", "Not verified")
                                  : dl.is_passed
                                    ? t("app.passed_ago", "Passed ({days}d ago)").replace(
                                        "{days}",
                                        String(Math.abs(dl.days_remaining))
                                      )
                                    : t("dash.deadline_days_left", "{days}d left").replace(
                                        "{days}",
                                        String(dl.days_remaining)
                                      )}
                              </span>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="text-xs text-zinc-600">
                          {t("dash.deadline_field", "Application deadline")}:{" "}
                          <strong>{t("common.not_verified", "Not verified")}</strong> —{" "}
                          {t(
                            "app.deadline_not_verified_hint",
                            "Consult the official admissions website for current intake dates."
                          )}
                        </p>
                      )}
                    </div>

                    {/* Stage 12 Official Portal Card + External Handoff Status Controls */}
                    <div className="space-y-3">
                      <OfficialPortalCard
                        institutionId={app.institution_id}
                        institutionName={instName}
                        defaultPathway={
                          app.applicant_type === "transfer"
                            ? "transfer"
                            : app.applicant_type === "graduate"
                              ? "graduate"
                              : "first_year"
                        }
                        compact
                        onLaunchRecorded={(route, targetUrl, ack) =>
                          handlePortalLaunchFromCard(app, route, targetUrl, ack)
                        }
                      />

                      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-zinc-50 px-4 py-2.5 text-xs">
                        <div className="text-zinc-600">
                          {app.redirected_at
                            ? t(
                                "app.last_redirect_note",
                                "Last external redirect recorded on {date} via {platform}. Clicking redirect does NOT mark your application submitted."
                              )
                                .replace("{date}", formatDateShort(app.redirected_at))
                                .replace("{platform}", app.external_platform_name || "Official Portal")
                            : t(
                                "app.handoff_status_prompt",
                                "Returned from the university portal? Update your application progress below:"
                              )}
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          {(app.status === "not_started" || app.status === "preparing") && (
                            <button
                              type="button"
                              onClick={async () => {
                                try {
                                  const res = await updateApplicationStatus(app.id, "ready_to_apply");
                                  updateOneApplication(res);
                                } catch (e) {
                                  setBanner({
                                    type: "error",
                                    text: e instanceof Error ? e.message : "Failed to update status",
                                  });
                                }
                              }}
                              className="rounded-lg border border-indigo-200 bg-white px-3 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-50"
                            >
                              {t("app.mark_ready", "Mark Ready to Apply")}
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() =>
                              setSubmissionFormOpen((prev) => ({ ...prev, [app.id]: !prev[app.id] }))
                            }
                            className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
                          >
                            <FileCheck2 className="h-3.5 w-3.5" />
                            {t("applications.report_submitted", "I Submitted Externally")}
                          </button>
                        </div>
                      </div>
                    </div>

                    {/* External Submission Self-Report Drawer */}
                    {submissionFormOpen[app.id] && (
                      <div className="rounded-xl border border-violet-200 bg-violet-50/50 p-4 space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <h3 className="text-xs font-extrabold uppercase tracking-wider text-violet-950">
                            {t(
                              "app.report_drawer_title",
                              "Report External Submission & Record Confirmation Reference"
                            )}
                          </h3>
                          <span className="text-[11px] font-semibold text-violet-800">
                            {t("app.report_drawer_sub", "Moves status to student_reported_submitted")}
                          </span>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                          <div>
                            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                              {t("app.conf_number", "External Confirmation Number (optional)")}
                            </label>
                            <input
                              type="text"
                              dir="ltr"
                              value={confNumByApp[app.id] ?? app.external_confirmation_number ?? ""}
                              onChange={(e) =>
                                setConfNumByApp((prev) => ({ ...prev, [app.id]: e.target.value }))
                              }
                              placeholder="e.g. CA-2027-849210"
                              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                            />
                          </div>

                          <div>
                            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                              {t("app.platform_used", "Platform / Portal Used")}
                            </label>
                            <input
                              type="text"
                              value={submittedViaByApp[app.id] ?? app.external_platform_name ?? ""}
                              onChange={(e) =>
                                setSubmittedViaByApp((prev) => ({ ...prev, [app.id]: e.target.value }))
                              }
                              placeholder="Campus France, OUAC, UCAS, University Portal..."
                              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                            />
                          </div>

                          <div>
                            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                              {t("app.notes_label", "Submission Notes")}
                            </label>
                            <input
                              type="text"
                              value={subNoteByApp[app.id] || ""}
                              onChange={(e) =>
                                setSubNoteByApp((prev) => ({ ...prev, [app.id]: e.target.value }))
                              }
                              placeholder={t(
                                "app.notes_placeholder",
                                "Submission date, portal reference, or fee waiver note"
                              )}
                              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                            />
                          </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          <div>
                            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                              {t("app.proof_type", "Optional Proof Category")}
                            </label>
                            <select
                              value={evidenceTypeByApp[app.id] || "portal_screenshot"}
                              onChange={(e) =>
                                setEvidenceTypeByApp((prev) => ({ ...prev, [app.id]: e.target.value }))
                              }
                              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                            >
                              <option value="portal_screenshot">
                                {t("app.proof_screenshot", "Portal Confirmation Screenshot")}
                              </option>
                              <option value="confirmation_email">
                                {t("app.proof_email", "Confirmation Email / Receipt")}
                              </option>
                              <option value="pdf_receipt">
                                {t("app.proof_pdf", "Downloaded Application PDF Receipt")}
                              </option>
                            </select>
                          </div>

                          <div>
                            <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                              {t("app.upload_proof_label", "Optional Confirmation File (when Vault uploads active)")}
                            </label>
                            <label className="flex items-center gap-2 rounded-lg border border-dashed border-violet-300 bg-white px-3 py-2 text-xs text-zinc-700 cursor-pointer hover:bg-violet-50/40">
                              <UploadCloud className="h-4 w-4 text-violet-700 shrink-0" />
                              <span className="truncate">
                                {evidenceFileByApp[app.id]?.name ||
                                  t("app.choose_proof_file", "Choose confirmation screenshot or PDF (optional)...")}
                              </span>
                              <input
                                type="file"
                                className="hidden"
                                onChange={(e) =>
                                  setEvidenceFileByApp((prev) => ({
                                    ...prev,
                                    [app.id]: e.target.files?.[0] || null,
                                  }))
                                }
                              />
                            </label>
                          </div>
                        </div>

                        <div className="flex items-center justify-end gap-2">
                          <button
                            type="button"
                            onClick={() => setSubmissionFormOpen((prev) => ({ ...prev, [app.id]: false }))}
                            className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold text-zinc-700"
                          >
                            {t("common.cancel", "Cancel")}
                          </button>
                          <button
                            type="button"
                            disabled={Boolean(actionBusy[app.id])}
                            onClick={() => handleReportSubmissionAndEvidence(app)}
                            className="rounded-lg bg-violet-700 px-4 py-1.5 text-xs font-bold text-white hover:bg-violet-800 disabled:opacity-50"
                          >
                            {actionBusy[app.id]
                              ? t("common.saving", "Saving...")
                              : t("app.submit_self_report", "Save Self-Reported Submission")}
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Submitted Evidence List */}
                    {evidence.length > 0 && (
                      <div className="rounded-xl border border-zinc-200 bg-white p-3.5 space-y-2">
                        <div className="text-[11px] font-bold uppercase tracking-wider text-zinc-500">
                          {t("app.evidence_heading", "Recorded Confirmation Evidence")} ({evidence.length})
                        </div>
                        {evidence.map((ev) => (
                          <div
                            key={ev.id}
                            className="rounded-lg border border-zinc-200/80 bg-zinc-50 px-3 py-2 text-xs flex items-center justify-between gap-2"
                          >
                            <div>
                              <span className="font-semibold text-zinc-900">
                                {ev.original_filename || ev.evidence_type.replace(/_/g, " ")}
                              </span>
                              {ev.external_confirmation_number && (
                                <span dir="ltr" className="ms-2 font-mono text-[11px] text-zinc-600">
                                  Ref: {ev.external_confirmation_number}
                                </span>
                              )}
                            </div>
                            <span className="rounded-full bg-amber-100 text-amber-800 px-2.5 py-0.5 text-[10px] font-bold uppercase">
                              {ev.review_status}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Stage 5 Dynamic Pathway & Country-Aware Requirements Checklist */}
                    <div>
                      <div className="text-[11px] font-bold uppercase tracking-wider text-zinc-500 mb-2">
                        {t("app.checklist_heading", "Dynamic University Requirements Checklist")} (
                        {app.requirements_status.length})
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                        {app.requirements_status.map((req) => (
                          <div
                            key={req.id}
                            className="flex items-center justify-between gap-2 rounded-lg border border-zinc-200/80 bg-zinc-50/70 px-3 py-2 text-xs"
                          >
                            <div className="min-w-0">
                              <div className="font-semibold text-zinc-900 truncate">{req.title}</div>
                              <div className="text-[11px] text-zinc-500 flex flex-wrap items-center gap-1.5">
                                <span>{t(`req.imp.${req.importance}`, req.importance)}</span>
                                <span>•</span>
                                <span>{t(`req.cat.${req.category}`, req.category)}</span>
                                {req.verification_status && (
                                  <>
                                    <span>•</span>
                                    <span className="font-mono text-[10px] uppercase text-indigo-700">
                                      {req.verification_status}
                                    </span>
                                  </>
                                )}
                              </div>
                            </div>
                            <select
                              aria-label={t("app.status_aria", "Status for {title}").replace("{title}", req.title)}
                              value={
                                req.status === "completed" || req.status === "in_progress" ? req.status : "pending"
                              }
                              onChange={async (e) => {
                                const val = e.target.value as "pending" | "in_progress" | "completed";
                                try {
                                  const updated = await updateRequirementItemStatus(app.id, req.id, val);
                                  updateOneApplication(updated);
                                } catch (err) {
                                  setBanner({
                                    type: "error",
                                    text: err instanceof Error ? err.message : "Failed to update requirement",
                                  });
                                }
                              }}
                              className="rounded-md border border-zinc-300 bg-white px-2 py-1 text-[11px] font-semibold text-zinc-800 shrink-0"
                            >
                              <option value="pending">{t("app.req_pending", "Pending")}</option>
                              <option value="in_progress">{t("app.req_in_progress", "In Progress")}</option>
                              <option value="completed">{t("app.req_completed", "Completed")}</option>
                            </select>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Status Audit History */}
                    <div className="border-t border-zinc-100 pt-3">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedHistory((prev) => ({ ...prev, [app.id]: !prev[app.id] }))
                        }
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-700 hover:text-zinc-900"
                      >
                        <History className="h-3.5 w-3.5" />
                        {expandedHistory[app.id]
                          ? t("app.hide_history", "Hide Status Audit History")
                          : t("app.view_history", "View Status Audit History")}{" "}
                        ({history.length})
                      </button>

                      {expandedHistory[app.id] && (
                        <div className="mt-2.5 space-y-1.5">
                          {history.map((h) => (
                            <div
                              key={h.id}
                              className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 rounded-lg bg-zinc-50 border border-zinc-200/70 px-3 py-1.5 text-[11px] text-zinc-700"
                            >
                              <div>
                                <span className="font-mono font-bold text-zinc-900">
                                  {h.from_status || "new"} → {h.to_status}
                                </span>{" "}
                                <span className="text-zinc-500">({h.actor_role})</span>
                                {h.reason && <span className="ms-2 text-zinc-700">{h.reason}</span>}
                              </div>
                              <span dir="ltr" className="text-zinc-500 font-mono shrink-0">
                                {formatDateShort(h.changed_at)}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}

        {/* =================================================================== */}
        {/* TAB 2: APPLICATION QUESTIONS (STAGE 6 — REUSABLE + SCHOOL-SPECIFIC) */}
        {/* =================================================================== */}
        {activeTab === "questions" && (
          <div className="mt-6 space-y-5">
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-extrabold text-zinc-900">
                  {t("q.heading", "Reusable & University-Specific Application Questions")}
                </h2>
                <p className="text-xs text-zinc-600 mt-0.5">
                  {t(
                    "q.subheading",
                    "Save shared answers once to reuse across universities, or customize responses per university when prompts differ."
                  )}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <label className="text-xs font-bold text-zinc-600">
                  {t("q.active_app_label", "Application Context:")}
                </label>
                <select
                  value={activeAppId}
                  onChange={(e) => setActiveAppId(e.target.value)}
                  className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs font-semibold text-zinc-900"
                >
                  <option value="">{t("q.shared_only_option", "Shared Universal Questions Only")}</option>
                  {applications.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.institution?.official_name || a.institution_id} ({a.applicant_type})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {loadingQuestions ? (
              <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500">
                {t("dash.loading", "Loading questions...")}
              </div>
            ) : (
              <div className="space-y-4">
                {questions.map((q) => {
                  const localizedPrompt = q.prompt_translations?.[language.tag] || q.prompt_text;
                  const draft = questionDrafts[q.prompt_id] ?? "";
                  const wc = countWordsClient(draft);
                  return (
                    <div
                      key={q.prompt_id}
                      className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                              q.scope === "institution_specific"
                                ? "bg-violet-50 text-violet-800 border border-violet-200"
                                : "bg-indigo-50 text-indigo-800 border border-indigo-200"
                            }`}
                          >
                            {q.scope === "institution_specific"
                              ? `${q.institution_name || "University"} — ${t("q.badge_specific", "University-Specific")}`
                              : t("q.badge_shared", "Shared Reusable Question")}
                          </span>
                          <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-zinc-600">
                            {q.category}
                          </span>
                          {q.is_reused_from_shared && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[10px] font-bold text-emerald-800">
                              <CheckCircle2 className="h-3 w-3" />
                              {t("q.reused_badge", "Reused from shared response")}
                            </span>
                          )}
                          {q.has_application_override && q.scope === "shared" && (
                            <span className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
                              {t("q.override_badge", "Customized for this university")}
                            </span>
                          )}
                        </div>
                        {q.word_limit && (
                          <span
                            className={`text-[11px] font-mono font-semibold ${
                              wc > q.word_limit ? "text-red-600" : "text-zinc-500"
                            }`}
                          >
                            {wc} / {q.word_limit} {t("essay.words_unit", "words")}
                          </span>
                        )}
                      </div>

                      <p className="text-sm font-bold text-zinc-900">{localizedPrompt}</p>

                      {q.input_type === "yes_no" ? (
                        <div className="flex items-center gap-3">
                          {["Yes", "No"].map((opt) => (
                            <label
                              key={opt}
                              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-bold cursor-pointer ${
                                draft === opt
                                  ? "border-indigo-600 bg-indigo-50 text-indigo-900"
                                  : "border-zinc-200 bg-white text-zinc-700"
                              }`}
                            >
                              <input
                                type="radio"
                                name={`q-${q.prompt_id}`}
                                checked={draft === opt}
                                onChange={() =>
                                  setQuestionDrafts((prev) => ({ ...prev, [q.prompt_id]: opt }))
                                }
                              />
                              <span>{opt === "Yes" ? t("common.yes", "Yes") : t("common.no", "No")}</span>
                            </label>
                          ))}
                        </div>
                      ) : q.input_type === "multiple_choice" && q.options_json?.length > 0 ? (
                        <select
                          value={draft}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({ ...prev, [q.prompt_id]: e.target.value }))
                          }
                          className="w-full sm:w-96 rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                        >
                          <option value="">{t("common.select_option", "Select an option...")}</option>
                          {q.options_json.map((opt) => (
                            <option key={opt} value={opt}>
                              {opt}
                            </option>
                          ))}
                        </select>
                      ) : q.input_type === "date" ? (
                        <input
                          type="date"
                          value={draft}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({ ...prev, [q.prompt_id]: e.target.value }))
                          }
                          className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                        />
                      ) : (
                        <textarea
                          rows={q.input_type === "long_essay" ? 5 : 3}
                          value={draft}
                          onChange={(e) =>
                            setQuestionDrafts((prev) => ({ ...prev, [q.prompt_id]: e.target.value }))
                          }
                          className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2.5 text-xs leading-relaxed"
                        />
                      )}

                      <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
                        {q.scope === "shared" && (
                          <button
                            type="button"
                            disabled={savingQuestionKey === q.prompt_id}
                            onClick={() => handleSaveQuestion(q, true)}
                            className="rounded-xl bg-zinc-900 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
                          >
                            {t("q.btn_save_shared", "Save & Reuse Across Applications")}
                          </button>
                        )}
                        {activeAppId && (
                          <button
                            type="button"
                            disabled={savingQuestionKey === q.prompt_id}
                            onClick={() => handleSaveQuestion(q, false)}
                            className={`rounded-xl px-3.5 py-1.5 text-xs font-bold disabled:opacity-50 ${
                              q.scope === "institution_specific"
                                ? "bg-indigo-600 text-white hover:bg-indigo-700"
                                : "border border-zinc-300 bg-white text-zinc-800 hover:bg-zinc-50"
                            }`}
                          >
                            {q.scope === "institution_specific"
                              ? t("q.btn_save_specific", "Save University Response")
                              : t("q.btn_save_override", "Save Only for Selected University")}
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* =================================================================== */}
        {/* TAB 3: ESSAY WORKSPACE (STAGE 7)                                    */}
        {/* =================================================================== */}
        {activeTab === "essays" && (
          <div className="mt-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Left Sidebar: Draft List */}
            <div className="lg:col-span-4 space-y-3">
              <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-xs space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-extrabold text-zinc-900">
                    {t("essay.list_heading", "Your Essay Drafts")} ({essays.length})
                  </h2>
                  <button
                    type="button"
                    onClick={handleNewEssayBlank}
                    className="inline-flex items-center gap-1 rounded-lg bg-zinc-900 px-2.5 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {t("essay.new_btn", "New Draft")}
                  </button>
                </div>

                {essays.length === 0 ? (
                  <p className="text-xs text-zinc-500 py-4 text-center">
                    {t(
                      "essay.empty_list",
                      "No essay drafts yet. Create a personal statement or university-specific supplement on the right."
                    )}
                  </p>
                ) : (
                  <div className="space-y-2">
                    {essays.map((es) => (
                      <div
                        key={es.id}
                        onClick={() => hydrateEssayEditor(es)}
                        className={`rounded-xl border p-3 cursor-pointer transition-colors ${
                          selectedEssayId === es.id
                            ? "border-indigo-600 bg-indigo-50/50"
                            : "border-zinc-200 bg-zinc-50/60 hover:bg-zinc-100/70"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="font-bold text-xs text-zinc-900">{es.title}</div>
                          <span className="rounded-full bg-white border border-zinc-200 px-2 py-0.5 text-[10px] font-bold uppercase text-zinc-700">
                            {es.status}
                          </span>
                        </div>
                        <div className="mt-1 text-[11px] text-zinc-500">
                          {es.word_count} {t("essay.words_unit", "words")}
                          {es.word_limit ? ` / ${es.word_limit}` : ""} •{" "}
                          {es.institution_name || t("essay.reusable_all", "Shared across applications")}
                        </div>
                        {es.required_by_applications?.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {es.required_by_applications.slice(0, 3).map((ra) => (
                              <span
                                key={ra.application_id}
                                className="rounded bg-white border border-zinc-200 px-1.5 py-0.5 text-[10px] font-medium text-zinc-700"
                              >
                                {ra.institution_name}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Right Column: Essay Editor */}
            <form
              onSubmit={handleSaveEssay}
              className="lg:col-span-8 rounded-2xl border border-zinc-200 bg-white p-6 shadow-xs space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 pb-3">
                <div>
                  <h2 className="text-base font-extrabold text-zinc-900">
                    {selectedEssayId
                      ? t("essay.edit_heading", "Edit Essay Draft")
                      : t("essay.create_heading", "Create New Essay Draft")}
                  </h2>
                  <p className="text-xs text-zinc-500">
                    {t(
                      "essay.control_notice",
                      "You retain full control of your writing. UniGlobe never auto-submits AI-generated content."
                    )}
                  </p>
                </div>
                {selectedEssayId && (
                  <button
                    type="button"
                    onClick={async () => {
                      await deleteStudentEssay(selectedEssayId);
                      setEssays((prev) => prev.filter((item) => item.id !== selectedEssayId));
                      handleNewEssayBlank();
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-bold text-red-700"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    {t("common.delete", "Delete")}
                  </button>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="sm:col-span-2">
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("essay.title_label", "Draft Title")} *
                  </label>
                  <input
                    type="text"
                    required
                    value={essayTitle}
                    onChange={(e) => setEssayTitle(e.target.value)}
                    placeholder="Personal Statement — Academic Journey in Haiti"
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("essay.type_label", "Essay Type")}
                  </label>
                  <select
                    value={essayType}
                    onChange={(e) => setEssayType(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="personal_statement">Personal Statement / Projet motivé</option>
                    <option value="university_supplement">University-Specific Supplement</option>
                    <option value="transfer_statement">Transfer Statement</option>
                    <option value="scholarship_essay">Scholarship Essay</option>
                    <option value="research_statement">Graduate / Research Statement</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                <div className="sm:col-span-2">
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("essay.scope_label", "Target University (or Shared Reusable Draft)")}
                  </label>
                  <select
                    value={essayAppId}
                    onChange={(e) => setEssayAppId(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  >
                    <option value="">{t("essay.reusable_all", "Shared Across All Applications")}</option>
                    {applications.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.institution?.official_name || a.institution_id}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("essay.word_limit_label", "Word Limit")}
                  </label>
                  <input
                    type="number"
                    min="0"
                    value={essayWordLimit}
                    onChange={(e) => setEssayWordLimit(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                    {t("essay.char_limit_label", "Character Limit")}
                  </label>
                  <input
                    type="number"
                    min="0"
                    value={essayCharLimit}
                    onChange={(e) => setEssayCharLimit(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                  {t("essay.prompt_label", "Essay Prompt / Instructions")}
                </label>
                <input
                  type="text"
                  value={essayPrompt}
                  onChange={(e) => setEssayPrompt(e.target.value)}
                  placeholder="Optional prompt wording from the official university portal..."
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                />
              </div>

              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <label className="text-[11px] font-bold text-zinc-700">
                    {t("essay.body_label", "Essay Content")}
                  </label>
                  <div className="flex items-center gap-3 text-[11px] font-mono">
                    <span className={overWl ? "font-bold text-red-600" : "text-zinc-600"}>
                      {liveWords}
                      {parsedWl ? ` / ${parsedWl}` : ""} {t("essay.words_unit", "words")}
                    </span>
                    <span className={overCl ? "font-bold text-red-600" : "text-zinc-600"}>
                      {liveChars}
                      {parsedCl ? ` / ${parsedCl}` : ""} {t("essay.chars_unit", "chars")}
                    </span>
                  </div>
                </div>
                <textarea
                  rows={11}
                  value={essayBody}
                  onChange={(e) => setEssayBody(e.target.value)}
                  placeholder={t("essay.body_placeholder", "Write and refine your draft here...")}
                  className="w-full rounded-xl border border-zinc-300 bg-white p-3.5 text-sm leading-relaxed"
                />
                {(overWl || overCl) && (
                  <p className="mt-1 text-xs font-semibold text-red-600">
                    {t("essay.over_limit_warning", "Draft currently exceeds the configured word or character limit.")}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-zinc-100">
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={essayStatus}
                    onChange={(e) => setEssayStatus(e.target.value)}
                    className="rounded-xl border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold"
                  >
                    <option value="draft">{t("essay.status_draft", "Draft")}</option>
                    <option value="in_review">{t("essay.status_review", "In Review")}</option>
                    <option value="final">{t("essay.status_final", "Final Ready")}</option>
                  </select>

                  {selectedEssayId && (
                    <>
                      <button
                        type="button"
                        onClick={() => handleDuplicateEssay()}
                        className="inline-flex items-center gap-1 rounded-xl border border-zinc-300 bg-white px-3 py-1.5 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
                      >
                        <Copy className="h-3.5 w-3.5" />
                        {t("essay.duplicate_btn", "Duplicate Draft")}
                      </button>
                      {applications.length > 0 && (
                        <div className="flex items-center gap-1.5">
                          <select
                            value={dupTargetAppId}
                            onChange={(e) => setDupTargetAppId(e.target.value)}
                            className="rounded-xl border border-zinc-300 bg-white px-2.5 py-1.5 text-xs"
                          >
                            <option value="">
                              {t("essay.fork_for_school", "Create version for university...")}
                            </option>
                            {applications.map((a) => (
                              <option key={a.id} value={a.id}>
                                {a.institution?.official_name || a.institution_id}
                              </option>
                            ))}
                          </select>
                          {dupTargetAppId && (
                            <button
                              type="button"
                              onClick={() => handleDuplicateEssay(dupTargetAppId)}
                              className="rounded-xl border border-indigo-300 bg-indigo-50 px-2.5 py-1.5 text-xs font-bold text-indigo-800"
                            >
                              {t("essay.create_version_btn", "Create Version")}
                            </button>
                          )}
                        </div>
                      )}
                    </>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={savingEssay || !essayTitle.trim()}
                  className="rounded-xl bg-zinc-900 px-5 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
                >
                  {savingEssay ? t("common.saving", "Saving...") : t("essay.save_btn", "Save Essay Draft")}
                </button>
              </div>
            </form>
          </div>
        )}

        {/* =================================================================== */}
        {/* TAB 4: RECOMMENDATIONS (STAGE 8 — HONEST TRACKING)                  */}
        {/* =================================================================== */}
        {activeTab === "recommendations" && (
          <div className="mt-6 space-y-6">
            {/* Mandatory Honest Email Disclosure */}
            <div className="rounded-2xl border border-amber-200 bg-amber-50/80 p-4 text-xs text-amber-950 flex items-start gap-3">
              <ShieldAlert className="h-5 w-5 text-amber-700 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">
                  {recEmailConfigured
                    ? t("rec.email_active_title", "Transactional Recommendation Email Active")
                    : t("rec.honest_tracking_title", "Local Recommendation Tracking Mode (No Automated Emails Sent)")}
                </p>
                <p className="mt-0.5 text-amber-900 leading-relaxed">
                  {recDeliveryNotice ||
                    t(
                      "rec.honest_tracking_body",
                      "UniGlobe does not pretend to email your teachers or receive confidential letters directly unless an institutional or transactional email integration is active. Record your recommenders here and enter their official contact details in each university's application portal."
                    )}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Add Recommender Form */}
              <form
                onSubmit={handleAddRecommender}
                className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-3"
              >
                <h2 className="text-sm font-extrabold text-zinc-900">
                  {t("rec.add_heading", "1. Add Teacher, Counselor, or Recommender")}
                </h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("rec.type_label", "Role")}
                    </label>
                    <select
                      value={recType}
                      onChange={(e) => setRecType(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="teacher">{t("rec.type_teacher", "Teacher / Professor")}</option>
                      <option value="counselor">{t("rec.type_counselor", "School Counselor / Principal")}</option>
                      <option value="employer">{t("rec.type_employer", "Employer / Supervisor")}</option>
                      <option value="mentor">{t("rec.type_mentor", "Research / Community Mentor")}</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("rec.name_label", "Full Name")} *
                    </label>
                    <input
                      type="text"
                      required
                      value={recName}
                      onChange={(e) => setRecName(e.target.value)}
                      placeholder="Prof. Jean-Baptiste Pierre"
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("rec.subject_label", "Title / Subject Taught")}
                    </label>
                    <input
                      type="text"
                      value={recSubject}
                      onChange={(e) => setRecSubject(e.target.value)}
                      placeholder="Mathematics Teacher, Academic Dean..."
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("rec.org_label", "School / Institution")}
                    </label>
                    <input
                      type="text"
                      value={recOrg}
                      onChange={(e) => setRecOrg(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("auth.email", "Official Email Address")}
                    </label>
                    <input
                      type="email"
                      value={recEmail}
                      onChange={(e) => setRecEmail(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    className="rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
                  >
                    + {t("rec.save_recommender_btn", "Save Recommender")}
                  </button>
                </div>

                {recommenders.length > 0 && (
                  <div className="pt-3 border-t border-zinc-100 space-y-2">
                    {recommenders.map((r) => (
                      <div
                        key={r.id}
                        className="flex items-center justify-between rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs"
                      >
                        <div>
                          <div className="font-bold text-zinc-900">
                            {r.full_name} ({r.recommender_type})
                          </div>
                          <div className="text-[11px] text-zinc-500">
                            {[r.title_or_subject, r.institution_or_organization, r.email].filter(Boolean).join(" • ")}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={async () => {
                            await deleteRecommender(r.id);
                            await loadRecommendations();
                          }}
                          className="text-zinc-400 hover:text-red-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </form>

              {/* Assign Recommender to University Application */}
              <form
                onSubmit={handleAssignRecommender}
                className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-3"
              >
                <h2 className="text-sm font-extrabold text-zinc-900">
                  {t("rec.assign_heading", "2. Assign Recommender to University Application")}
                </h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("rec.select_recommender", "Recommender")}
                    </label>
                    <select
                      value={assignRecId}
                      onChange={(e) => setAssignRecId(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="">{t("common.select_option", "Select...")}</option>
                      {recommenders.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.full_name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("app.target_institution", "University Application")}
                    </label>
                    <select
                      value={assignAppId}
                      onChange={(e) => setAssignAppId(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="">{t("common.select_option", "Select...")}</option>
                      {applications.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.institution?.official_name || a.institution_id}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("rec.requirement_role", "Requirement Category")}
                    </label>
                    <input
                      type="text"
                      value={assignRole}
                      onChange={(e) => setAssignRole(e.target.value)}
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-zinc-700 mb-1">
                      {t("rec.instructions_label", "Portal Submission Instructions")}
                    </label>
                    <input
                      type="text"
                      value={assignInstructions}
                      onChange={(e) => setAssignInstructions(e.target.value)}
                      placeholder="Enter referee email in UCAS / Common App..."
                      className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                    />
                  </div>
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={!assignRecId || !assignAppId}
                    className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {t("rec.assign_btn", "Link to Application")}
                  </button>
                </div>

                <div className="pt-3 border-t border-zinc-100 space-y-2">
                  {appRecs.length === 0 ? (
                    <p className="text-xs text-zinc-500">
                      {t("rec.empty_links", "No recommenders linked to specific university applications yet.")}
                    </p>
                  ) : (
                    appRecs.map((ar) => (
                      <div
                        key={ar.id}
                        className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs"
                      >
                        <div>
                          <div className="font-bold text-zinc-900">
                            {ar.recommender_name} → {ar.institution_name}
                          </div>
                          <div className="text-[11px] text-zinc-500">
                            {ar.requirement_role}
                            {ar.submission_instructions ? ` • ${ar.submission_instructions}` : ""}
                          </div>
                        </div>
                        <select
                          value={ar.status}
                          onChange={async (e) => {
                            const updated = await updateApplicationRecommendation(ar.id, {
                              status: e.target.value,
                            });
                            setAppRecs((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
                          }}
                          className="rounded-lg border border-zinc-300 bg-white px-2 py-1 text-[11px] font-semibold"
                        >
                          <option value="planned">{t("rec.status_planned", "Planned")}</option>
                          <option value="requested_manually">{t("rec.status_requested", "Asked Recommender")}</option>
                          <option value="submitted_to_portal">{t("rec.status_portal", "Entered in Official Portal")}</option>
                          <option value="confirmed">{t("rec.status_confirmed", "Confirmed Received")}</option>
                        </select>
                      </div>
                    ))
                  )}
                </div>
              </form>
            </div>
          </div>
        )}

        {/* =================================================================== */}
        {/* TAB 5: DEADLINES CALENDAR & LIST (STAGE 10)                         */}
        {/* =================================================================== */}
        {activeTab === "deadlines" && (
          <div className="mt-6 space-y-5">
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-extrabold text-zinc-900">
                  {t("dl.heading", "Centralized Application & Scholarship Deadlines")}
                </h2>
                <p className="text-xs text-zinc-600 mt-0.5">
                  {t(
                    "dl.subheading",
                    "Never fabricates dates: unknown deadlines are explicitly shown as 'Not verified' until confirmed from an official source."
                  )}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="inline-flex rounded-xl border border-zinc-200 bg-zinc-100 p-1 text-xs font-bold">
                  <button
                    type="button"
                    onClick={() => setDeadlineViewMode("list")}
                    className={`rounded-lg px-3 py-1.5 ${
                      deadlineViewMode === "list" ? "bg-white text-zinc-900 shadow-xs" : "text-zinc-600"
                    }`}
                  >
                    {t("dl.view_list", "List View")}
                  </button>
                  <button
                    type="button"
                    onClick={() => setDeadlineViewMode("calendar")}
                    className={`rounded-lg px-3 py-1.5 ${
                      deadlineViewMode === "calendar" ? "bg-white text-zinc-900 shadow-xs" : "text-zinc-600"
                    }`}
                  >
                    {t("dl.view_calendar", "Calendar View")}
                  </button>
                </div>

                <select
                  value={deadlineBucketFilter}
                  onChange={(e) => setDeadlineBucketFilter(e.target.value)}
                  className="rounded-xl border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold"
                >
                  <option value="all">{t("dl.filter_all", "All Statuses")}</option>
                  <option value="urgent">{t("dl.filter_urgent", "Urgent (≤14 days)")}</option>
                  <option value="upcoming">{t("dl.filter_upcoming", "Upcoming")}</option>
                  <option value="overdue">{t("dl.filter_overdue", "Overdue / Passed")}</option>
                  <option value="rolling">{t("dl.filter_rolling", "Rolling")}</option>
                  <option value="not_verified">{t("common.not_verified", "Not verified")}</option>
                </select>
              </div>
            </div>

            {deadlineViewMode === "list" ? (
              filteredDeadlines.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center text-xs text-zinc-500">
                  {t(
                    "dl.empty_events",
                    "Add universities to your application workspace or shortlist to populate your centralized deadline calendar."
                  )}
                </div>
              ) : (
                <div className="space-y-2.5">
                  {filteredDeadlines.map((ev) => (
                    <div
                      key={ev.id}
                      className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                    >
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-extrabold text-zinc-900">
                            {countryCodeToFlag(ev.country_code)} {ev.institution_name}
                          </span>
                          <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-[10px] font-bold uppercase text-zinc-600">
                            {ev.source_kind}
                          </span>
                        </div>
                        <p className="text-xs font-semibold text-zinc-700 mt-0.5">{ev.title}</p>
                        <p className="text-[11px] text-zinc-500 mt-0.5">
                          {ev.timezone ? `TZ: ${ev.timezone} • ` : ""}
                          {ev.source_name ? `${t("app.source_label", "Source")}: ${ev.source_name}` : ""}
                        </p>
                      </div>

                      <div className="flex items-center gap-2.5 shrink-0">
                        <span dir="ltr" className="text-xs font-mono font-bold text-zinc-900">
                          {ev.deadline_date || t("common.not_verified", "Not verified")}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                            ev.status_bucket === "urgent"
                              ? "bg-red-50 text-red-700 border border-red-200"
                              : ev.status_bucket === "upcoming"
                                ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                                : ev.status_bucket === "overdue"
                                  ? "bg-zinc-100 text-zinc-600"
                                  : "bg-amber-50 text-amber-800 border border-amber-200"
                          }`}
                        >
                          {ev.status_bucket === "not_verified"
                            ? t("common.not_verified", "Not verified")
                            : ev.days_remaining !== null && ev.days_remaining !== undefined
                              ? `${ev.days_remaining}d`
                              : ev.status_bucket}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )
            ) : (
              /* Monthly Calendar Grid View */
              <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs space-y-4">
                <div className="flex items-center justify-between">
                  <button
                    type="button"
                    onClick={() =>
                      setCalendarMonth((prev) => new Date(prev.getFullYear(), prev.getMonth() - 1, 1))
                    }
                    className="rounded-lg border border-zinc-200 p-1.5 hover:bg-zinc-50"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </button>
                  <div className="text-sm font-extrabold text-zinc-900">
                    {calendarMonth.toLocaleDateString(language.tag, { month: "long", year: "numeric" })}
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      setCalendarMonth((prev) => new Date(prev.getFullYear(), prev.getMonth() + 1, 1))
                    }
                    className="rounded-lg border border-zinc-200 p-1.5 hover:bg-zinc-50"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </button>
                </div>

                <div className="grid grid-cols-7 gap-1.5 text-center text-[11px] font-bold text-zinc-500">
                  {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((wd) => (
                    <div key={wd}>{wd}</div>
                  ))}
                </div>

                <div className="grid grid-cols-7 gap-1.5">
                  {calendarDays.map((cell, idx) => (
                    <div
                      key={cell.isoDate || `blank-${idx}`}
                      className={`min-h-20 rounded-xl border p-1.5 text-xs ${
                        cell.day ? "border-zinc-200 bg-white" : "border-transparent bg-zinc-50/40"
                      }`}
                    >
                      {cell.day && (
                        <>
                          <div className="text-[11px] font-bold text-zinc-500">{cell.day}</div>
                          <div className="mt-1 space-y-1">
                            {cell.events.map((ev) => (
                              <div
                                key={ev.id}
                                title={`${ev.institution_name}: ${ev.title}`}
                                className="rounded bg-indigo-50 border border-indigo-200 px-1 py-0.5 text-[10px] font-semibold text-indigo-900 truncate"
                              >
                                {ev.institution_name}
                              </div>
                            ))}
                          </div>
                        </>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* =================================================================== */}
        {/* TAB 6: APPLICATION READINESS REVIEW (STAGE 11)                      */}
        {/* =================================================================== */}
        {activeTab === "review" && (
          <div className="mt-6 space-y-5">
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-extrabold text-zinc-900">
                  {t("rev.heading", "Final Pre-Handoff Application Readiness Review")}
                </h2>
                <p className="text-xs text-zinc-600 mt-0.5">
                  {t(
                    "rev.subheading",
                    "Verify completed requirements, missing items, essays, documents, recommendations, deadlines, and official portal details before handoff."
                  )}
                </p>
              </div>
              <select
                value={activeAppId}
                onChange={(e) => setActiveAppId(e.target.value)}
                className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs font-bold text-zinc-900"
              >
                {applications.length === 0 && (
                  <option value="">{t("app.empty_tracker_title", "No applications created yet")}</option>
                )}
                {applications.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.institution?.official_name || a.institution_id} ({a.applicant_type})
                  </option>
                ))}
              </select>
            </div>

            {loadingReview ? (
              <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500">
                {t("dash.loading", "Auditing application readiness...")}
              </div>
            ) : !readinessReview ? (
              <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center text-xs text-zinc-500">
                {t("rev.select_prompt", "Create or select a university application workspace to inspect its readiness.")}
              </div>
            ) : (
              <div className="space-y-5">
                {/* Summary Banner + Warnings */}
                <div className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-xs space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div>
                      <h3 className="text-lg font-extrabold text-zinc-900">
                        {countryCodeToFlag(readinessReview.country_code)} {readinessReview.institution_name}
                      </h3>
                      <p className="text-xs text-zinc-500 mt-0.5">
                        {readinessReview.applicant_type} •{" "}
                        {readinessReview.intended_major || t("common.undeclared", "Undeclared")} •{" "}
                        {localizeTerm(readinessReview.intended_term)}
                      </p>
                    </div>
                    <div className="text-right">
                      <span className="text-xs font-bold text-zinc-500">
                        {t("dash.readiness", "Overall Readiness")}
                      </span>
                      <div className="text-2xl font-extrabold text-indigo-700">
                        {readinessReview.overall_readiness_pct}%
                      </div>
                    </div>
                  </div>

                  {readinessReview.warnings.length > 0 && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 space-y-1">
                      <div className="text-xs font-bold text-amber-950 flex items-center gap-1.5">
                        <AlertTriangle className="h-4 w-4 text-amber-700" />
                        {t("rev.warnings_heading", "Items Remaining Before Official Portal Submission")}
                      </div>
                      <ul className="list-disc ps-5 text-xs text-amber-900 space-y-0.5">
                        {readinessReview.warnings.map((w, idx) => (
                          <li key={idx}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 space-y-2">
                      <div className="text-xs font-bold text-emerald-900">
                        {t("rev.completed_reqs", "Completed Requirements")} (
                        {readinessReview.completed_requirements.length})
                      </div>
                      {readinessReview.completed_requirements.length === 0 ? (
                        <p className="text-xs text-zinc-500">—</p>
                      ) : (
                        <ul className="space-y-1 text-xs text-emerald-950">
                          {readinessReview.completed_requirements.map((r) => (
                            <li key={r.id} className="flex items-center gap-1.5">
                              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                              <span>{r.title}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>

                    <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4 space-y-2">
                      <div className="text-xs font-bold text-zinc-900">
                        {t("rev.missing_reqs", "Outstanding Requirements")} (
                        {readinessReview.missing_requirements.length})
                      </div>
                      {readinessReview.missing_requirements.length === 0 ? (
                        <p className="text-xs text-emerald-700 font-semibold">
                          {t("rev.all_reqs_done", "All checklist items marked completed!")}
                        </p>
                      ) : (
                        <ul className="space-y-1 text-xs text-zinc-700">
                          {readinessReview.missing_requirements.map((r) => (
                            <li key={r.id} className="flex items-center justify-between gap-2">
                              <span>{r.title}</span>
                              <span className="text-[10px] font-mono uppercase text-zinc-500">{r.status}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                    <div className="rounded-xl border border-zinc-200 p-3">
                      <div className="font-bold text-zinc-800">{t("app.tab_questions", "Questions")}</div>
                      <div className="mt-1 text-zinc-600">
                        {readinessReview.questions_completed} / {readinessReview.questions_total}{" "}
                        {t("app.req_completed", "completed").toLowerCase()}
                      </div>
                    </div>
                    <div className="rounded-xl border border-zinc-200 p-3">
                      <div className="font-bold text-zinc-800">{t("app.tab_essays", "Essays")}</div>
                      <div className="mt-1 text-zinc-600">
                        {readinessReview.essays_linked} linked • {readinessReview.incomplete_essays.length} incomplete
                      </div>
                    </div>
                    <div className="rounded-xl border border-zinc-200 p-3">
                      <div className="font-bold text-zinc-800">{t("nav.documents", "Documents & Recommenders")}</div>
                      <div className="mt-1 text-zinc-600">
                        {readinessReview.documents_linked} docs • {readinessReview.recommendations_summary.length} recs
                      </div>
                    </div>
                  </div>
                </div>

                {/* Official Portal Card Handoff */}
                <OfficialPortalCard
                  institutionId={readinessReview.institution_id}
                  institutionName={readinessReview.institution_name}
                  defaultPathway={
                    readinessReview.applicant_type === "transfer"
                      ? "transfer"
                      : readinessReview.applicant_type === "graduate"
                        ? "graduate"
                        : "first_year"
                  }
                  onLaunchRecorded={(route, targetUrl, ack) => {
                    const found = applications.find((a) => a.id === readinessReview.application_id);
                    if (found) return handlePortalLaunchFromCard(found, route, targetUrl, ack);
                    window.open(targetUrl, "_blank", "noopener,noreferrer");
                  }}
                />
              </div>
            )}
          </div>
        )}

        {/* =================================================================== */}
        {/* TAB 7: OFFICIAL PORTAL DIRECTORY (STAGE 12)                         */}
        {/* =================================================================== */}
        {activeTab === "directory" && (
          <div className="mt-6 space-y-5">
            <div className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
              <div className="lg:col-span-2">
                <label className="block text-[11px] font-bold uppercase tracking-wide text-zinc-500 mb-1">
                  {t("app.dir_search_label", "Search Institution or Centralized Platform")}
                </label>
                <div className="relative">
                  <Search className="h-4 w-4 text-zinc-400 absolute start-3 top-2.5" />
                  <input
                    type="text"
                    value={dirSearch}
                    onChange={(e) => setDirSearch(e.target.value)}
                    placeholder={t("app.dir_search_placeholder", "Campus France, OUAC, Common App, UCAS...")}
                    className="w-full rounded-lg border border-zinc-300 bg-white ps-9 pe-3 py-2 text-xs text-zinc-900"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase tracking-wide text-zinc-500 mb-1">
                  {t("app.dir_country_label", "Country")}
                </label>
                <select
                  aria-label={t("app.dir_country_label", "Country")}
                  value={dirCountry}
                  onChange={(e) => setDirCountry(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                >
                  <option value="">{t("univ.filter_country", "All Countries")}</option>
                  {countries.map((c) => (
                    <option key={c.code} value={c.code}>
                      {displayCountryName(c.code, c.name)} ({c.code})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-bold uppercase tracking-wide text-zinc-500 mb-1">
                  {t("app.dir_pathway_label", "Pathway")}
                </label>
                <select
                  aria-label={t("app.dir_pathway_label", "Pathway")}
                  value={dirPathway}
                  onChange={(e) =>
                    setDirPathway(e.target.value as "all" | "first_year" | "transfer" | "graduate")
                  }
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
                >
                  <option value="all">{t("app.all_pathways", "All Pathways")}</option>
                  <option value="first_year">{t("common.first_year", "First-Year")}</option>
                  <option value="transfer">{t("common.transfer", "Transfer")}</option>
                  <option value="graduate">{t("common.graduate", "Graduate")}</option>
                </select>
              </div>

              <label className="flex items-center gap-2 rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-2 text-xs font-semibold text-zinc-800 cursor-pointer">
                <input
                  type="checkbox"
                  checked={dirVerifiedOnly}
                  onChange={(e) => setDirVerifiedOnly(e.target.checked)}
                />
                {t("app.dir_verified_only", "Verified URLs Only")}
              </label>
            </div>

            {loadingRoutes ? (
              <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500">
                {t("app.dir_loading", "Loading official destinations...")}
              </div>
            ) : routes.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-8 text-center text-sm text-zinc-600">
                {t(
                  "app.dir_empty",
                  'No official portals matched your filters. Unverified placeholder links are excluded when "Verified URLs Only" is active.'
                )}
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {routes.map((rt) => (
                  <div
                    key={rt.id}
                    className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs flex flex-col justify-between gap-4"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <span className="inline-flex items-center gap-1 rounded-md bg-zinc-100 px-2 py-0.5 text-[10px] font-bold uppercase text-zinc-700">
                          <Globe2 className="h-3 w-3" />
                          <span dir="ltr">{rt.country_code}</span> • {rt.platform_type.replace(/_/g, " ")}
                        </span>
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                            rt.verification_status === "verified"
                              ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                              : "bg-amber-50 text-amber-800 border border-amber-200"
                          }`}
                        >
                          {rt.verification_status === "verified" ? (
                            <ShieldCheck className="h-3 w-3" />
                          ) : (
                            <Clock className="h-3 w-3" />
                          )}
                          {rt.verification_status.replace(/_/g, " ")}
                        </span>
                      </div>

                      <h3 className="mt-2.5 text-base font-extrabold text-zinc-900">{rt.platform_name}</h3>
                      <p className="text-xs font-medium text-zinc-600 mt-0.5 flex items-center gap-1.5">
                        <Building2 className="h-3.5 w-3.5 text-zinc-400" />
                        {rt.institution_name || t("app.dir_centralized", "Centralized Regional Platform")} •{" "}
                        {t("app.dir_pathway_label", "Pathway")}:{" "}
                        <span>
                          {rt.applicant_type === "transfer"
                            ? t("common.transfer", "Transfer")
                            : rt.applicant_type === "graduate"
                              ? t("common.graduate", "Graduate")
                              : t("common.first_year", "First-Year")}
                        </span>
                      </p>

                      <div
                        dir="ltr"
                        className="mt-2 rounded-lg bg-zinc-50 border border-zinc-200/80 px-2.5 py-1.5 font-mono text-[11px] text-indigo-700 break-all"
                      >
                        {rt.official_url}
                      </div>

                      {rt.international_instructions && (
                        <p className="mt-2.5 text-xs text-zinc-700 leading-relaxed bg-sky-50/60 border border-sky-100 rounded-lg p-2.5">
                          <strong className="text-sky-900">
                            {t("app.dir_intl_guidance", "International Guidance:")}
                          </strong>{" "}
                          {rt.international_instructions}
                        </p>
                      )}
                    </div>

                    <div className="pt-3 border-t border-zinc-100 flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-500">
                      <span>
                        {t("app.source_label", "Source")}: <strong className="text-zinc-700">{rt.source_name}</strong>{" "}
                        • {t("app.dir_verified_date", "Verified")}:{" "}
                        <span dir="ltr">{formatDateShort(rt.verified_at || rt.last_checked_at)}</span>
                      </span>

                      <div className="flex items-center gap-2">
                        {rt.institution_id && (
                          <button
                            type="button"
                            onClick={() =>
                              handleStartWorkspace(
                                rt.institution_id as string,
                                rt.applicant_type === "transfer"
                                  ? "transfer"
                                  : rt.applicant_type === "graduate"
                                    ? "graduate"
                                    : "first_year",
                                rt.id
                              )
                            }
                            className="inline-flex items-center gap-1 rounded-lg bg-zinc-900 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-zinc-800"
                          >
                            <Send className="h-3 w-3" />
                            {t("app.dir_start_workspace", "Start Workspace")}
                          </button>
                        )}
                        <a
                          href={rt.official_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-[11px] font-bold text-indigo-700 hover:bg-indigo-100"
                        >
                          {t("portal.open_btn", "Open Official Application Portal")}{" "}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default function ApplicationsPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#fafafc] flex items-center justify-center text-sm text-zinc-600">
          Loading…
        </div>
      }
    >
      <ApplicationsWorkspaceContent />
    </Suspense>
  );
}
