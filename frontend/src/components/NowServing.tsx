// One "now serving" ticket on the TV board. Ticket code and room only, never names.
// A newly called ticket drops in and glows for the flash period: the board's one moment of motion.
import TicketStub from "./TicketStub";

export default function NowServing({ code, counter, flash }: { code: string; counter: string; flash?: boolean }) {
  return (
    <div data-testid="now-serving" data-flash={flash || undefined}>
      <TicketStub key={flash ? "fresh" : "settled"} tone="board" size="xl" fresh={flash} code={code}
        className={flash ? "shadow-[0_0_80px_-10px_var(--color-board-code)]" : ""}
        footer={
          <div className="flex items-baseline gap-4 text-[3.25rem] leading-none font-semibold">
            <span aria-hidden className="text-board-code">→</span>
            <span>{counter}</span>
          </div>
        } />
    </div>
  );
}
