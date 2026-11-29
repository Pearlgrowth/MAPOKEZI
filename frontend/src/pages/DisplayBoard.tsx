// Waiting-room TV (README 8.1 #5). Public on the hospital network, so: ticket codes and room names ONLY.
// Live via WebSocket with polling fallback; newly called tickets flash, chime and are spoken (EN, then SW).
import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { useQueueLive } from "../api/ws";
import { announce, unlockAudio } from "../announce";
import Icon from "../components/Icon";
import Logo from "../components/Logo";
import NowServing from "../components/NowServing";

const FLASH_MS = 5_000;
// Defence in depth: only text shaped like a ticket code is ever rendered, so a name can't reach
// the screen even if the API sends one by mistake.
const CODE = /^[A-Z]{1,2}\d{1,4}$/;

export default function DisplayBoard() {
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
    const id = setInterval(() => setNow(new Date()), 1_000); // live clock: ticks every second
    return () => clearInterval(id);
  }, []);

  const start = () => {
    unlockAudio();
    startedRef.current = true;
    setStarted(true);
    document.documentElement.requestFullscreen?.().catch(() => { /* fullscreen is optional */ });
  };

  return (
    <div className="flex min-h-screen flex-col bg-board text-board-text">
      <header className="flex items-center justify-between gap-8 border-b border-white/10 bg-black/15 px-12 py-5">
        <div className="flex items-center gap-5">
          <Logo size={60} wordmark={false} tone="light" />
          <div>
            <div className="text-[2rem] leading-tight font-semibold tracking-wide uppercase">Guru Nanak Ramgarhia Sikh Hospital</div>
            <div className="text-[1.25rem] text-board-muted">Seva Desk</div>
          </div>
        </div>
        <div className="text-right">
          <div className="font-mono text-[3rem] leading-none font-semibold tabular-nums text-board-code" data-testid="clock">
            {now.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
          </div>
          <div className="mt-1 text-[1.25rem] text-board-muted">
            {now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}
          </div>
        </div>
      </header>

      <div className="flex flex-1 flex-col gap-8 px-12 py-6">
        <section aria-label="Now serving">
          <h2 className="mb-5 flex items-center gap-4 text-[2.5rem] font-semibold">
            <span aria-hidden className="h-10 w-2 rounded-full bg-board-code" />
            Now serving <span className="text-board-muted">/ Sasa ni zamu ya</span>
          </h2>
          {serving.length === 0
            ? <p className="rounded-md border-2 border-dashed border-board-muted/30 px-8 py-12 text-center text-[2.5rem] text-board-muted">Please wait for your number <span className="opacity-70">/ Tafadhali subiri nambari yako</span></p>
            : (
              <div className="grid gap-8 md:grid-cols-2 xl:grid-cols-3">
                {serving.map((n) => <NowServing key={`${n.code}-${n.counter}`} code={n.code} counter={n.counter} flash={flashing.has(n.code)} />)}
              </div>
            )}
        </section>

        <section aria-label="Next" className="mt-auto">
          <h2 className="mb-5 flex items-center gap-4 text-[2.5rem] font-semibold">
            <span aria-hidden className="h-10 w-2 rounded-full bg-board-muted/60" />
            Next <span className="text-board-muted">/ Wanaofuata</span>
          </h2>
          <div className="flex flex-wrap gap-5 font-mono text-[4.5rem] leading-none font-semibold" data-testid="next-up">
            {next.map((c) => <span key={c} className="rounded-md border border-white/15 bg-white/5 px-7 py-4">{c}</span>)}
          </div>
        </section>
      </div>

      <footer className="flex items-center gap-4 border-t border-white/10 bg-black/20 px-12 py-4 text-[1.5rem] text-board-muted">
        <Icon name="volume" size={30} className="text-board-code" />
        <span>Watch this screen or listen for your number <span className="opacity-80">/ Tazama skrini hii au sikiliza nambari yako</span></span>
        <div className="ml-auto flex items-center gap-2 text-small" data-testid="live-state" data-state={live.state}>
          <span className={`size-2.5 rounded-full ${live.state === "live" ? "bg-ok-tint" : "bg-board-code"}`} aria-hidden />
          {live.state === "live" ? "live" : live.state === "polling" ? "polling" : "connecting"}
        </div>
      </footer>

      {!started && (
        <div className="fixed inset-0 flex items-center justify-center bg-board/90">
          <div className="flex flex-col items-center gap-6 text-center">
            <Logo size={72} wordmark={false} tone="light" />
            <button type="button" onClick={start}
              className="rounded-md bg-board-code px-12 py-8 text-[2.5rem] font-semibold text-board shadow-lift transition-transform hover:scale-[1.02]">
              Start board / Washa ubao
            </button>
            <p className="text-[1.25rem] text-board-muted">Click once to turn on sound / Bonyeza mara moja kuwasha sauti</p>
          </div>
        </div>
      )}
    </div>
  );
}
