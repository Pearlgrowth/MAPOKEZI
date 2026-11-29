// Booking inbox (README 7). Every open request stays visible, with its age, until staff act on it.
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { RequestStatus, RequestSummary } from "../api/types";
import EmptyState from "../components/EmptyState";
import PriorityPill from "../components/PriorityPill";
import SimulateSms from "../components/SimulateSms";
import StatusTag from "../components/StatusTag";
import TimerBadge from "../components/TimerBadge";
import { useT, type LabelKey } from "../i18n";

const OPEN: RequestStatus[] = ["new", "urgent", "drafted", "needs_manual"];

type View = "open" | "urgent" | "check" | "manual" | "closed";
const VIEWS: { id: View; label: LabelKey; match: (r: RequestSummary) => boolean }[] = [
  { id: "open", label: "filter_open", match: (r) => OPEN.includes(r.status) },
  { id: "urgent", label: "filter_urgent", match: (r) => OPEN.includes(r.status) && r.priority === "urgent" },
  { id: "check", label: "filter_check", match: (r) => OPEN.includes(r.status) && r.priority === "check" },
  { id: "manual", label: "filter_manual", match: (r) => r.status === "needs_manual" },
  { id: "closed", label: "filter_closed", match: (r) => !OPEN.includes(r.status) },
];
const CHANNELS = ["all", "sms", "web", "phone", "simulated"] as const;
type Channel = (typeof CHANNELS)[number];

const rank = { urgent: 0, check: 1, normal: 2 } as const;
/** Urgent first, then check, then oldest first. Pinned rows never sink below normal ones. */
const byPinnedThenOldest = (a: RequestSummary, b: RequestSummary) =>
  rank[a.priority] - rank[b.priority] || b.age_minutes - a.age_minutes;

const edge = { urgent: "border-l-urgent", check: "border-l-amber", normal: "border-l-transparent" } as const;

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" aria-pressed={active} onClick={onClick}
      className={`min-h-9 rounded-full px-3.5 text-small font-semibold transition-colors ${active ? "bg-ink text-white" : "bg-surface text-ink-muted ring-1 ring-line hover:text-ink hover:ring-line-strong"}`}>
      {children}
    </button>
  );
}

export default function Inbox() {
  const { t } = useT();
  const [view, setView] = useState<View>("open");
  const [channel, setChannel] = useState<Channel>("all");

  // Refetch so SLA colours (computed by the backend from config/sla.yaml) stay current.
  const { data = [], isLoading, isError } = useQuery({ queryKey: ["requests"], queryFn: api.listRequests, refetchInterval: 15_000 });
  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.health, staleTime: 60_000 });

  const open = data.filter((r) => OPEN.includes(r.status));
  const overdue = open.filter((r) => r.sla_colour === "red").length;
  const match = VIEWS.find((v) => v.id === view)!.match;
  const rows = useMemo(
    () => data.filter((r) => match(r) && (channel === "all" || r.channel === channel)).sort(byPinnedThenOldest),
    [data, match, channel],
  );

  return (
    <div className="max-w-6xl space-y-5">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div>
          <h1 className="text-title font-bold">{t("inbox_title")}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-ink-muted" aria-live="polite">
            <span className="font-semibold text-ink">{t("inbox_waiting", { n: open.length })}</span>
            {overdue > 0 && <span className="rounded-full bg-red-tint px-2.5 py-0.5 text-small font-semibold text-red">{t("inbox_over", { n: overdue })}</span>}
          </p>
        </div>
        {health?.demo_mode && <div className="ml-auto"><SimulateSms /></div>}
      </div>

      <div role="group" aria-label={t("inbox_filters")} className="flex flex-wrap gap-2">
        {VIEWS.map((v) => <Chip key={v.id} active={view === v.id} onClick={() => setView(v.id)}>{t(v.label)}</Chip>)}
        <span className="mx-1.5 w-px self-stretch bg-line-strong" aria-hidden />
        {CHANNELS.map((c) => (
          <Chip key={c} active={channel === c} onClick={() => setChannel(c)}>{t(`channel_${c}` as LabelKey)}</Chip>
        ))}
      </div>

      {isLoading ? <p className="text-ink-muted">{t("loading")}</p>
        : isError && data.length === 0 ? <p role="alert" className="text-red">{t("inbox_error")}</p>
        : rows.length === 0 ? <EmptyState message={t("inbox_empty")} />
        : (
          <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface shadow-panel">
            {rows.map((r) => (
              <li key={r.id}>
                <Link to={`/requests/${r.id}`} data-testid="inbox-row"
                  className={`group grid grid-cols-[6.5rem_6.5rem_5.5rem_1fr_auto] items-center gap-4 border-l-4 py-3.5 pr-4 pl-4 transition-colors hover:bg-brand-tint/60 focus-visible:bg-brand-tint/60 ${edge[r.priority]} ${r.priority === "urgent" ? "bg-red-tint/40" : ""}`}>
                  <span><PriorityPill priority={r.priority} /></span>
                  <TimerBadge minutes={r.age_minutes} colour={r.sla_colour} />
                  <span className="text-small font-medium text-ink-muted">{t(`channel_${r.channel}` as LabelKey)}</span>
                  {/* Patient text rendered as plain text (React escapes it). */}
                  <span className="truncate group-hover:text-brand-dark">{r.raw_text}</span>
                  <StatusTag status={r.status} />
                </Link>
              </li>
            ))}
          </ul>
        )}
    </div>
  );
}
