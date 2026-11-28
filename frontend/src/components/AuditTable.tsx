// Read-only audit table: who, what, which item, when, details. No edit or delete controls, ever.
import type { AuditEntry } from "../api/types";
import { useT, type LabelKey } from "../i18n";

/** Details as short "key: value" text. Rendered as plain text (React escapes it). */
function detailsText(d: AuditEntry["details"]): string {
  if (!d) return "";
  return Object.entries(d).map(([k, v]) => `${k}: ${typeof v === "object" && v !== null ? JSON.stringify(v) : String(v)}`).join(" · ");
}

export default function AuditTable({ rows }: { rows: AuditEntry[] }) {
  const { t, lang } = useT();
  const locale = lang === "sw" ? "sw-KE" : "en-KE";
  return (
    <div className="overflow-x-auto rounded-md border border-line bg-surface">
      <table className="w-full text-left">
        <thead className="border-b border-line bg-paper text-small text-ink-muted">
          <tr>
            {(["audit_when", "audit_staff", "audit_action", "audit_item", "audit_details"] as const).map((h) => (
              <th key={h} scope="col" className="px-4 py-2 font-medium">{t(h)}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((a) => {
            const details = detailsText(a.details);
            return (
              <tr key={a.id} data-testid="audit-row">
                <td className="whitespace-nowrap px-4 py-2 font-mono text-small tabular-nums">
                  {new Date(a.at).toLocaleString(locale, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false })}
                </td>
                <td className="px-4 py-2">{a.staff ?? <span className="text-ink-muted">{t("audit_system")}</span>}</td>
                <td className="px-4 py-2 font-medium">{a.action}</td>
                <td className="whitespace-nowrap px-4 py-2">{t(`entity_${a.entity}` as LabelKey)} <span className="font-mono">{a.entity_id}</span></td>
                <td className="max-w-md truncate px-4 py-2 text-small text-ink-muted" title={details}>{details}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
