import type { Ticket } from "../api/types";

// Receipt printer layout (58/80 mm) via print CSS in index.css. TODO(pearl): finalise.
export default function TicketPrint({ ticket }: { ticket: Ticket }) {
  return (
    <div className="ticket-print text-center">
      <div className="text-sm">Guru Nanak Ramgarhia Sikh Hospital</div>
      <div className="text-5xl font-bold">{ticket.display_code}</div>
      {ticket.wait_estimate_minutes != null && <div>~{ticket.wait_estimate_minutes} min</div>}
    </div>
  );
}
