import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Ticket } from "../api/types";

export default function Counter() {
  const [counter, setCounter] = useState(3); const [lane, setLane] = useState("DIAB"); const [active, setActive] = useState<Ticket | null>(null); const [error, setError] = useState(""); const client = useQueryClient();
  const queue = useQuery({ queryKey: ["queue", lane], queryFn: () => api.queue(lane), refetchInterval: 3000 });
  const call = useMutation({ mutationFn: () => api.callNext(counter), onSuccess: (value) => { setActive(value); setError(value ? "" : "No patients are waiting."); void client.invalidateQueries({ queryKey: ["queue"] }); }, onError: (e) => setError(String(e)) });
  const action = useMutation({ mutationFn: (kind: "recall" | "skip" | "start" | "done") => api.ticketAction(active!.id, kind), onSuccess: (value) => { setActive(value.status === "done" || value.status === "no_show" || value.status === "waiting" ? null : value); setError(""); void client.invalidateQueries({ queryKey: ["queue"] }); }, onError: (e) => setError(String(e)) });
  return <section className="space-y-5"><h1 className="text-2xl font-semibold">Counter</h1><div className="flex flex-wrap gap-3"><label>Counter<select value={counter} onChange={(e) => setCounter(Number(e.target.value))} className="ml-2 rounded border p-2">{[[1,"Room A1"],[2,"Room A2"],[3,"Room D1"],[4,"Room D2"],[5,"Room H1"],[6,"Room M1"]].map(([id,label]) => <option key={id} value={id}>{label}</option>)}</select></label><label>Lane<select value={lane} onChange={(e) => setLane(e.target.value)} className="ml-2 rounded border p-2">{["GOPD","DIAB","HTN","ANC"].map((x) => <option key={x}>{x}</option>)}</select></label><button onClick={() => call.mutate()} disabled={call.isPending} className="rounded bg-blue-900 px-4 py-2 text-white">Call next</button></div>
    {error && <p role="status">{error}</p>}{active && <div className="rounded-xl border bg-white p-6"><div className="text-sm uppercase text-slate-500">Now serving</div><div className="my-3 text-6xl font-bold">{active.display_code}</div><div className="flex flex-wrap gap-2">{(["recall","skip","start","done"] as const).map((kind) => <button key={kind} onClick={() => action.mutate(kind)} disabled={action.isPending} className="rounded border px-4 py-2 capitalize">{kind}</button>)}</div></div>}
    <div><h2 className="font-semibold">Waiting list</h2><ul className="mt-2 flex flex-wrap gap-2">{queue.data?.map((t) => <li key={t.id} className="rounded border bg-white px-4 py-2 font-semibold">{t.display_code} <span className="text-xs font-normal text-slate-500">{t.priority}</span></li>)}</ul></div>
  </section>;
}
