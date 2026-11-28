import type { SlaColour } from "../api/types";

const styles: Record<SlaColour, string> = {
  green: "bg-green-100 text-green-800",
  amber: "bg-amber-100 text-amber-800",
  red: "bg-red-100 text-red-800",
};

// TODO(pearl): live ticking age; colour comes from the API (config/sla.yaml), not computed here.
export default function TimerBadge({ minutes, colour }: { minutes: number; colour: SlaColour }) {
  return <span className={`rounded px-2 py-0.5 text-sm font-medium ${styles[colour]}`}>{minutes} min</span>;
}
