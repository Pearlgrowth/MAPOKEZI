import type { Ticket } from "../api/types";
import type { Lang } from "../i18n";

// The printed ticket for a 58 or 80 mm receipt printer (print rules in index.css).
// Ticket code only, no name: tickets get dropped and picked up by other people.
// The ticket's language is the patient's, which may differ from the receptionist's screen.
// Inclusive wording: the board shows AND speaks each number, so the ticket says both, shows how the
// number will sound (same spelling as announce.ts), and points to a person for help.
const TEXT = {
  en: {
    hospital: "Guru Nanak Ramgarhia Sikh Hospital", position: "Position", wait: "About {n} min",
    watch: "Watch the screen or listen for your number to be called.", hear: "You will hear", help: "Need help? Ask at reception.",
  },
  sw: {
    hospital: "Hospitali ya Guru Nanak Ramgarhia Sikh", position: "Nafasi", wait: "Takriban dakika {n}",
    watch: "Angalia skrini au sikiliza nambari yako ikiitwa.", hear: "Utasikia", help: "Unahitaji msaada? Uliza mapokezi.",
  },
} as const;

interface Props { ticket: Ticket; laneName: string; issuedAt: Date; lang: Lang; paper: "58" | "80" }

export default function TicketPrint({ ticket, laneName, issuedAt, lang, paper }: Props) {
  const tx = TEXT[lang];
  return (
    <div className="ticket-print mx-auto space-y-1 rounded-md border border-line bg-white p-4 text-center text-black shadow-lift"
      data-paper={paper} style={{ width: paper === "58" ? "48mm" : "72mm" }}>
      <div className="text-small font-semibold uppercase">{tx.hospital}</div>
      <div className="py-1 font-ticket text-[3.5rem] leading-none font-extrabold tabular-nums">{ticket.display_code}</div>
      <div className="font-medium">{laneName}</div>
      {ticket.position != null && <div>{tx.position}: {ticket.position}</div>}
      {ticket.wait_estimate_minutes != null && <div>{tx.wait.replace("{n}", String(ticket.wait_estimate_minutes))}</div>}
      <div className="pt-1 text-small">{tx.watch}</div>
      <div className="text-small">{tx.hear}: <span className="font-mono font-semibold">“{ticket.display_code.split("").join(" ")}”</span></div>
      <div className="text-small">{tx.help}</div>
      <div className="font-mono text-small">
        {issuedAt.toLocaleString(lang === "sw" ? "sw-KE" : "en-KE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false })}
      </div>
    </div>
  );
}
