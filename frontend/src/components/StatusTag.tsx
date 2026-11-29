import type { RequestStatus, Ticket } from "../api/types";
import { useT, type LabelKey } from "../i18n";

// Neutral grey label: status is information, not an alarm. Alarms use PriorityPill / TimerBadge.
export default function StatusTag({ status }: { status: RequestStatus | Ticket["status"] }) {
  const { t } = useT();
  return (
    <span className="inline-block rounded-full bg-sunken px-2.5 py-0.5 text-small font-medium text-ink-muted">
      {t(`status_${status}` as LabelKey)}
    </span>
  );
}
