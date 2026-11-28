// Headline numbers for the admin (README 5: "Task improvement" proof). All figures come from the backend;
// anything it can't compute yet shows "—". Numbers for judges must match reports/accuracy.md (README 17).
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import Button from "../components/Button";
import StatTile from "../components/StatTile";
import { useT } from "../i18n";

export default function Dashboard() {
  const { t } = useT();
  const { data, isError, refetch, isFetching } = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard, refetchInterval: 30_000 });

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex items-center gap-4">
        <h1 className="text-title font-semibold">{t("dash_title")}</h1>
        <Button variant="secondary" className="ml-auto" onClick={() => void refetch()} disabled={isFetching}>{t("dash_refresh")}</Button>
      </div>
      {isError && !data && <p role="alert" className="text-red">{t("dash_error")}</p>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <StatTile label={t("dash_waiting")} value={data?.waiting_requests ?? null} />
        <StatTile label={t("dash_to_confirm")} value={data?.median_minutes_to_confirm ?? null} unit={t("unit_min")} />
        <StatTile label={t("dash_dropped")} value={data?.dropped_requests ?? null}
          alert={data && data.dropped_requests > 0 ? t("dash_dropped_alert") : undefined} />
        <StatTile label={t("dash_wait")} value={data?.median_wait_minutes ?? null} unit={t("unit_min")} />
        <StatTile label={t("dash_served")} value={data?.served_per_hour ?? null} decimals={1} />
      </div>
    </div>
  );
}
