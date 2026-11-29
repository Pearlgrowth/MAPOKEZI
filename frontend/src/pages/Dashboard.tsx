// Headline numbers for the admin (README 5: "Task improvement" proof). All figures come from the backend;
// anything it can't compute yet shows "—". Numbers for judges must match reports/accuracy.md (README 17).
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth";
import Button from "../components/Button";
import Icon, { type IconName } from "../components/Icon";
import StatTile from "../components/StatTile";
import { useT, type LabelKey } from "../i18n";
import { DISPLAY_LINK_ROLES, navFor } from "../roles";

const SCREENS: Record<string, { icon: IconName; desc: LabelKey }> = {
  "/inbox": { icon: "inbox", desc: "desc_inbox" },
  "/checkin": { icon: "ticket", desc: "desc_checkin" },
  "/counter": { icon: "bell", desc: "desc_counter" },
  "/audit": { icon: "clipboard", desc: "desc_audit" },
  "/results": { icon: "flask", desc: "desc_results" },
  "/camps": { icon: "tent", desc: "desc_camps" },
  "/transfers": { icon: "transfer", desc: "desc_transfers" },
};

function ScreenCard({ icon, title, desc }: { icon: IconName; title: string; desc: string }): ReactNode {
  return (
    <>
      <span className="grid size-10 shrink-0 place-items-center rounded-md bg-petrol-tint text-petrol transition-colors group-hover:bg-petrol group-hover:text-white">
        <Icon name={icon} size={20} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block font-semibold text-ink">{title}</span>
        <span className="block text-small text-ink-muted">{desc}</span>
      </span>
      <Icon name="arrowRight" size={18} className="mt-1 text-ink-muted transition-transform group-hover:translate-x-0.5 group-hover:text-petrol" />
    </>
  );
}

export default function Dashboard() {
  const { t, lang } = useT();
  const { user } = useAuth();
  const { data, isError, refetch, isFetching } = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard, refetchInterval: 30_000 });
  const today = new Date().toLocaleDateString(lang === "sw" ? "sw-KE" : "en-KE", {
    weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Africa/Nairobi",
  });
  const screens = user ? navFor(user.role).filter((n) => SCREENS[n.to]) : [];
  const cardClass = "group flex items-start gap-3 rounded-md border border-line bg-surface p-4 shadow-card transition-[border-color,box-shadow] hover:border-petrol/40 hover:shadow-lift";

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <p className="flex items-center gap-2 text-small font-medium text-ink-muted">
            <Icon name="calendar" size={16} />{today}
          </p>
          <h1 className="mt-1 text-title font-semibold">{t("dash_title")}</h1>
          <p className="text-small text-ink-muted">{t("dash_subtitle")}</p>
        </div>
        <Button variant="secondary" className="ml-auto" onClick={() => void refetch()} disabled={isFetching}>{t("dash_refresh")}</Button>
      </div>
      {isError && !data && <p role="alert" className="text-red">{t("dash_error")}</p>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatTile icon="inbox" label={t("dash_waiting")} value={data?.waiting_requests ?? null} />
        <StatTile icon="hourglass" label={t("dash_to_confirm")} value={data?.median_minutes_to_confirm ?? null} unit={t("unit_min")} />
        <StatTile icon="userX" label={t("dash_dropped")} value={data?.dropped_requests ?? null}
          alert={data && data.dropped_requests > 0 ? t("dash_dropped_alert") : undefined} />
        <StatTile icon="clock" label={t("dash_wait")} value={data?.median_wait_minutes ?? null} unit={t("unit_min")} />
        <StatTile icon="activity" label={t("dash_served")} value={data?.served_per_hour ?? null} decimals={1} />
      </div>

      {screens.length > 0 && (
        <section aria-labelledby="dash-screens" className="space-y-3">
          <h2 id="dash-screens" className="text-section font-semibold">{t("dash_screens")}</h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {screens.map((n) => (
              <Link key={n.to} to={n.to} className={cardClass}>
                <ScreenCard icon={SCREENS[n.to].icon} title={t(n.label)} desc={t(SCREENS[n.to].desc)} />
              </Link>
            ))}
            {user && DISPLAY_LINK_ROLES.includes(user.role) && (
              <a href="/display" target="_blank" rel="noopener noreferrer" className={cardClass}>
                <ScreenCard icon="monitor" title={`${t("nav_display")} ↗`} desc={t("desc_display")} />
              </a>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
