// Audit log (admin only, README 15): insert-only trail of every staff action, filterable by type and date.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import AuditTable from "../components/AuditTable";
import EmptyState from "../components/EmptyState";
import { useT } from "../i18n";

const ENTITIES = ["request", "ticket", "staff"] as const;

export default function AuditLog() {
  const { t } = useT();
  const [entity, setEntity] = useState("");
  const [from, setFrom] = useState("");
  const { data = [], isLoading, isError } = useQuery({
    queryKey: ["audit", entity, from],
    // `from` is a local date; send the start of that day as ISO so the backend filter is unambiguous
    queryFn: () => api.audit({ entity: entity || undefined, from: from ? new Date(`${from}T00:00:00`).toISOString() : undefined }),
    refetchInterval: 15_000,
  });

  return (
    <div className="max-w-6xl space-y-4">
      <div>
        <h1 className="text-title font-bold">{t("audit_title")}</h1>
        <p className="text-small text-ink-muted">{t("audit_hint")}</p>
      </div>
      <div className="flex flex-wrap items-end gap-4">
        <label className="flex flex-col gap-1">
          <span className="text-small font-medium text-ink-muted">{t("audit_entity")}</span>
          <select value={entity} onChange={(e) => setEntity(e.target.value)} className="min-h-11 rounded-md border border-line-strong bg-surface px-3">
            <option value="">{t("audit_all")}</option>
            {ENTITIES.map((x) => <option key={x} value={x}>{t(`entity_${x}`)}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-small font-medium text-ink-muted">{t("audit_from")}</span>
          <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} className="min-h-11 rounded-md border border-line-strong bg-surface px-3" />
        </label>
      </div>
      {isLoading ? <p className="text-ink-muted">{t("loading")}</p>
        : isError ? <p role="alert" className="text-red">{t("action_failed")}</p>
        : data.length === 0 ? <EmptyState message={t("audit_empty")} />
        : <AuditTable rows={data} />}
    </div>
  );
}
