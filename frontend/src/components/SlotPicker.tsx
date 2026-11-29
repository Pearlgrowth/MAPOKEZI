// Free slots grouped by day, closest to the patient's preference first.
// Native radio buttons: Tab into the group, arrow keys move, Space selects. Picking a slot books nothing.
import type { Slot } from "../api/types";
import { useT } from "../i18n";

type Window = "morning" | "afternoon" | "evening" | null;
const WINDOW_HOUR = { morning: 10, afternoon: 14, evening: 18 } as const;

/** Sort by distance from the preferred day/time; no preference = earliest first. */
export function sortByPreference(slots: Slot[], date: string | null, window: Window): Slot[] {
  if (!date) return [...slots].sort((a, b) => a.start_at.localeCompare(b.start_at));
  const target = new Date(`${date}T${String(window ? WINDOW_HOUR[window] : 9).padStart(2, "0")}:00:00`).getTime();
  const dist = (s: Slot) => Math.abs(new Date(s.start_at).getTime() - target);
  return [...slots].sort((a, b) => dist(a) - dist(b) || a.start_at.localeCompare(b.start_at));
}

interface Props {
  slots: Slot[];
  selected: number | null;
  onSelect: (id: number) => void;
  preferredDate: string | null;
  preferredWindow: Window;
  disabled?: boolean;
}

export default function SlotPicker({ slots, selected, onSelect, preferredDate, preferredWindow, disabled }: Props) {
  const { t, lang } = useT();
  const locale = lang === "sw" ? "sw-KE" : "en-KE";
  const ordered = sortByPreference(slots, preferredDate, preferredWindow);

  // Group by day, keeping the preference order of the days' first slots.
  const days = new Map<string, Slot[]>();
  for (const s of ordered) {
    const day = s.start_at.slice(0, 10);
    days.set(day, [...(days.get(day) ?? []), s]);
  }

  return (
    <fieldset className="space-y-4" disabled={disabled}>
      <legend className="sr-only">{t("slots_title")}</legend>
      {[...days].map(([day, list]) => (
        <div key={day}>
          <div className="mb-2 text-small font-semibold text-ink-muted">
            {new Date(`${day}T12:00:00`).toLocaleDateString(locale, { weekday: "short", day: "numeric", month: "short" })}
          </div>
          <div className="flex flex-wrap gap-2">
            {list.map((s) => (
              <label key={s.id}
                className="cursor-pointer rounded-md border border-line-strong bg-surface px-3.5 py-2 font-ticket text-section font-bold tabular-nums transition-colors hover:border-brand hover:bg-brand-tint has-checked:border-brand has-checked:bg-brand has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-brand has-disabled:cursor-not-allowed has-disabled:opacity-50">
                <input type="radio" name="slot" value={s.id} checked={selected === s.id} onChange={() => onSelect(s.id)} className="sr-only" />
                {new Date(s.start_at).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", hour12: false })}
                <span className="sr-only">, {s.doctor}</span>
              </label>
            ))}
          </div>
        </div>
      ))}
    </fieldset>
  );
}
