"use client";

import React, { useState } from "react";
import { ArrowDown, ArrowUp, Edit2, Plus, Trash2 } from "lucide-react";
import { ExtracurricularActivityItem } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

interface ActivitiesManagerProps {
  activities: ExtracurricularActivityItem[];
  activitiesStatus?: string;
  onChangeActivitiesStatus?: (status: "has_activities" | "no_activities" | "prefer_not_to_disclose") => void;
  onAdd: (item: ExtracurricularActivityItem) => Promise<void>;
  onUpdate: (id: string, patch: Partial<ExtracurricularActivityItem>) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  onReorder: (orderedIds: string[]) => Promise<void>;
}

const CATEGORIES = [
  { id: "clubs", key: "onb.act.clubs", fallback: "Clubs & Student Organizations" },
  { id: "volunteering", key: "onb.act.volunteering", fallback: "Volunteering" },
  { id: "employment", key: "onb.act.employment", fallback: "Employment & Internships" },
  { id: "research", key: "onb.act.research", fallback: "Academic Research" },
  { id: "sports", key: "onb.act.sports", fallback: "Athletics & Sports" },
  { id: "entrepreneurship", key: "onb.act.entrepreneurship", fallback: "Entrepreneurship" },
  { id: "community_service", key: "onb.act.community", fallback: "Community Service" },
  { id: "independent_projects", key: "onb.act.projects", fallback: "Independent Projects" },
  { id: "leadership", key: "onb.act.leadership", fallback: "Student Leadership" },
];

