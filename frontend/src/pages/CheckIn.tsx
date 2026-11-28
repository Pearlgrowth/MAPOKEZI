// Check-in (README 8): find today's booking by phone or register a walk-in, then issue a numbered ticket.
// Goal: an arriving patient has a ticket in under 20 seconds. Staff choose the queue and the priority.
import { useState } from "react";
import { createPortal } from "react-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../api/client";
import type { RequestDetail, Ticket, TicketPriority } from "../api/types";
import Button from "../components/Button";
import Card from "../components/Card";
import TicketPrint from "../components/TicketPrint";
import { useToast } from "../components/Toast";
import { useT, type Lang, type LabelKey } from "../i18n";
import { isKePhone, normalizeKePhone } from "../phone";

// TODO(pearl): load lanes from the backend once config/queue.yaml is exposed by an endpoint.
const LANES = ["GOPD", "DIAB", "HTN", "ANC"] as const;
const PAPER_KEY = "mapokezi.paper"; // printer setting for this PC, not patient data

interface Issued { ticket: Ticket; issuedAt: Date; lang: Lang }

const inputClass = "min-h-11 rounded-md border border-line bg-surface px-3";

function PriorityChoice({ value, onChange, name }: { value: TicketPriority; onChange: (p: TicketPriority) => void; name: string }) {
  const { t } = useT();
  return (
    <fieldset>
      <legend className="mb-1 text-small font-medium text-ink-muted">{t("checkin_priority")}</legend>
      <div className="flex flex-wrap gap-x-5 gap-y-1">
        {(["normal", "priority", "urgent"] as const).map((p) => (
          <label key={p} className="flex min-h-9 items-center gap-2">
            <input type="radio" name={name} checked={value === p} onChange={() => onChange(p)} />
            <span className={p === "urgent" ? "font-semibold text-red" : ""}>{t(`prio_${p}`)}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function LaneSelect({ value, onChange, id }: { value: string; onChange: (v: string) => void; id: string }) {
  const { t } = useT();
  return (
    <select id={id} value={value} onChange={(e) => onChange(e.target.value)} className={inputClass}>
      <option value="">{t("opt_choose")}</option>
      {LANES.map((l) => <option key={l} value={l}>{t(`clinic_${l}` as LabelKey)}</option>)}
    </select>
  );
}

export default function CheckIn() {
  const { t, lang } = useT();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"booked" | "walkin">("booked");
  const [issued, setIssued] = useState<Issued | null>(null);
  const [round, setRound] = useState(0); // bump to reset every form for the next patient

  const issue = useMutation({
    mutationFn: async (v: { lane: string; priority: TicketPriority; booking?: RequestDetail; name?: string; phone?: string }) => {
      const ticket = await api.checkin({
        lane: v.lane,
        booking_request_id: v.booking?.id ?? null,
        walk_in_name: v.booking ? null : v.name?.trim() || null,
        phone: v.booking ? v.booking.parsed?.phone ?? null : v.phone || null,
      });
      let final = ticket;
      if (v.priority !== "normal") {
        try { final = await api.setPriority(ticket.id, v.priority); }
        catch { toast(t("checkin_priority_failed"), "error"); }
      }
      const patientLang: Lang = v.booking ? (v.booking.parsed?.language === "en" ? "en" : "sw") : lang;
      return { ticket: final, issuedAt: new Date(), lang: patientLang };
    },
    onSuccess: (r) => {
      setIssued(r);
      toast(t("ticket_issued"));
      void queryClient.invalidateQueries({ queryKey: ["queue"] });
      void queryClient.invalidateQueries({ queryKey: ["requests"] });
      void queryClient.invalidateQueries({ queryKey: ["bookings"] });
    },
    onError: (e) => {
      if (e instanceof ApiError && e.status === 409) {
        toast(t("checkin_already"), "error");
        void queryClient.invalidateQueries({ queryKey: ["bookings"] });
      } else toast(t("checkin_failed"), "error");
    },
  });

  const next = () => { setIssued(null); setRound((n) => n + 1); };

  if (issued) return <IssuedTicket issued={issued} onLang={(l) => setIssued({ ...issued, lang: l })} onNext={next} />;

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <h1 className="text-title font-semibold">{t("checkin_title")}</h1>
      <div role="tablist" className="inline-flex overflow-hidden rounded-md border border-line">
        {(["booked", "walkin"] as const).map((k) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={`min-h-11 px-5 font-medium ${tab === k ? "bg-petrol text-white" : "bg-surface hover:bg-petrol-tint"}`}>
            {t(k === "booked" ? "checkin_booked" : "checkin_walkin")}
          </button>
        ))}
      </div>
      {tab === "booked"
        ? <BookedForm key={`b${round}`} busy={issue.isPending} onCheckin={(booking, lane, priority) => issue.mutate({ booking, lane, priority })} />
        : <WalkinForm key={`w${round}`} busy={issue.isPending} onIssue={(name, phone, lane, priority) => issue.mutate({ name, phone, lane, priority })} />}
    </div>
  );
}

function BookedForm({ busy, onCheckin }: { busy: boolean; onCheckin: (b: RequestDetail, lane: string, p: TicketPriority) => void }) {
  const { t } = useT();
  const [phone, setPhone] = useState("");
  const [search, setSearch] = useState<string | null>(null);
  const bookings = useQuery({
    queryKey: ["bookings", search],
    queryFn: () => api.findBookings(search!),
    enabled: !!search,
  });

  return (
    <div className="space-y-4">
      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); const p = normalizeKePhone(phone); setPhone(p); setSearch(p); }}>
        <label className="flex flex-col gap-1">
          <span className="text-small font-medium text-ink-muted">{t("checkin_phone_hint")}</span>
          <input autoFocus type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)}
            placeholder="07… / +2547…" className={`${inputClass} w-64 font-mono`} />
        </label>
        <Button type="submit" disabled={!isKePhone(normalizeKePhone(phone))}>{t("checkin_find")}</Button>
      </form>

      {bookings.isFetching ? <p className="text-ink-muted">{t("loading")}</p>
        : bookings.isError ? <p role="alert" className="text-red">{t("checkin_find_failed")}</p>
        : bookings.data?.length === 0 ? <p className="rounded-md border border-dashed border-line px-4 py-3 text-ink-muted">{t("checkin_none")}</p>
        : bookings.data?.map((b) => <BookingCard key={b.id} booking={b} busy={busy} onCheckin={onCheckin} />)}
    </div>
  );
}

