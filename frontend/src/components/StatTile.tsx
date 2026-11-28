// One headline number (dataviz skill: stat tile = label · value). Sans semibold, proportional figures.
// No data shows "—" with an accessible "No data yet": never a made-up number.
// `alert` is the only status colour use: it comes with an icon and a text label, never colour alone.
import { useT } from "../i18n";

interface Props { label: string; value: number | null; unit?: string; decimals?: number; alert?: string }

export default function StatTile({ label, value, unit, decimals = 0, alert }: Props) {
  const { t, lang } = useT();
  const text = value == null ? null : value.toLocaleString(lang === "sw" ? "sw-KE" : "en-KE", { maximumFractionDigits: decimals });
  return (
    <div role="group" aria-label={label} data-testid="stat-tile"
      className={`flex flex-col gap-2 rounded-md border bg-surface p-5 ${alert ? "border-red bg-red-tint" : "border-line"}`}>
      <div className="text-small font-medium text-ink-muted">{label}</div>
      {text == null ? (
        <div className="text-[2.5rem] leading-none font-semibold text-ink-muted" aria-label={t("dash_no_data")}>—</div>
      ) : (
        <div className="text-[2.5rem] leading-none font-semibold text-ink">
          {text}{unit && <> <span className="text-section font-medium text-ink-muted">{unit}</span></>}
        </div>
      )}
      {alert && <div className="text-small font-semibold text-red"><span aria-hidden>⚠ </span>{alert}</div>}
    </div>
  );
}
