import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import TimerBadge from "../components/TimerBadge";

// TODO(pearl): urgent/check pinned on top, filters, waiting counter, Simulate SMS button (demo).
export default function Inbox() {
  const { data = [], isLoading, error } = useQuery({ queryKey: ["requests"], queryFn: api.listRequests });
  if (isLoading) return <p>Loading…</p>;
  if (error) return <p className="text-red-700">{String(error)}</p>;
  return (
    <div className="space-y-2">
      <h1 className="text-2xl font-semibold">Booking inbox</h1>
      {data.map((r) => (
        <Link key={r.id} to={`/requests/${r.id}`} className="block rounded border bg-white p-3 hover:shadow">
          <div className="flex items-center gap-3 text-sm">
            <TimerBadge minutes={r.age_minutes} colour={r.sla_colour} />
            <span className="uppercase">{r.channel}</span>
            {r.priority !== "normal" && <span className="font-bold text-red-700">{r.priority.toUpperCase()}</span>}
            <span className="text-slate-500">{r.status}</span>
          </div>
          <p className="mt-1">{r.raw_text}</p>
        </Link>
      ))}
    </div>
  );
}
