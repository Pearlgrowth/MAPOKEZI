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
      className={`flex flex-col gap-3 rounded-lg border p-5 shadow-panel ${alert ? "border-red/40 bg-red-tint" : "border-line bg-surface"}`}>
      <div className="text-small font-medium text-ink-muted">{label}</div>
      {text == null ? (
        <div className="font-ticket text-display font-extrabold tracking-tight text-ink-muted" aria-label={t("dash_no_data")}>—</div>
      ) : (
        <div className="font-ticket text-display font-extrabold tracking-tight tabular-nums text-ink">
          {text}{unit && <> <span className="text-section font-medium text-ink-muted">{unit}</span></>}
        </div>
      )}
      {alert && <div className="text-small font-semibold text-red"><span aria-hidden>⚠ </span>{alert}</div>}
    </div>
  );
}
