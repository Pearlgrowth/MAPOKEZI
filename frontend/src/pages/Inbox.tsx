// Booking inbox (README 7). Every open request stays visible, with its age, until staff act on it.
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { RequestStatus, RequestSummary } from "../api/types";
import EmptyState from "../components/EmptyState";
import Icon, { type IconName } from "../components/Icon";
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
const CHANNEL_ICONS: Record<string, IconName> = { sms: "message", web: "globe", phone: "phone", simulated: "zap" };

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" aria-pressed={active} onClick={onClick}
      className={`min-h-9 rounded-md border px-3 text-small font-medium ${active ? "border-petrol bg-petrol text-white" : "border-line bg-surface text-ink hover:bg-petrol-tint"}`}>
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
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h1 className="text-title font-semibold">{t("inbox_title")}</h1>
        <p className="flex flex-wrap items-center gap-2 text-small font-semibold" aria-live="polite">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-petrol-tint px-3 py-1 text-petrol">
            <Icon name="clock" size={15} />{t("inbox_waiting", { n: open.length })}
          </span>
          {overdue > 0 && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-red-tint px-3 py-1 text-red">
              <Icon name="alert" size={15} />{t("inbox_over", { n: overdue })}
            </span>
          )}
        </p>
        {health?.demo_mode && <SimulateSms />}
      </div>

      <div role="group" aria-label={t("inbox_filters")} className="flex flex-wrap gap-2">
        {VIEWS.map((v) => <Chip key={v.id} active={view === v.id} onClick={() => setView(v.id)}>{t(v.label)}</Chip>)}
        <span className="mx-2 hidden w-px self-stretch bg-line sm:block" aria-hidden />
        {CHANNELS.map((c) => (
          <Chip key={c} active={channel === c} onClick={() => setChannel(c)}>{t(`channel_${c}` as LabelKey)}</Chip>
        ))}
      </div>

      {isLoading ? <p className="text-ink-muted">{t("loading")}</p>
        : isError && data.length === 0 ? <p role="alert" className="text-red">{t("inbox_error")}</p>
        : rows.length === 0 ? <EmptyState message={t("inbox_empty")} />
        : (
          <ul className="divide-y divide-line overflow-hidden rounded-md border border-line bg-surface shadow-card">
            {rows.map((r) => (
              <li key={r.id}>
                <Link to={`/requests/${r.id}`} data-testid="inbox-row"
                  className={`flex flex-wrap items-center gap-x-2.5 gap-y-1.5 border-l-4 px-3.5 py-3 transition-colors hover:bg-petrol-tint/50 focus-visible:bg-petrol-tint/50 md:grid md:grid-cols-[7rem_5.5rem_7rem_1fr_auto] md:gap-3 md:px-4 md:py-3.5 ${edge[r.priority]}`}>
                  <span><PriorityPill priority={r.priority} /></span>
                  <TimerBadge minutes={r.age_minutes} colour={r.sla_colour} />
                  <span className="flex min-w-0 items-center gap-1.5 text-small uppercase text-ink-muted">
                    <Icon name={CHANNEL_ICONS[r.channel] ?? "message"} size={15} />
                    <span className="truncate">{t(`channel_${r.channel}` as LabelKey)}</span>
                  </span>
                  {/* Patient text rendered as plain text (React escapes it). */}
                  <span className="order-last basis-full text-body line-clamp-2 md:order-none md:basis-auto md:line-clamp-none md:truncate">{r.raw_text}</span>
                  <span className="ml-auto md:ml-0"><StatusTag status={r.status} /></span>
                </Link>
              </li>
            ))}
          </ul>
        )}
    </div>
  );
}
