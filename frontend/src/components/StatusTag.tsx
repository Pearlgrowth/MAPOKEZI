import type { RequestStatus, Ticket } from "../api/types";
import { useT, type LabelKey } from "../i18n";

// Neutral grey label: status is information, not an alarm. Alarms use PriorityPill / TimerBadge.
export default function StatusTag({ status }: { status: RequestStatus | Ticket["status"] }) {
  const { t } = useT();
  return (
    <span className="inline-block rounded-md border border-line px-2 py-0.5 text-small text-ink-muted">
      {t(`status_${status}` as LabelKey)}
    </span>
  );
}
