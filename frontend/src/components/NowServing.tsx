// One "now serving" card on the TV board. Ticket code and room only, never names.
export default function NowServing({ code, counter, flash }: { code: string; counter: string; flash?: boolean }) {
  return (
    <div data-testid="now-serving" data-flash={flash || undefined}
      className={`relative overflow-hidden rounded-md border-2 px-4 pt-6 pb-4 text-center transition-colors lg:px-8 lg:pt-8 lg:pb-6 ${flash ? "border-board-code bg-board-code/15 motion-safe:animate-pulse" : "border-board-muted/30 bg-white/5"}`}>
      <span aria-hidden className="absolute inset-x-0 top-0 h-2 bg-board-code" />
      <div className="font-mono text-[3.75rem] leading-none font-bold text-board-code sm:text-[5rem] lg:text-code-xl">{code}</div>
      <div className="mx-auto my-3 h-px w-2/3 bg-white/15 lg:my-4" aria-hidden />
      <div className="text-2xl leading-none font-semibold sm:text-4xl lg:text-[3.5rem]">→ {counter}</div>
    </div>
  );
}
