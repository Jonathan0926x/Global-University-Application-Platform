"use client";

import React, { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { StandardizedTestItem } from "@/lib/api-client";
import { useI18n } from "@/lib/i18n/context";

interface StandardizedTestingFormProps {
  testingStatus: string;
  tests: StandardizedTestItem[];
  onChangeTestingStatus: (status: string) => void;
  onAddTest: (item: StandardizedTestItem) => Promise<void>;
  onDeleteTest: (id: string) => Promise<void>;
}

const TEST_TYPES = [
  "SAT",
  "ACT",
  "TOEFL",
  "IELTS",
  "Duolingo English Test",
  "DELF / DALF",
  "TCF / TEF",
  "IB Diploma Exam",
  "AP Exam",
  "Other",
];

export function StandardizedTestingForm({
  testingStatus,
  tests,
  onChangeTestingStatus,
  onAddTest,
  onDeleteTest,
}: StandardizedTestingFormProps) {
  const { t } = useI18n();
  const [testType, setTestType] = useState("TOEFL");
  const [testName, setTestName] = useState("");
  const [isPlanned, setIsPlanned] = useState(false);
  const [score, setScore] = useState("");
  const [testDate, setTestDate] = useState("");
  const [plannedDate, setPlannedDate] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const handleAdd = async () => {
    if (!isPlanned && !score.trim()) {
      setErr(t("onb.test.err_score", "Enter your score or mark this exam as planned."));
      return;
    }
    setErr(null);
    setBusy(true);
    try {
      await onAddTest({
        test_type: testType,
        test_name: testName.trim() || undefined,
        is_planned: isPlanned,
        total_score: isPlanned ? undefined : score.trim(),
        test_date: !isPlanned && testDate ? testDate : undefined,
        planned_test_date: isPlanned && plannedDate ? plannedDate : undefined,
        score_reporting_status: isPlanned ? "planned" : "self_reported",
      });
      setScore("");
      setTestName("");
      setTestDate("");
      setPlannedDate("");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not save exam.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5" data-testid="onboarding-testing-form">
      <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 text-xs text-zinc-700">
        {t(
          "onb.test.optional_notice",
          "Standardized tests are completely optional and never block completing your profile. Many universities worldwide are test-optional or evaluate national diplomas directly."
        )}
      </div>

      {/* Testing Status Radio Pills */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        {[
          { id: "has_scores", key: "onb.test.status_has_scores", fallback: "I have test scores to report" },
          { id: "planned", key: "onb.test.status_planned", fallback: "I plan to take an exam" },
          { id: "not_applicable", key: "onb.test.status_not_taken", fallback: "Not taken / Not applicable" },
        ].map((opt) => (
          <button
            key={opt.id}
            type="button"
            data-testid={`testing-status-${opt.id}`}
            onClick={() => {
              onChangeTestingStatus(opt.id);
              if (opt.id === "planned") setIsPlanned(true);
              if (opt.id === "has_scores") setIsPlanned(false);
            }}
            className={`rounded-xl border px-3.5 py-2.5 text-left text-xs font-semibold transition-colors ${
              testingStatus === opt.id
                ? "border-indigo-600 bg-indigo-50 text-indigo-950"
                : "border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-50"
            }`}
          >
            {t(opt.key, opt.fallback)}
          </button>
        ))}
      </div>

      {testingStatus !== "not_applicable" && (
        <div className="rounded-2xl border border-zinc-200 bg-zinc-50/70 p-4 space-y-3.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-bold text-zinc-700">
                {t("onb.test.exam_type", "Examination")}
              </label>
              <select
                value={testType}
                onChange={(e) => setTestType(e.target.value)}
                className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
              >
                {TEST_TYPES.map((tt) => (
                  <option key={tt} value={tt}>
                    {tt}
                  </option>
                ))}
              </select>
            </div>

            {testType === "Other" && (
              <div>
                <label className="mb-1 block text-xs font-bold text-zinc-700">
                  {t("onb.test.custom_name", "Recognized Exam Name")}
                </label>
                <input
                  type="text"
                  value={testName}
                  onChange={(e) => setTestName(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                />
              </div>
            )}

            <div className="flex items-end pb-1">
              <label className="inline-flex items-center gap-2 text-xs font-semibold text-zinc-800 cursor-pointer">
                <input
                  type="checkbox"
                  checked={isPlanned}
                  onChange={(e) => setIsPlanned(e.target.checked)}
                  className="rounded border-zinc-300 text-indigo-600"
                />
                <span>{t("onb.test.is_planned", "Planned future exam (not yet taken)")}</span>
              </label>
            </div>

            {!isPlanned ? (
              <>
                <div>
                  <label className="mb-1 block text-xs font-bold text-zinc-700">
                    {t("onb.test.score", "Score / Band")}
                  </label>
                  <input
                    type="text"
                    placeholder="e.g., 104, 7.5, 1450, B2"
                    value={score}
                    onChange={(e) => setScore(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-bold text-zinc-700">
                    {t("onb.test.date_taken", "Test Date")}
                  </label>
                  <input
                    type="date"
                    value={testDate}
                    onChange={(e) => setTestDate(e.target.value)}
                    className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                  />
                </div>
              </>
            ) : (
              <div>
                <label className="mb-1 block text-xs font-bold text-zinc-700">
                  {t("onb.test.planned_date", "Planned Test Date")}
                </label>
                <input
                  type="date"
                  value={plannedDate}
                  onChange={(e) => setPlannedDate(e.target.value)}
                  className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-xs"
                />
              </div>
            )}
          </div>

          {err && <p className="text-xs font-medium text-red-600">{err}</p>}

          <button
            type="button"
            data-testid="add-test-btn"
            disabled={busy}
            onClick={handleAdd}
            className="inline-flex items-center gap-1.5 rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-zinc-800 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>{t("onb.test.add_btn", "Add Examination")}</span>
          </button>
        </div>
      )}

      {tests.length > 0 && (
        <div className="space-y-2">
          {tests.map((item) => (
            <div
              key={item.id || `${item.test_type}-${item.total_score}`}
              className="flex items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white px-3.5 py-2.5 text-xs"
            >
              <div>
                <span className="font-bold text-zinc-900">{item.test_name || item.test_type}</span>
                <span className="ml-2 text-zinc-600">
                  {item.is_planned
                    ? `${t("onb.test.planned_badge", "Planned")} ${item.planned_test_date || ""}`
                    : `${t("onb.test.score", "Score")}: ${item.total_score || "—"} ${item.test_date ? `(${item.test_date})` : ""}`}
                </span>
              </div>
              {item.id && (
                <button
                  type="button"
                  onClick={() => onDeleteTest(item.id!)}
                  aria-label={t("common.delete", "Delete")}
                  className="rounded-lg p-1.5 text-zinc-400 hover:bg-red-50 hover:text-red-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
