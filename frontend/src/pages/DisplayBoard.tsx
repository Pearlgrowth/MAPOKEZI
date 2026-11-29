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
      <header className="flex flex-col gap-3 border-b border-white/10 bg-black/15 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-6 lg:gap-8 lg:px-12 lg:py-5">
        <div className="flex items-center gap-3 lg:gap-5">
          <span className="lg:hidden"><Logo size={42} wordmark={false} tone="light" /></span>
          <span className="hidden lg:inline-flex"><Logo size={60} wordmark={false} tone="light" /></span>
          <div className="min-w-0">
            <div className="text-base leading-tight font-semibold tracking-wide uppercase sm:text-xl lg:text-[2rem]">Guru Nanak Ramgarhia Sikh Hospital</div>
            <div className="text-small text-board-muted lg:text-[1.25rem]">Seva Desk</div>
          </div>
        </div>
        <div className="flex items-baseline justify-between gap-4 border-t border-white/10 pt-2 sm:block sm:border-0 sm:pt-0 sm:text-right">
          <div className="font-mono text-2xl leading-none font-semibold tabular-nums text-board-code sm:text-3xl lg:text-[3rem]" data-testid="clock">
            {now.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
          </div>
          <div className="text-small text-board-muted sm:mt-1 lg:text-[1.25rem]">
            {now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })}
          </div>
        </div>
      </header>

      <div className="flex flex-1 flex-col gap-5 px-4 py-4 sm:px-6 lg:gap-8 lg:px-12 lg:py-6">
        <section aria-label="Now serving">
          <h2 className="mb-3 flex flex-wrap items-center gap-2.5 text-xl font-semibold sm:text-2xl lg:mb-5 lg:gap-4 lg:text-[2.5rem]">
            <span aria-hidden className="h-6 w-1.5 rounded-full bg-board-code lg:h-10 lg:w-2" />
            <span>Now serving <span className="text-board-muted">/ Sasa ni zamu ya</span></span>
          </h2>
          {serving.length === 0
            ? <p className="rounded-md border-2 border-dashed border-board-muted/30 px-4 py-8 text-center text-lg text-board-muted sm:text-2xl lg:px-8 lg:py-12 lg:text-[2.5rem]">Please wait for your number <span className="opacity-70">/ Tafadhali subiri nambari yako</span></p>
            : (
              <div className="grid gap-4 sm:gap-6 md:grid-cols-2 lg:gap-8 xl:grid-cols-3">
                {serving.map((n) => <NowServing key={`${n.code}-${n.counter}`} code={n.code} counter={n.counter} flash={flashing.has(n.code)} />)}
              </div>
            )}
        </section>

        <section aria-label="Next" className="mt-auto">
          <h2 className="mb-3 flex flex-wrap items-center gap-2.5 text-xl font-semibold sm:text-2xl lg:mb-5 lg:gap-4 lg:text-[2.5rem]">
            <span aria-hidden className="h-6 w-1.5 rounded-full bg-board-muted/60 lg:h-10 lg:w-2" />
            <span>Next <span className="text-board-muted">/ Wanaofuata</span></span>
          </h2>
          <div className="flex flex-wrap gap-2.5 font-mono text-2xl leading-none font-semibold sm:gap-4 sm:text-4xl lg:gap-5 lg:text-[4.5rem]" data-testid="next-up">
            {next.map((c) => <span key={c} className="rounded-md border border-white/15 bg-white/5 px-4 py-2.5 sm:px-5 sm:py-3 lg:px-7 lg:py-4">{c}</span>)}
          </div>
        </section>
      </div>

      <footer className="flex flex-wrap items-center gap-2 border-t border-white/10 bg-black/20 px-4 py-3 text-small text-board-muted sm:gap-3 sm:text-base lg:flex-nowrap lg:gap-4 lg:px-12 lg:py-4 lg:text-[1.5rem]">
        <Icon name="volume" size={22} className="shrink-0 text-board-code lg:size-[30px]" />
        <span className="min-w-0 flex-1">Watch this screen or listen for your number <span className="opacity-80">/ Tazama skrini hii au sikiliza nambari yako</span></span>
        <div className="ml-auto flex shrink-0 items-center gap-2 text-small" data-testid="live-state" data-state={live.state}>
          <span className={`size-2.5 rounded-full ${live.state === "live" ? "bg-ok-tint" : "bg-board-code"}`} aria-hidden />
          {live.state === "live" ? "live" : live.state === "polling" ? "polling" : "connecting"}
        </div>
      </footer>

      {!started && (
        <div className="fixed inset-0 flex items-center justify-center bg-board/90 p-6">
          <div className="flex max-w-full flex-col items-center gap-5 text-center lg:gap-6">
            <Logo size={64} wordmark={false} tone="light" />
            <button type="button" onClick={start}
              className="rounded-md bg-board-code px-6 py-4 text-xl font-semibold text-board shadow-lift transition-transform hover:scale-[1.02] sm:px-10 sm:py-6 sm:text-3xl lg:px-12 lg:py-8 lg:text-[2.5rem]">
              Start board / Washa ubao
            </button>
            <p className="text-small text-board-muted sm:text-base lg:text-[1.25rem]">Click once to turn on sound / Bonyeza mara moja kuwasha sauti</p>
          </div>
        </div>
      )}
    </div>
  );
}
