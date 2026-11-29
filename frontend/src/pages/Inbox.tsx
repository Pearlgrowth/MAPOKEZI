import { FormEvent, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import TimerBadge from "../components/TimerBadge";

// TODO(pearl): urgent/check pinned on top, filters, waiting counter, Simulate SMS button (demo).
export default function Inbox() {
  const [filter, setFilter] = useState("all");
  const [fromPhone, setFromPhone] = useState("0712345678");
  const [smsText, setSmsText] = useState("Habari, nataka kliniki ya sukari Jumanne 1 Desemba 2026 asubuhi. Naitwa Wanjiru, 0712 345 678");
  const [actionError, setActionError] = useState("");
  const queryClient = useQueryClient();
  const { data = [], isLoading, error } = useQuery({ queryKey: ["requests"], queryFn: api.listRequests });
  async function simulate(event: FormEvent) {
    event.preventDefault(); setActionError("");
    try { await api.simulateSms(fromPhone, smsText); await queryClient.invalidateQueries({ queryKey: ["requests"] }); }
    catch (e) { setActionError(String(e)); }
  }
  if (isLoading) return <p>Loading…</p>;
  if (error) return <p className="text-red-700">{String(error)}</p>;
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-3"><h1 className="text-2xl font-semibold">Booking inbox <span className="text-base text-slate-500">({data.length} waiting)</span></h1>
        <label className="text-sm">Filter <select className="ml-2 rounded border p-2" value={filter} onChange={(e) => setFilter(e.target.value)}><option value="all">All</option><option value="urgent">Urgent</option><option value="check">Check</option><option value="normal">Normal</option></select></label>
      </div>
      <form onSubmit={simulate} className="grid gap-2 rounded border bg-white p-3 md:grid-cols-[180px_1fr_auto]">
        <input aria-label="Simulated sender phone" value={fromPhone} onChange={(e) => setFromPhone(e.target.value)} className="rounded border p-2" />
        <input aria-label="Simulated SMS text" value={smsText} onChange={(e) => setSmsText(e.target.value)} className="rounded border p-2" />
        <button className="rounded bg-blue-800 px-4 py-2 text-white">Simulate SMS</button>
        {actionError && <p className="text-red-700">{actionError}</p>}
      </form>
      {data.filter((r) => filter === "all" || r.priority === filter).map((r) => (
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
