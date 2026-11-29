// The queue ticket as a shape: notched edges and a perforation, like the paper slip a patient holds.
// It is the one bold element in the UI; use it only where a ticket code is the point of the screen.
// Shows a ticket code and a room or clinic: never a patient name.
import type { ReactNode } from "react";

type Tone = "paper" | "brand" | "board";

const tones: Record<Tone, string> = {
  paper: "bg-surface text-ink border border-line-strong", // desk screens
  brand: "bg-brand text-white",                            // the ticket being served
  board: "bg-board-raised text-board-text",                // waiting-room TV
};
const codeTone: Record<Tone, string> = { paper: "text-brand", brand: "text-ticket", board: "text-board-code" };

interface Props {
  code: string;
  /** Under the perforation: room, clinic or wait. */
  footer?: ReactNode;
  /** Above the code, e.g. "Now serving". */
  label?: ReactNode;
  tone?: Tone;
  size?: "md" | "lg" | "xl";
  className?: string;
  /** Newly called on the board: drops in once and glows. */
  fresh?: boolean;
  testId?: string;
  /** Test id for the code element itself. */
  codeTestId?: string;
}

const codeSize = { md: "text-[3.25rem]", lg: "text-[5rem]", xl: "text-code-xl" };
/** Footer height per size; the notches and perforation sit exactly on its top edge. */
const footerH = { md: "3.5rem", lg: "4.25rem", xl: "7rem" };

export default function TicketStub({ code, footer, label, tone = "paper", size = "lg", className = "", fresh, testId, codeTestId }: Props) {
  return (
    <div
      data-testid={testId}
      data-fresh={fresh || undefined}
      className={`ticket-stub relative flex flex-col rounded-xl ${tones[tone]} ${fresh ? "motion-safe:animate-ticket-in ring-4 ring-board-code" : ""} ${className}`}
      style={{ ["--perf" as string]: footer ? `calc(100% - ${footerH[size]})` : "200%" }}
    >
      <div className="flex flex-1 flex-col justify-center gap-3 px-7 pt-6 pb-5">
        {label && <div className="text-small font-medium opacity-80">{label}</div>}
        <div data-testid={codeTestId} className={`font-ticket font-extrabold leading-[0.85] tracking-tight tabular-nums ${codeSize[size]} ${codeTone[tone]}`}>{code}</div>
      </div>
      {footer && (
        <>
          <span aria-hidden className="perforation" />
          <div className="flex items-center px-7" style={{ height: footerH[size] }}>{footer}</div>
        </>
      )}
    </div>
  );
}
