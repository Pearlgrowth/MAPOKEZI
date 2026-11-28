// One "now serving" card on the TV board. Ticket code and room only, never names.
export default function NowServing({ code, counter, flash }: { code: string; counter: string; flash?: boolean }) {
  return (
    <div data-testid="now-serving" data-flash={flash || undefined}
      className={`rounded-md border-2 p-8 text-center transition-colors ${flash ? "border-board-code bg-board-code/15 motion-safe:animate-pulse" : "border-board-muted/30 bg-white/5"}`}>
      <div className="font-mono text-code-xl font-bold text-board-code">{code}</div>
      <div className="mt-4 text-[3.5rem] leading-none font-semibold">→ {counter}</div>
    </div>
  );
}
