import { useEffect, useState } from "react";
import type { SlaColour } from "../api/types";
import { useT } from "../i18n";

const styles: Record<SlaColour, string> = {
  green: "bg-ok-tint text-ok",
  amber: "bg-amber-tint text-amber",
  red: "bg-red-tint text-red",
};

/**
 * Age of a request. `minutes` is the age the API reported when the data was fetched;
 * the badge keeps counting from there. The colour always comes from the API (config/sla.yaml),
 * it is never computed here, so it updates on the next refetch.
 */
export default function TimerBadge({ minutes, colour }: { minutes: number; colour: SlaColour }) {
  const { t } = useT();
  const [mountedAt] = useState(() => Date.now());
  const [now, setNow] = useState(mountedAt);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(id);
  }, []);
  const age = minutes + Math.floor((now - mountedAt) / 60_000);
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 font-mono text-small font-semibold tabular-nums ${styles[colour]}`}
      title={`${age} ${t("minutes_waiting")}`}
    >
      <span aria-hidden className="size-1.5 rounded-full bg-current" />
      {age} {t("minutes")}
    </span>
  );
}