function BookingCard({ booking, busy, onCheckin }: { booking: RequestDetail; busy: boolean; onCheckin: (b: RequestDetail, lane: string, p: TicketPriority) => void }) {
  const { t, lang } = useT();
  const clinic = booking.slot?.clinic ?? booking.parsed?.service ?? "";
  const hasLane = (LANES as readonly string[]).includes(clinic);
  const [lane, setLane] = useState(hasLane ? clinic : "");
  const [priority, setPriority] = useState<TicketPriority>("normal");
  const laneId = `lane-${booking.id}`;
  const when = booking.slot
    ? new Date(booking.slot.start_at).toLocaleString(lang === "sw" ? "sw-KE" : "en-KE", { weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false })
    : "";

  return (
    <Card className="space-y-4" data-testid="booking-card">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <span className="text-section font-semibold">{booking.parsed?.patient_name}</span>
        <span>{clinic && t(`clinic_${clinic}` as LabelKey)}</span>
        <span className="font-mono">{when}</span>
        {booking.slot && <span className="text-small text-ink-muted">{booking.slot.doctor}</span>}
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor={laneId} className="text-small font-medium text-ink-muted">{t("checkin_lane")}</label>
        <LaneSelect id={laneId} value={lane} onChange={setLane} />
        {!hasLane && <span className="text-small text-amber">{t("checkin_lane_hint")}</span>}
      </div>
      <PriorityChoice name={`prio-${booking.id}`} value={priority} onChange={setPriority} />
      <Button onClick={() => onCheckin(booking, lane, priority)} disabled={!lane || busy}>{t("checkin_do")}</Button>
    </Card>
  );
}

