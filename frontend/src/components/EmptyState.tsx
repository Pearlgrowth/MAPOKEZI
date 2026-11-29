import type { ReactNode } from "react";
import Icon from "./Icon";

// One line of text and at most one action. Used by every list when it has nothing to show.
export default function EmptyState({ message, action }: { message: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-md border border-dashed border-line bg-surface/60 px-6 py-12 text-center text-ink-muted">
      <span className="grid size-12 place-items-center rounded-full bg-petrol-tint text-petrol">
        <Icon name="check" size={22} />
      </span>
      <p>{message}</p>
      {action}
    </div>
  );
}
