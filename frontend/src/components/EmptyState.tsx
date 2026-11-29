import type { ReactNode } from "react";

// One line of text and at most one action. Used by every list when it has nothing to show.
export default function EmptyState({ message, action }: { message: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-line-strong bg-surface/60 px-6 py-12 text-center text-ink-muted">
      <p>{message}</p>
      {action}
    </div>
  );
}