export function ActivitiesManager({
  activities,
  activitiesStatus = "not_specified",
  onChangeActivitiesStatus,
  onAdd,
  onUpdate,
  onDelete,
  onReorder,
}: ActivitiesManagerProps) {
  const { t } = useI18n();
  const [editingId, setEditingId] = useState<string | null>(null);
  const [category, setCategory] = useState("clubs");
  const [organization, setOrganization] = useState("");
  const [roleTitle, setRoleTitle] = useState("");
  const [description, setDescription] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [isCurrent, setIsCurrent] = useState(true);
  const [hoursPerWeek, setHoursPerWeek] = useState("4");
  const [weeksPerYear, setWeeksPerYear] = useState("36");
  const [achievements, setAchievements] = useState("");
  const [leadership, setLeadership] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const resetForm = () => {
    setEditingId(null);
    setCategory("clubs");
    setOrganization("");
    setRoleTitle("");
    setDescription("");
    setStartDate("");
    setEndDate("");
    setIsCurrent(true);
    setHoursPerWeek("4");
    setWeeksPerYear("36");
    setAchievements("");
    setLeadership("");
  };

  const startEdit = (item: ExtracurricularActivityItem) => {
    if (!item.id) return;
    setEditingId(item.id);
    setCategory(item.category || "clubs");
    setOrganization(item.organization || item.activity_name || "");
    setRoleTitle(item.role_title || "");
    setDescription(item.description || "");
    setStartDate(item.start_date || "");
    setEndDate(item.end_date || "");
    setIsCurrent(Boolean(item.is_current));
    setHoursPerWeek(item.hours_per_week != null ? String(item.hours_per_week) : "4");
    setWeeksPerYear(item.weeks_per_year != null ? String(item.weeks_per_year) : "36");
    setAchievements(item.achievements || "");
    setLeadership(item.leadership_responsibilities || "");
  };

  const handleSave = async () => {
    if (!organization.trim() || !roleTitle.trim()) {
      setErr(t("onb.act.err_org_role", "Organization and position/role are required."));
      return;
    }
    setErr(null);
    setBusy(true);
    const payload: ExtracurricularActivityItem = {
      category,
      activity_name: `${roleTitle.trim()} — ${organization.trim()}`,
      organization: organization.trim(),
      role_title: roleTitle.trim(),
      description: description.trim() || undefined,
      start_date: startDate || undefined,
      end_date: isCurrent ? undefined : endDate || undefined,
      is_current: isCurrent,
      hours_per_week: hoursPerWeek ? Number(hoursPerWeek) : undefined,
      weeks_per_year: weeksPerYear ? Number(weeksPerYear) : undefined,
      achievements: achievements.trim() || undefined,
      leadership_responsibilities: leadership.trim() || undefined,
    };
    try {
      if (editingId) {
        await onUpdate(editingId, payload);
      } else {
        await onAdd(payload);
      }
      resetForm();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not save activity.");
    } finally {
      setBusy(false);
    }
  };

  const moveItem = async (index: number, delta: -1 | 1) => {
    const target = index + delta;
    if (target < 0 || target >= activities.length) return;
    const ids = activities.map((a) => a.id).filter((id): id is string => Boolean(id));
    if (ids.length !== activities.length) return;
    const swapped = [...ids];
    [swapped[index], swapped[target]] = [swapped[target], swapped[index]];
    await onReorder(swapped);
  };

  const effectiveMode =
    activities.length > 0
      ? "has_activities"
      : activitiesStatus === "no_activities" || activitiesStatus === "prefer_not_to_disclose"
        ? activitiesStatus
        : "has_activities";

  return (
    <div className="space-y-5" data-testid="onboarding-activities-manager">
      {activities.length === 0 && onChangeActivitiesStatus && (
        <div
          data-testid="activities-disclosure-options"
          className="rounded-2xl border border-indigo-200/80 bg-indigo-50/40 p-4 space-y-2.5 text-xs"
        >
          <div className="font-bold text-zinc-900">
            {t("onb.act.status_heading", "Extracurricular Activities & Experience Disclosure")}
          </div>
          <div className="space-y-2">
            <label className="flex items-center gap-2 cursor-pointer text-zinc-800">
              <input
                type="radio"
                name="activities-disclosure"
                data-testid="activities-status-has-activities"
                checked={effectiveMode === "has_activities"}
                onChange={() => onChangeActivitiesStatus("has_activities")}
              />
              <span>
                {t(
                  "onb.act.opt_has",
                  "I want to add extracurricular activities, work, or community experience"
                )}
              </span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer text-zinc-800">
              <input
                type="radio"
                name="activities-disclosure"
                data-testid="activities-status-no-activities"
                checked={activitiesStatus === "no_activities"}
                onChange={() => onChangeActivitiesStatus("no_activities")}
              />
              <span>
                {t("onb.act.opt_none", "I do not have extracurricular activities to report right now")}
              </span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer text-zinc-800">
              <input
                type="radio"
                name="activities-disclosure"
                data-testid="activities-status-prefer-not-to-disclose"
                checked={activitiesStatus === "prefer_not_to_disclose"}
                onChange={() => onChangeActivitiesStatus("prefer_not_to_disclose")}
              />
              <span>
                {t("onb.act.opt_undisclosed", "I prefer not to disclose extracurricular activities")}
              </span>
            </label>
          </div>
        </div>
      )}

      <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-4 space-y-3.5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.act.category", "Activity Category")}
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            >
              {CATEGORIES.map((c) => (
                <option key={c.id} value={c.id}>
                  {t(c.key, c.fallback)}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="act-org" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.act.organization", "Organization / Project Name")} *
            </label>
            <input
              id="act-org"
              type="text"
              placeholder="e.g., Robotics Club / Hospital Volunteer Team"
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div>
            <label htmlFor="act-role" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.act.role", "Position or Role")} *
            </label>
            <input
              id="act-role"
              type="text"
              placeholder="e.g., Team Captain, Research Assistant"
              value={roleTitle}
              onChange={(e) => setRoleTitle(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-xs font-bold text-zinc-700">
                {t("onb.act.hours_week", "Hours / Week")}
              </label>
              <input
                type="number"
                min={0}
                max={80}
                value={hoursPerWeek}
                onChange={(e) => setHoursPerWeek(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-zinc-700">
                {t("onb.act.weeks_year", "Weeks / Year")}
              </label>
              <input
                type="number"
                min={0}
                max={52}
                value={weeksPerYear}
                onChange={(e) => setWeeksPerYear(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.act.start_date", "Start Date")}
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between">
              <label className="text-xs font-bold text-zinc-700">{t("onb.act.end_date", "End Date")}</label>
              <label className="inline-flex items-center gap-1 text-[11px] font-semibold text-zinc-700">
                <input
                  type="checkbox"
                  checked={isCurrent}
                  onChange={(e) => setIsCurrent(e.target.checked)}
                />
                <span>{t("onb.act.current", "Ongoing")}</span>
              </label>
            </div>
            <input
              type="date"
              disabled={isCurrent}
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs disabled:bg-zinc-100"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.act.description", "Description")}
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.act.achievements", "Key Achievements (Optional)")}
            </label>
            <input
              type="text"
              value={achievements}
              onChange={(e) => setAchievements(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.act.leadership_resp", "Leadership Responsibilities (Optional)")}
            </label>
            <input
              type="text"
              value={leadership}
              onChange={(e) => setLeadership(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>
        </div>

        {err && <p className="text-xs font-medium text-red-600">{err}</p>}

        <div className="flex items-center gap-2">
          <button
            type="button"
            data-testid="save-activity-btn"
            disabled={busy}
            onClick={handleSave}
            className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>
              {editingId
                ? t("onb.act.update_btn", "Update Activity")
                : t("onb.act.add_btn", "Add Activity")}
            </span>
          </button>
          {editingId && (
            <button
              type="button"
              onClick={resetForm}
              className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs font-semibold text-zinc-700"
            >
              {t("common.cancel", "Cancel")}
            </button>
          )}
        </div>
      </div>

      {activities.length > 0 && (
        <div className="space-y-2.5" data-testid="activities-list">
          {activities.map((item, idx) => (
            <div
              key={item.id || `${item.activity_name}-${idx}`}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white p-3.5 text-xs"
            >
              <div className="space-y-0.5">
                <div className="font-bold text-zinc-900">
                  {idx + 1}. {item.role_title || item.activity_name}
                  {item.organization ? ` • ${item.organization}` : ""}
                </div>
                <div className="text-zinc-600">
                  {item.category} • {item.hours_per_week || 0}h/wk • {item.weeks_per_year || 0}wk/yr
                </div>
                {item.description && <p className="text-zinc-500">{item.description}</p>}
              </div>

              <div className="flex items-center gap-1 shrink-0">
                <button
                  type="button"
                  disabled={idx === 0}
                  onClick={() => moveItem(idx, -1)}
                  aria-label={t("onb.act.move_up", "Move activity up")}
                  className="rounded-lg border border-zinc-200 p-1.5 text-zinc-600 hover:bg-zinc-50 disabled:opacity-30"
                >
                  <ArrowUp className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  disabled={idx === activities.length - 1}
                  onClick={() => moveItem(idx, 1)}
                  aria-label={t("onb.act.move_down", "Move activity down")}
                  className="rounded-lg border border-zinc-200 p-1.5 text-zinc-600 hover:bg-zinc-50 disabled:opacity-30"
                >
                  <ArrowDown className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => startEdit(item)}
                  aria-label={t("common.edit", "Edit")}
                  className="rounded-lg border border-zinc-200 p-1.5 text-zinc-600 hover:bg-zinc-50"
                >
                  <Edit2 className="h-3.5 w-3.5" />
                </button>
                {item.id && (
                  <button
                    type="button"
                    onClick={() => onDelete(item.id!)}
                    aria-label={t("common.delete", "Delete")}
                    className="rounded-lg border border-zinc-200 p-1.5 text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
