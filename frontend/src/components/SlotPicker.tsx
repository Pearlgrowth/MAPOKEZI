import type { Slot } from "../api/types";

// TODO(pearl): closest-to-preference first, keyboard selectable, selected state.
export default function SlotPicker({ slots, onPick, selectedId }: { slots: Slot[]; onPick: (id: number) => void; selectedId?: number | null }) {
  return (
    <div className="flex flex-wrap gap-2">
      {slots.map((s) => (
        <button key={s.id} aria-pressed={selectedId === s.id} onClick={() => onPick(s.id)} className={`rounded border px-3 py-2 hover:bg-slate-100 ${selectedId === s.id ? "border-blue-700 bg-blue-50 ring-2 ring-blue-200" : ""}`}>
          {new Date(s.start_at).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" })}
        </button>
      ))}
    </div>
  );
}
