import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export default function Dashboard() {
  const { data, error, isLoading } = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard, refetchInterval: 15000 });
  if (isLoading) return <p>Loading live database metrics…</p>; if (error || !data) return <p role="alert">{String(error)}</p>;
  const cards = [["Waiting requests", data.waiting_requests], ["Median minutes to confirm", data.median_minutes_to_confirm ?? "—"], ["Declined requests", data.dropped_requests], ["Median queue wait (minutes)", data.median_wait_minutes ?? "—"], ["Served per hour", data.served_per_hour?.toFixed(1) ?? "—"]];
  return <section><h1 className="text-2xl font-semibold">Dashboard</h1><p className="mt-1 text-sm text-slate-600">Live database metrics. Synthetic replay evidence is reported separately.</p><div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{cards.map(([label,value]) => <article key={label} className="rounded border bg-white p-5"><p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-3xl font-semibold">{value}</p></article>)}</div></section>;
}
