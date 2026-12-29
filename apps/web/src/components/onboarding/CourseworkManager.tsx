"use client";

import React, { useEffect, useMemo, useState } from "react";
import { BookOpen, Clock, Edit2, FileCheck2, Loader2, Plus, Trash2 } from "lucide-react";
import { StudentProfile } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

type EnrollmentItem = NonNullable<StudentProfile["enrollments"]>[number];
type CourseItem = NonNullable<EnrollmentItem["courses"]>[number];

interface CourseworkManagerProps {
  enrollments: EnrollmentItem[];
  defaultCreditSystem: string;
  importCourseworkLater: boolean;
  courseworkEntryStatus?: string;
  onToggleImportLater: (checked: boolean) => void;
  onChangeCourseworkStatus?: (
    status: "not_entered" | "intentionally_deferred" | "partially_entered" | "completed" | "unavailable"
  ) => void;
  onAddCourse: (
    enrollmentId: string,
    payload: {
      course_code?: string;
      course_name: string;
      department?: string;
      description?: string;
      credit_hours?: number;
      credit_type?: string;
      grade?: string;
      academic_term?: string;
      status?: string;
      syllabus_availability?: string;
    }
  ) => Promise<void>;
  onUpdateCourse: (courseId: string, payload: Record<string, unknown>) => Promise<void>;
  onDeleteCourse: (courseId: string) => Promise<void>;
}

