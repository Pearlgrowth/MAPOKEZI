import type { Slot } from "../api/types";

// TODO(pearl): closest-to-preference first, keyboard selectable, selected state.
export default function SlotPicker({ slots, onPick }: { slots: Slot[]; onPick: (id: number) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {slots.map((s) => (
        <button key={s.id} onClick={() => onPick(s.id)} className="rounded border px-3 py-1 hover:bg-slate-100">
          {new Date(s.start_at).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" })}
        </button>
      ))}
    </div>
  );
}
