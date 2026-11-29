// Result status (Module C, stretch). README 9: status only, never a result value.
// Reception searches + escalates; lab records stages + works the escalation list.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { LabStage, TestFlag } from "../api/types";
import { useAuth } from "../auth";
import Button from "../components/Button";
import Card from "../components/Card";
import EmptyState from "../components/EmptyState";
import { useToast } from "../components/Toast";
import { useT, type LabelKey } from "../i18n";

const STAGES: LabStage[] = ["ordered", "sample_collected", "received_in_lab", "processing", "verified", "ready"];
const FLAG_STYLE: Record<TestFlag, string> = {
  ok: "border-line text-ink-muted",
  overdue: "border-amber text-amber bg-amber-tint",
  missing: "border-red text-red bg-red-tint",
};
const nextStage = (s: LabStage) => STAGES[Math.min(STAGES.indexOf(s) + 1, STAGES.length - 1)];

export default function Results() {
  const { t } = useT();
  const { user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const isLab = user?.role === "lab" || user?.role === "admin";
  const canEscalate = user?.role === "reception" || user?.role === "admin";

  const tests = useQuery({ queryKey: ["results", search], enabled: !!search, queryFn: () => api.searchResults(search) });
  const escalations = useQuery({ queryKey: ["escalations"], enabled: isLab, queryFn: () => api.escalations("open") });

  const record = useMutation({
    mutationFn: ({ id, stage }: { id: number; stage: LabStage }) => api.recordStage(id, stage),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["results"] }),
    onError: () => toast(t("results_failed"), "error"),
  });
  const escalate = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: "overdue" | "missing" }) => api.escalate(id, reason),
    onSuccess: () => { toast(t("results_escalated")); void qc.invalidateQueries({ queryKey: ["escalations"] }); },
    onError: () => toast(t("results_failed"), "error"),
  });

  return (
    <div className="max-w-4xl space-y-4">
      <h1 className="text-title font-bold">{t("results_title")}</h1>
      <p className="text-small text-ink-muted">{t("results_hint")}</p>

      <form onSubmit={(e) => { e.preventDefault(); setSearch(query.trim()); }} className="flex gap-2">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("results_search_ph")}
          className="min-h-11 flex-1 rounded-md border border-line-strong bg-surface px-3 text-body transition-colors hover:border-ink-muted focus:border-brand focus:outline-none focus:ring-3 focus:ring-brand/20" />
        <Button type="submit" disabled={!query.trim()}>{t("results_find")}</Button>
      </form>

      {search && tests.data?.length === 0 && <EmptyState message={t("results_none")} />}

      <div className="space-y-3">
        {tests.data?.map((tst) => (
          <Card key={tst.lab_test_id} className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{tst.patient_name}</span>
              <span className="text-ink-muted">· {tst.test_name} ({tst.test_code})</span>
              <span className={`ml-auto rounded-md border px-2 py-0.5 text-small font-semibold ${FLAG_STYLE[tst.flag]}`}>
                {t(`flag_${tst.flag}` as LabelKey)}
              </span>
            </div>
            <ol className="flex flex-wrap gap-2 text-small">
              {STAGES.map((s) => {
                const done = STAGES.indexOf(s) <= STAGES.indexOf(tst.current_stage);
                return (
                  <li key={s} className={`rounded-md px-2 py-1 ${done ? "bg-brand-tint text-brand-dark font-medium" : "text-ink-muted"}`}>
                    {t(`stage_${s}` as LabelKey)}
                  </li>
                );
              })}
            </ol>
            <div className="flex flex-wrap gap-2">
              {isLab && tst.current_stage !== "ready" && (
                <Button variant="secondary" disabled={record.isPending}
                  onClick={() => record.mutate({ id: tst.lab_test_id, stage: nextStage(tst.current_stage) })}>
                  {t("results_record_stage")}: {t(`stage_${nextStage(tst.current_stage)}` as LabelKey)}
                </Button>
              )}
              {canEscalate && tst.flag !== "ok" && (
                <Button variant="danger" disabled={escalate.isPending}
                  onClick={() => escalate.mutate({ id: tst.lab_test_id, reason: tst.flag as "overdue" | "missing" })}>
                  {t("results_escalate")}
                </Button>
              )}
            </div>
          </Card>
        ))}
      </div>

      {isLab && (
        <Card className="space-y-2">
          <h2 className="font-semibold">{t("results_escalations")}</h2>
          {escalations.data?.length === 0
            ? <p className="text-small text-ink-muted">{t("results_no_escalations")}</p>
            : escalations.data?.map((e) => (
                <div key={e.id} className="flex flex-wrap items-center gap-3 border-t border-line pt-2 text-small">
                  <span className={`rounded-md border px-2 py-0.5 font-semibold ${e.reason === "missing" ? "border-red text-red" : "border-amber text-amber"}`}>
                    {t(`flag_${e.reason}` as LabelKey)}
                  </span>
                  <span className="text-ink-muted">{e.test_code} · #{e.lab_test_id}</span>
                  {e.note && <span className="text-ink-muted">· {e.note}</span>}
                </div>
              ))}
        </Card>
      )}
    </div>
  );
}
