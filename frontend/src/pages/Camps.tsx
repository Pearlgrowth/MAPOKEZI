// Camp tracker (Module D, stretch). README 10. Import CSV/Excel, work the ranked call list.
// Staff confirm every suggested match; the tool only orders the list, it never diagnoses.
import { useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { CallOutcome, RiskLevel } from "../api/types";
import Button from "../components/Button";
import Card from "../components/Card";
import EmptyState from "../components/EmptyState";
import StatTile from "../components/StatTile";
import { useToast } from "../components/Toast";
import { useT, type LabelKey } from "../i18n";

const CAMP_ID = 1; // the demo camp (seeded)
const OUTCOMES: CallOutcome[] = ["booked", "no_answer", "declined", "wrong_number", "call_back"];
const RISK_STYLE: Record<RiskLevel, string> = {
  high: "border-red text-red bg-red-tint",
  medium: "border-amber text-amber bg-amber-tint",
  low: "border-line text-ink-muted",
};

export default function Camps() {
  const { t } = useT();
  const toast = useToast();
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["referrals"] });
    void qc.invalidateQueries({ queryKey: ["funnel"] });
  };

  const referrals = useQuery({ queryKey: ["referrals"], queryFn: () => api.referrals(CAMP_ID) });
  const funnel = useQuery({ queryKey: ["funnel"], queryFn: () => api.funnel(CAMP_ID) });

  const doImport = useMutation({
    mutationFn: (file: File) => api.importCamp(CAMP_ID, file),
    onSuccess: (s) => { toast(t("camps_imported", { n: s.imported, m: s.suggested_matches })); refresh(); },
    onError: () => toast(t("transfers_failed"), "error"),
  });
  const call = useMutation({
    mutationFn: ({ id, outcome }: { id: number; outcome: CallOutcome }) => api.logCall(id, outcome),
    onSuccess: () => { toast(t("camps_logged")); refresh(); },
    onError: () => toast(t("transfers_failed"), "error"),
  });

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <h1 className="text-title font-semibold">{t("camps_title")}</h1>
      <p className="text-small text-ink-muted">{t("camps_hint")}</p>

      <div>
        <input ref={fileRef} type="file" accept=".csv,.xlsx" className="hidden"
          onChange={(e) => { const f = e.target.files?.[0]; if (f) doImport.mutate(f); e.target.value = ""; }} />
        <Button onClick={() => fileRef.current?.click()} disabled={doImport.isPending}>{t("camps_import")}</Button>
      </div>

      {funnel.data && (
        <div className="grid gap-3 sm:grid-cols-4">
          <StatTile label={t("funnel_screened")} value={funnel.data.screened} />
          <StatTile label={t("funnel_called")} value={funnel.data.called} />
          <StatTile label={t("funnel_booked")} value={funnel.data.booked} />
          <StatTile label={t("funnel_attended")} value={funnel.data.attended} />
        </div>
      )}

      <h2 className="font-semibold">{t("camps_call_list")}</h2>
      {referrals.data?.length === 0 && <EmptyState message={t("camps_none")} />}
      <div className="space-y-2">
        {referrals.data?.map((r) => (
          <Card key={r.id} className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{r.name}</span>
              {r.phone && <span className="text-ink-muted">· {r.phone}</span>}
              {r.risk_level && (
                <span className={`rounded-md border px-2 py-0.5 text-small font-semibold ${RISK_STYLE[r.risk_level]}`}>
                  {t(`risk_${r.risk_level}` as LabelKey)}
                </span>
              )}
              <span className="ml-auto text-small text-ink-muted">{t("camps_attempts", { n: r.attempts })} · {r.stage}</span>
            </div>
            {r.suggested_patient_id && !r.patient_id && (
              <p className="text-small text-ink-muted">{t("camps_suggested", { id: r.suggested_patient_id })}</p>
            )}
            <div className="flex flex-wrap gap-2">
              {OUTCOMES.map((o) => (
                <Button key={o} variant="secondary" disabled={call.isPending}
                  onClick={() => call.mutate({ id: r.id, outcome: o })}>
                  {t(`outcome_${o}` as LabelKey)}
                </Button>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