export function CourseworkManager({
  enrollments,
  defaultCreditSystem,
  importCourseworkLater,
  courseworkEntryStatus = "not_entered",
  onToggleImportLater,
  onChangeCourseworkStatus,
  onAddCourse,
  onUpdateCourse,
  onDeleteCourse,
}: CourseworkManagerProps) {
  const { t } = useI18n();

  const collegeEnrollments = useMemo(
    () => enrollments.filter((e) => e.enrollment_type !== "secondary" && e.enrollment_type !== "high_school"),
    [enrollments]
  );

  const [selectedEnrollmentId, setSelectedEnrollmentId] = useState<string>(
    collegeEnrollments[0]?.id || ""
  );
  const [editingCourseId, setEditingCourseId] = useState<string | null>(null);
  const [courseCode, setCourseCode] = useState("");
  const [courseName, setCourseName] = useState("");
  const [department, setDepartment] = useState("");
  const [description, setDescription] = useState("");
  const [credits, setCredits] = useState("3");
  const [creditType, setCreditType] = useState(defaultCreditSystem || "semester_hours");
  const [grade, setGrade] = useState("");
  const [term, setTerm] = useState("Fall 2026");
  const [status, setStatus] = useState("completed");
  const [syllabusAvailability, setSyllabusAvailability] = useState("ready");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedEnrollmentId && collegeEnrollments.length > 0) {
      setSelectedEnrollmentId(collegeEnrollments[0].id);
    } else if (
      selectedEnrollmentId &&
      collegeEnrollments.length > 0 &&
      !collegeEnrollments.some((e) => e.id === selectedEnrollmentId)
    ) {
      setSelectedEnrollmentId(collegeEnrollments[0].id);
    }
  }, [collegeEnrollments, selectedEnrollmentId]);

  const allRecordedCourses = useMemo(() => {
    const rows: Array<{ enrollment: EnrollmentItem; course: CourseItem }> = [];
    for (const enr of collegeEnrollments) {
      for (const c of enr.courses || []) {
        rows.push({ enrollment: enr, course: c });
      }
    }
    return rows;
  }, [collegeEnrollments]);

  const resetForm = () => {
    setEditingCourseId(null);
    setCourseCode("");
    setCourseName("");
    setDepartment("");
    setDescription("");
    setCredits("3");
    setGrade("");
    setStatus("completed");
    setSyllabusAvailability("ready");
    setError(null);
  };

  const startEdit = (enrId: string, c: CourseItem) => {
    setSelectedEnrollmentId(enrId);
    setEditingCourseId(c.id);
    setCourseCode(c.course_code || "");
    setCourseName(c.course_name || "");
    setDepartment(c.department || "");
    setDescription(c.description || "");
    setCredits(c.credit_hours != null ? String(c.credit_hours) : "3");
    setCreditType(c.credit_type || defaultCreditSystem || "semester_hours");
    setGrade(c.grade || "");
    setTerm(c.academic_term || "Fall 2026");
    setStatus(c.status || "completed");
    setSyllabusAvailability(c.syllabus_availability || "ready");
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!selectedEnrollmentId) {
      setError(
        t("onb.cw.err_inst_req", "Please add an institution in Step 2 before recording coursework.")
      );
      return;
    }
    if (!courseName.trim()) {
      setError(t("onb.cw.err_title_req", "Course title is required."));
      return;
    }
    const parsedCredits = parseFloat(credits);
    if (!Number.isFinite(parsedCredits) || parsedCredits < 0) {
      setError(t("onb.cw.err_credits_req", "Please enter valid course credits."));
      return;
    }

    setBusy(true);
    try {
      const payload = {
        course_code: courseCode.trim() || undefined,
        course_name: courseName.trim(),
        department: department.trim() || undefined,
        description: description.trim() || undefined,
        credit_hours: parsedCredits,
        credit_type: creditType,
        grade: status === "completed" ? grade.trim() || undefined : undefined,
        academic_term: term.trim() || undefined,
        status,
        syllabus_availability: syllabusAvailability,
      };
      if (editingCourseId) {
        await onUpdateCourse(editingCourseId, payload);
      } else {
        await onAddCourse(selectedEnrollmentId, payload);
      }
      resetForm();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save course.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6" data-testid="transfer-coursework-manager">
      {/* Explicit 5-State Coursework Entry / Deferral Selector */}
      <div className="rounded-2xl border border-sky-200 bg-sky-50/50 p-4 space-y-3 text-xs">
        <div className="font-bold text-zinc-950">
          {t("onb.cw.mode_heading", "Coursework Entry Status")}
        </div>
        <label className="flex items-start gap-2.5 text-zinc-800 cursor-pointer">
          <input
            type="checkbox"
            data-testid="import-coursework-later-checkbox"
            checked={
              importCourseworkLater ||
              courseworkEntryStatus === "intentionally_deferred" ||
              courseworkEntryStatus === "partially_entered"
            }
            onChange={(e) => {
              const checked = e.target.checked;
              onToggleImportLater(checked);
              if (onChangeCourseworkStatus) {
                if (checked) {
                  onChangeCourseworkStatus(
                    allRecordedCourses.length > 0 ? "partially_entered" : "intentionally_deferred"
                  );
                } else {
                  onChangeCourseworkStatus(
                    allRecordedCourses.length > 0 ? "completed" : "not_entered"
                  );
                }
              }
            }}
            className="mt-0.5 h-4 w-4 rounded border-zinc-300 text-sky-600"
          />
          <span>
            <strong className="font-bold text-zinc-950">
              {t("onb.cw.import_later_label", "I will enter or import my full course list later")}
            </strong>{" "}
            —{" "}
            {t(
              "onb.cw.import_later_desc",
              "You can complete your general Transfer Profile (100%) now and return anytime to enter courses for transfer credit evaluation."
            )}
          </span>
        </label>

        {allRecordedCourses.length === 0 && onChangeCourseworkStatus && (
          <label className="flex items-start gap-2.5 text-zinc-800 cursor-pointer">
            <input
              type="checkbox"
              data-testid="coursework-unavailable-checkbox"
              checked={courseworkEntryStatus === "unavailable"}
              onChange={(e) => {
                onChangeCourseworkStatus(e.target.checked ? "unavailable" : "not_entered");
              }}
              className="mt-0.5 h-4 w-4 rounded border-zinc-300 text-sky-600"
            />
            <span>
              <strong className="font-bold text-zinc-950">
                {t("onb.cw.opt_unavailable", "My official course list or transcript is currently unavailable")}
              </strong>
            </span>
          </label>
        )}

        {(importCourseworkLater ||
          courseworkEntryStatus === "intentionally_deferred" ||
          courseworkEntryStatus === "partially_entered" ||
          courseworkEntryStatus === "unavailable") && (
          <div
            data-testid="coursework-credit-eval-notice"
            className="rounded-xl border border-amber-200 bg-amber-50/80 px-3 py-2 text-[11px] text-amber-950"
          >
            {t(
              "onb.cw.credit_eval_honest_note",
              "Note: Deferring coursework allows your general Transfer Profile to reach 100%, while transfer credit evaluation and course-dependent application checks will honestly remain pending until courses are entered."
            )}
          </div>
        )}
      </div>

      {/* Existing Recorded Courses Across Institutions & Semesters */}
      {allRecordedCourses.length > 0 && (
        <div className="space-y-2.5" data-testid="recorded-courses-list">
          <h3 className="text-xs font-bold uppercase tracking-wider text-zinc-500">
            {t("onb.cw.recorded_heading", "Recorded College Coursework")} ({allRecordedCourses.length})
          </h3>
          <div className="divide-y divide-zinc-100 rounded-2xl border border-zinc-200 bg-white">
            {allRecordedCourses.map(({ enrollment, course }) => (
              <div
                key={course.id}
                data-testid={`course-row-${course.id}`}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3.5 text-xs"
              >
                <div className="space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    {course.course_code && (
                      <span className="rounded-md bg-zinc-900 px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                        {course.course_code}
                      </span>
                    )}
                    <span className="font-bold text-sm text-zinc-950">{course.course_name}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                        course.status === "completed"
                          ? "bg-emerald-50 text-emerald-800"
                          : course.status === "in_progress"
                            ? "bg-sky-50 text-sky-900"
                            : "bg-zinc-100 text-zinc-700"
                      }`}
                    >
                      {course.status === "in_progress"
                        ? t("onb.cw.status_in_progress", "In Progress")
                        : course.status === "planned"
                          ? t("onb.cw.status_planned", "Planned")
                          : t("onb.cw.status_completed", "Completed")}
                    </span>
                  </div>
                  <p className="text-zinc-600">
                    {enrollment.institution_name_manual || "College"} • {course.academic_term || "Term TBD"} •{" "}
                    {course.credit_hours ?? 0} {course.credit_type || "credits"}
                    {course.grade ? ` • ${t("onb.cw.grade_short", "Grade")}: ${course.grade}` : ""}
                  </p>
                  <p className="inline-flex items-center gap-1 text-[11px] text-zinc-500">
                    <FileCheck2 className="h-3 w-3 text-sky-600" />
                    {t("onb.cw.syllabus", "Syllabus")}:{" "}
                    {course.syllabus_availability === "ready"
                      ? t("onb.cw.syl_ready", "Available for equivalency review")
                      : course.syllabus_availability === "available_on_request"
                        ? t("onb.cw.syl_request", "Can request from department")
                        : t("onb.cw.syl_none", "Not currently available")}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => startEdit(enrollment.id, course)}
                    className="inline-flex items-center gap-1 rounded-xl border border-zinc-200 bg-zinc-50 px-2.5 py-1.5 font-bold text-zinc-800 hover:bg-zinc-100"
                  >
                    <Edit2 className="h-3 w-3" />
                    <span>{t("common.edit", "Edit")}</span>
                  </button>
                  <button
                    type="button"
                    data-testid={`delete-course-${course.id}`}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        await onDeleteCourse(course.id);
                        if (editingCourseId === course.id) resetForm();
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-white px-2.5 py-1.5 font-bold text-red-700 hover:bg-red-50"
                  >
                    <Trash2 className="h-3 w-3" />
                    <span>{t("common.remove", "Remove")}</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Add / Edit Course Form */}
      {collegeEnrollments.length === 0 ? (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-950 flex items-center gap-2">
          <Clock className="h-4 w-4 text-amber-700 shrink-0" />
          <span>
            {t(
              "onb.cw.no_institutions_hint",
              "Add at least one college or university in Step 2 first so your courses can be linked to the institution where you took them."
            )}
          </span>
        </div>
      ) : (
        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-zinc-200 bg-white p-4 sm:p-5 space-y-4"
        >
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-sky-700" />
            <h3 className="text-sm font-bold text-zinc-900">
              {editingCourseId
                ? t("onb.cw.edit_course_title", "Edit Course Record")
                : t("onb.cw.add_course_title", "Add Completed or In-Progress Course")}
            </h3>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-800"
            >
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="cw-institution" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.institution_label", "Institution")} *
              </label>
              <select
                id="cw-institution"
                data-testid="cw-institution-select"
                disabled={Boolean(editingCourseId)}
                value={selectedEnrollmentId}
                onChange={(e) => setSelectedEnrollmentId(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2.5 text-sm text-zinc-900 disabled:bg-zinc-100"
              >
                {collegeEnrollments.map((enr) => (
                  <option key={enr.id} value={enr.id}>
                    {enr.institution_name_manual || "College"} ({enr.institution_country || "—"})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="cw-term" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.term_label", "Semester / Academic Term")} *
              </label>
              <input
                id="cw-term"
                data-testid="cw-term-input"
                type="text"
                value={term}
                onChange={(e) => setTerm(e.target.value)}
                placeholder="e.g. Fall 2025, Spring 2026"
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="cw-code" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.code_label", "Course Code")}
              </label>
              <input
                id="cw-code"
                data-testid="cw-code-input"
                type="text"
                value={courseCode}
                onChange={(e) => setCourseCode(e.target.value)}
                placeholder="e.g. MAC 2311 / CS 101"
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="cw-name" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.title_label", "Course Title")} *
              </label>
              <input
                id="cw-name"
                data-testid="cw-title-input"
                type="text"
                value={courseName}
                onChange={(e) => setCourseName(e.target.value)}
                placeholder="e.g. Calculus & Analytic Geometry I"
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
            <div>
              <label htmlFor="cw-subject" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.subject_label", "Subject / Dept")}
              </label>
              <input
                id="cw-subject"
                type="text"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="e.g. Mathematics"
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
              />
            </div>

            <div>
              <label htmlFor="cw-credits" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.credits_label", "Credits")} *
              </label>
              <input
                id="cw-credits"
                data-testid="cw-credits-input"
                type="number"
                min="0"
                step="0.5"
                value={credits}
                onChange={(e) => setCredits(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
              />
            </div>

            <div>
              <label htmlFor="cw-status" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.status_label", "Status")}
              </label>
              <select
                id="cw-status"
                data-testid="cw-status-select"
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2.5 text-sm text-zinc-900"
              >
                <option value="completed">{t("onb.cw.status_completed", "Completed")}</option>
                <option value="in_progress">{t("onb.cw.status_in_progress", "In Progress")}</option>
                <option value="planned">{t("onb.cw.status_planned", "Planned")}</option>
              </select>
            </div>

            <div>
              <label htmlFor="cw-grade" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.grade_label", "Grade (If Completed)")}
              </label>
              <input
                id="cw-grade"
                data-testid="cw-grade-input"
                type="text"
                disabled={status !== "completed"}
                value={status === "completed" ? grade : ""}
                onChange={(e) => setGrade(e.target.value)}
                placeholder="e.g. A, 16/20, 89%"
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900 disabled:bg-zinc-100"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="cw-syllabus" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.syllabus_avail_label", "Course Syllabus Availability")}
              </label>
              <select
                id="cw-syllabus"
                value={syllabusAvailability}
                onChange={(e) => setSyllabusAvailability(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2.5 text-sm text-zinc-900"
              >
                <option value="ready">{t("onb.cw.syl_ready", "Available for equivalency review")}</option>
                <option value="available_on_request">
                  {t("onb.cw.syl_request", "Can request from department")}
                </option>
                <option value="not_available">{t("onb.cw.syl_none", "Not currently available")}</option>
              </select>
            </div>

            <div>
              <label htmlFor="cw-desc" className="block text-xs font-bold text-zinc-800 mb-1">
                {t("onb.cw.desc_label", "Catalog Description / Topics (Optional)")}
              </label>
              <input
                id="cw-desc"
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="e.g. Limits, derivatives, definite integrals..."
                className="w-full rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
            {editingCourseId && (
              <button
                type="button"
                onClick={resetForm}
                className="rounded-xl border border-zinc-200 bg-white px-4 py-2 text-xs font-bold text-zinc-700 hover:bg-zinc-50"
              >
                {t("common.cancel", "Cancel")}
              </button>
            )}
            <button
              type="submit"
              disabled={busy}
              data-testid="save-course-record-btn"
              className="inline-flex items-center gap-1.5 rounded-xl bg-sky-600 px-4 py-2.5 text-xs font-bold text-white shadow-xs hover:bg-sky-700 disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
              <span>
                {editingCourseId
                  ? t("onb.cw.update_btn", "Update Course")
                  : t("onb.cw.add_btn", "Add Course to Credit History")}
              </span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
