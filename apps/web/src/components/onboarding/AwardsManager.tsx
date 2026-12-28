"use client";

import React, { useState } from "react";
import { Award, Edit2, Plus, Trash2 } from "lucide-react";
import { StudentAwardItem } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

interface AwardsManagerProps {
  awards: StudentAwardItem[];
  onAdd: (item: StudentAwardItem) => Promise<void>;
  onUpdate: (id: string, patch: Partial<StudentAwardItem>) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
}

export function AwardsManager({
  awards,
  onAdd,
  onUpdate,
  onDelete,
}: AwardsManagerProps) {
  const { t } = useI18n();
  const [editingId, setEditingId] = useState<string | null>(null);
  const [awardName, setAwardName] = useState("");
  const [org, setOrg] = useState("");
  const [dateReceived, setDateReceived] = useState("");
  const [recognitionLevel, setRecognitionLevel] = useState("school");
  const [description, setDescription] = useState("");
  const [docRef, setDocRef] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const reset = () => {
    setEditingId(null);
    setAwardName("");
    setOrg("");
    setDateReceived("");
    setRecognitionLevel("school");
    setDescription("");
    setDocRef("");
  };

  const handleSave = async () => {
    if (!awardName.trim()) {
      setErr(t("onb.award.err_name", "Award name is required."));
      return;
    }
    setErr(null);
    setBusy(true);
    const payload: StudentAwardItem = {
      award_name: awardName.trim(),
      issuing_organization: org.trim() || undefined,
      date_received: dateReceived || undefined,
      recognition_level: recognitionLevel,
      description: description.trim() || undefined,
      supporting_document_reference: docRef.trim() || undefined,
    };
    try {
      if (editingId) {
        await onUpdate(editingId, payload);
      } else {
        await onAdd(payload);
      }
      reset();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not save award.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5" data-testid="onboarding-awards-manager">
      <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-4 space-y-3.5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label htmlFor="award-name" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.award.name", "Award or Honor Name")} *
            </label>
            <input
              id="award-name"
              type="text"
              placeholder="e.g., National Math Olympiad Finalist / Dean's List"
              value={awardName}
              onChange={(e) => setAwardName(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div>
            <label htmlFor="award-org" className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.award.org", "Issuing Organization")}
            </label>
            <input
              id="award-org"
              type="text"
              value={org}
              onChange={(e) => setOrg(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.award.level", "Recognition Level")}
            </label>
            <select
              value={recognitionLevel}
              onChange={(e) => setRecognitionLevel(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            >
              <option value="school">{t("onb.award.level_school", "School / Institutional")}</option>
              <option value="regional">{t("onb.award.level_regional", "Regional / State")}</option>
              <option value="national">{t("onb.award.level_national", "National")}</option>
              <option value="international">{t("onb.award.level_intl", "International")}</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.award.date", "Date Received")}
            </label>
            <input
              type="date"
              value={dateReceived}
              onChange={(e) => setDateReceived(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.award.description", "Description (Optional)")}
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-bold text-zinc-700">
              {t("onb.award.doc_ref", "Supporting Certificate / Document Reference (Optional)")}
            </label>
            <input
              type="text"
              placeholder="e.g., Certificate #2026-HT-042"
              value={docRef}
              onChange={(e) => setDocRef(e.target.value)}
              className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
            />
          </div>
        </div>

        {err && <p className="text-xs font-medium text-red-600">{err}</p>}

        <div className="flex items-center gap-2">
          <button
            type="button"
            data-testid="save-award-btn"
            disabled={busy}
            onClick={handleSave}
            className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>
              {editingId ? t("onb.award.update_btn", "Update Award") : t("onb.award.add_btn", "Add Award")}
            </span>
          </button>
          {editingId && (
            <button
              type="button"
              onClick={reset}
              className="rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs font-semibold text-zinc-700"
            >
              {t("common.cancel", "Cancel")}
            </button>
          )}
        </div>
      </div>

      {awards.length > 0 && (
        <div className="space-y-2" data-testid="awards-list">
          {awards.map((aw, idx) => (
            <div
              key={aw.id || `${aw.award_name}-${idx}`}
              className="flex items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white p-3.5 text-xs"
            >
              <div className="flex items-start gap-2.5">
                <Award className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <div>
                  <div className="font-bold text-zinc-900">{aw.award_name}</div>
                  <div className="text-zinc-600">
                    {[aw.issuing_organization, aw.recognition_level, aw.date_received]
                      .filter(Boolean)
                      .join(" • ")}
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => {
                    if (!aw.id) return;
                    setEditingId(aw.id);
                    setAwardName(aw.award_name);
                    setOrg(aw.issuing_organization || "");
                    setDateReceived(aw.date_received || "");
                    setRecognitionLevel(aw.recognition_level || "school");
                    setDescription(aw.description || "");
                    setDocRef(aw.supporting_document_reference || "");
                  }}
                  aria-label={t("common.edit", "Edit")}
                  className="rounded-lg border border-zinc-200 p-1.5 text-zinc-600 hover:bg-zinc-50"
                >
                  <Edit2 className="h-3.5 w-3.5" />
                </button>
                {aw.id && (
                  <button
                    type="button"
                    onClick={() => onDelete(aw.id!)}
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
