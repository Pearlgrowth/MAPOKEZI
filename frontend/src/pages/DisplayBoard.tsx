import { useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import NowServing from "../components/NowServing";
import { connectQueue } from "../api/ws";

// Full-screen waiting-room TV. Ticket codes ONLY.
// TODO(pearl): live updates via api/ws.ts instead of polling; chime + spoken announcement.
export default function DisplayBoard() {
  const client = useQueryClient();
  const { data } = useQuery({ queryKey: ["display"], queryFn: api.display, refetchInterval: 3000 });
  useEffect(() => {
    const close = connectQueue(() => { void client.invalidateQueries({ queryKey: ["display"] }); });
    return close;
  }, [client]);
  return (
    <div className="flex min-h-screen flex-col gap-8 bg-slate-900 p-10 text-white">
      <div className="grid gap-6 md:grid-cols-2">
        {data?.now_serving.map((n) => <NowServing key={n.code} code={n.code} counter={n.counter} />)}
      </div>
      <div>
        <div className="text-2xl">Next / Wanaofuata</div>
        <div className="mt-2 flex gap-6 text-5xl font-semibold">
          {data?.next_up.slice(0, 5).map((c) => <span key={c}>{c}</span>)}
        </div>
      </div>
    </div>
  );
}
