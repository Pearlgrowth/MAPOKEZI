import { useT } from "../i18n";

// Covers request priority (normal/check/urgent) and ticket priority (normal/priority/urgent).
// Normal shows nothing, so colour only appears when staff need to act.
export type AnyPriority = "normal" | "check" | "priority" | "urgent";

export default function PriorityPill({ priority }: { priority: AnyPriority }) {
  const { t } = useT();
  if (priority === "normal") return null;
  const style =
    priority === "urgent" ? "bg-urgent text-white"
    : priority === "check" ? "bg-amber-tint text-amber"
    : "bg-brand-tint text-brand";
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-small font-bold uppercase tracking-wide ${style}`}>
      {priority === "urgent" && <span aria-hidden className="size-1.5 rounded-full bg-white motion-safe:animate-pulse" />}
      {t(priority)}
    </span>
  );
}
