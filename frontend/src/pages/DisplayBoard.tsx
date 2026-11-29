// Waiting-room TV (README 8.1 #5). Public on the hospital network, so: ticket codes and room names ONLY.
// Live via WebSocket with polling fallback; newly called tickets flash, chime and are spoken (EN, then SW).
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { useQueueLive } from "../api/ws";
import { announce, unlockAudio } from "../announce";
import NowServing from "../components/NowServing";
import { useTheme } from "../theme";

const FLASH_MS = 5_000;
// Defence in depth: only text shaped like a ticket code is ever rendered, so a name can't reach
// the screen even if the API sends one by mistake.
const CODE = /^[A-Z]{1,2}\d{1,4}$/;

export default function DisplayBoard() {
  useTheme(); // follow theme changes made at the desk (storage event)
  const live = useQueueLive();
  const { data } = useQuery({ queryKey: ["display"], queryFn: api.display, refetchInterval: live.refetchInterval });
  const [started, setStarted] = useState(false);
  const [flashing, setFlashing] = useState<Set<string>>(new Set());
  const [now, setNow] = useState(() => new Date());
  const seen = useRef<Set<string> | null>(null);
  const startedRef = useRef(false);

  const serving = (data?.now_serving ?? []).filter((n) => CODE.test(n.code)).slice(0, 6);
  const next = (data?.next_up ?? []).filter((c) => CODE.test(c)).slice(0, 5);

  // Announce each new call once. A recall changes called_at, so it is announced again.
  // Calls already on screen when the board opens are not announced.
  useEffect(() => {
    if (!data) return;
    const keys = serving.map((n) => `${n.code}|${n.counter}|${n.called_at ?? ""}`);
    if (seen.current === null) { seen.current = new Set(keys); return; }
    const fresh = serving.filter((_, i) => !seen.current!.has(keys[i]));
    keys.forEach((k) => seen.current!.add(k));
    if (fresh.length === 0) return;
    setFlashing((f) => new Set([...f, ...fresh.map((n) => n.code)]));
    setTimeout(() => setFlashing((f) => { const g = new Set(f); fresh.forEach((n) => g.delete(n.code)); return g; }), FLASH_MS);
    if (startedRef.current) fresh.forEach((n) => announce(n.code, n.counter));
  }, [data]); // runs per new data only: `serving` is derived from it

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 15_000);
    return () => clearInterval(id);
  }, []);

  const start = () => {
    unlockAudio();
    startedRef.current = true;
    setStarted(true);
    document.documentElement.requestFullscreen?.().catch(() => { /* fullscreen is optional */ });
  };

  return (
    <div className="flex min-h-screen flex-col gap-12 bg-board px-12 py-9 text-board-text">
      <header className="flex items-center justify-between gap-8 border-b border-white/10 pb-7">
        <div className="flex items-center gap-5">
          <span aria-hidden className="ticket-mark inline-block h-12 w-[4.25rem] rounded-[6px] bg-board-code" />
          <div className="text-[2.25rem] leading-tight font-bold">Guru Nanak Ramgarhia Sikh Hospital</div>
        </div>
        <div className="font-ticket text-[3.5rem] font-bold tabular-nums" data-testid="clock">
          {now.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}
        </div>
      </header>

      <section aria-label="Now serving">
        <h2 className="mb-7 text-[2.75rem] leading-none font-bold">Now serving <span className="font-semibold text-board-muted">· Sasa ni zamu ya</span></h2>
        {serving.length === 0
          ? <p className="rounded-xl border-2 border-dashed border-white/15 px-10 py-14 text-[2.5rem] text-board-muted">Please wait for your number <span className="block opacity-80">Tafadhali subiri nambari yako</span></p>
          : (
            <div className="grid gap-10 md:grid-cols-2 xl:grid-cols-3">
              {serving.map((n) => <NowServing key={`${n.code}-${n.counter}`} code={n.code} counter={n.counter} flash={flashing.has(n.code)} />)}
            </div>
          )}
      </section>

      <section aria-label="Next" className="mt-auto rounded-xl bg-black/20 px-10 py-8">
        <h2 className="mb-5 text-[2.5rem] leading-none font-bold">Next <span className="font-semibold text-board-muted">· Wanaofuata</span></h2>
        <div className="flex flex-wrap gap-x-16 gap-y-4 font-ticket text-[5.5rem] leading-none font-extrabold tabular-nums" data-testid="next-up">
          {next.map((c) => <span key={c}>{c}</span>)}
        </div>
      </section>

      <div className="fixed bottom-3 right-4 flex items-center gap-2 text-small text-board-muted" data-testid="live-state" data-state={live.state}>
        <span className={`size-2.5 rounded-full ${live.state === "live" ? "bg-ok-tint" : "bg-board-code"}`} aria-hidden />
        {live.state === "live" ? "live" : live.state === "polling" ? "polling" : "connecting"}
      </div>

      {!started && (
        <div className="fixed inset-0 flex items-center justify-center bg-board/90">
          <button type="button" onClick={start}
            className="rounded-xl bg-board-code px-14 py-9 text-[2.5rem] font-bold text-board shadow-[0_20px_60px_-15px_var(--color-board-code)]">
            Start board / Washa ubao
          </button>
        </div>
      )}
    </div>
  );
}
