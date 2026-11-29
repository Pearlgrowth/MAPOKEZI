// One "now serving" card on the TV board. Ticket code and room only, never names.
export default function NowServing({ code, counter, flash }: { code: string; counter: string; flash?: boolean }) {
  return (
    <div data-testid="now-serving" data-flash={flash || undefined}
      className={`relative overflow-hidden rounded-md border-2 px-8 pt-8 pb-6 text-center transition-colors ${flash ? "border-board-code bg-board-code/15 motion-safe:animate-pulse" : "border-board-muted/30 bg-white/5"}`}>
      <span aria-hidden className="absolute inset-x-0 top-0 h-2 bg-board-code" />
      <div className="font-mono text-code-xl font-bold text-board-code">{code}</div>
      <div className="mx-auto my-4 h-px w-2/3 bg-white/15" aria-hidden />
      <div className="text-[3.5rem] leading-none font-semibold">→ {counter}</div>
    </div>
  );
}