function WalkinForm({ busy, onIssue }: { busy: boolean; onIssue: (name: string, phone: string, lane: string, p: TicketPriority) => void }) {
  const { t } = useT();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [lane, setLane] = useState("GOPD");
  const [priority, setPriority] = useState<TicketPriority>("normal");
  const phoneOk = phone === "" || isKePhone(normalizeKePhone(phone));

  return (
    <Card>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); onIssue(name, phone ? normalizeKePhone(phone) : "", lane, priority); }}>
        <label className="flex flex-col gap-1">
          <span className="text-small font-medium text-ink-muted">{t("walkin_name")}</span>
          <input autoFocus value={name} onChange={(e) => setName(e.target.value)} maxLength={80} className={`${inputClass} max-w-md`} />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-small font-medium text-ink-muted">{t("walkin_phone")}</span>
          <input type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)}
            onBlur={() => setPhone((p) => (p ? normalizeKePhone(p) : p))} placeholder="07… / +2547…"
            aria-invalid={!phoneOk || undefined} className={`${inputClass} w-64 font-mono ${phoneOk ? "" : "border-amber bg-amber-tint"}`} />
          {!phoneOk && <span className="text-small text-amber">{t("reason_phone")}</span>}
        </label>
        <div className="flex flex-col gap-1">
          <label htmlFor="walkin-lane" className="text-small font-medium text-ink-muted">{t("checkin_lane")}</label>
          <LaneSelect id="walkin-lane" value={lane} onChange={setLane} />
        </div>
        <PriorityChoice name="prio-walkin" value={priority} onChange={setPriority} />
        <Button type="submit" disabled={!name.trim() || !lane || !phoneOk || busy}>{t("checkin_issue")}</Button>
      </form>
    </Card>
  );
}

function IssuedTicket({ issued, onLang, onNext }: { issued: Issued; onLang: (l: Lang) => void; onNext: () => void }) {
  const { t, lang } = useT();
  const { ticket } = issued;
  const [paper, setPaper] = useState<"58" | "80">(() => (localStorage.getItem(PAPER_KEY) === "58" ? "58" : "80"));
  const laneName = (l: Lang) => {
    const names: Record<string, Record<Lang, string>> = {
      GOPD: { en: "General outpatient", sw: "Wagonjwa wa nje" }, DIAB: { en: "Diabetes clinic", sw: "Kliniki ya kisukari" },
      HTN: { en: "Hypertension clinic", sw: "Kliniki ya shinikizo la damu" }, ANC: { en: "Antenatal clinic", sw: "Kliniki ya wajawazito" },
    };
    return names[ticket.lane]?.[l] ?? ticket.lane;
  };

  return (
    <div className="mx-auto grid max-w-4xl gap-6 md:grid-cols-[1fr_auto]">
      <Card className="space-y-4">
        <div className="text-small font-semibold uppercase tracking-wide text-ink-muted">{t("ticket_issued")}</div>
        <div className="font-mono text-[5rem] leading-none font-bold text-petrol" data-testid="ticket-code">{ticket.display_code}</div>
        <div className="space-y-1 text-section">
          <div>{laneName(lang)}</div>
          {ticket.position != null && <div>{t("ticket_position", { n: ticket.position })}</div>}
          {ticket.wait_estimate_minutes != null && <div>{t("ticket_wait", { n: ticket.wait_estimate_minutes })}</div>}
          {ticket.priority !== "normal" && <div className={ticket.priority === "urgent" ? "font-semibold text-red" : "text-petrol"}>{t(`prio_${ticket.priority}`)}</div>}
        </div>
        <p className="rounded-md bg-petrol-tint px-3 py-2 text-small text-petrol">{t("ticket_read_aloud")}</p>
        <div className="flex flex-wrap gap-3 pt-2">
          <Button onClick={() => window.print()}>{t("ticket_print")}</Button>
          <Button variant="secondary" onClick={onNext}>{t("ticket_next")}</Button>
        </div>
      </Card>

      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-4 text-small">
          <label className="flex items-center gap-2">{t("ticket_paper")}
            <select value={paper} onChange={(e) => { const p = e.target.value as "58" | "80"; setPaper(p); localStorage.setItem(PAPER_KEY, p); }}
              className="min-h-9 rounded-md border border-line bg-surface px-2">
              <option value="80">80 mm</option><option value="58">58 mm</option>
            </select>
          </label>
          <label className="flex items-center gap-2">{t("ticket_lang")}
            <select value={issued.lang} onChange={(e) => onLang(e.target.value as Lang)} className="min-h-9 rounded-md border border-line bg-surface px-2">
              <option value="sw">Kiswahili</option><option value="en">English</option>
            </select>
          </label>
        </div>
        <div data-testid="ticket-preview">
          <TicketPrint ticket={ticket} laneName={laneName(issued.lang)} issuedAt={issued.issuedAt} lang={issued.lang} paper={paper} />
        </div>
      </div>
      {createPortal(
        <div className="print-area" data-testid="ticket-printout">
          <TicketPrint ticket={ticket} laneName={laneName(issued.lang)} issuedAt={issued.issuedAt} lang={issued.lang} paper={paper} />
        </div>,
        document.body,
      )}
    </div>
  );
}
