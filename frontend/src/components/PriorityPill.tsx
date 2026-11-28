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
    : "bg-petrol-tint text-petrol";
  return (
    <span className={`inline-block rounded-md px-2 py-0.5 text-small font-semibold uppercase tracking-wide ${style}`}>
      {t(priority)}
    </span>
  );
}
