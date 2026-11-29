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
import TicketStub from "../components/TicketStub";
import { useToast } from "../components/Toast";
import { useT, type Lang, type LabelKey } from "../i18n";
import { isKePhone, normalizeKePhone } from "../phone";

// TODO(pearl): load lanes from the backend once config/queue.yaml is exposed by an endpoint.
const LANES = ["GOPD", "DIAB", "HTN", "ANC"] as const;
const PAPER_KEY = "mapokezi.paper"; // printer setting for this PC, not patient data

interface Issued { ticket: Ticket; issuedAt: Date; lang: Lang }

const inputClass = "min-h-11 rounded-md border border-line-strong bg-surface px-3 transition-colors hover:border-ink-muted focus:border-brand focus:outline-none focus:ring-3 focus:ring-brand/20";

function PriorityChoice({ value, onChange, name }: { value: TicketPriority; onChange: (p: TicketPriority) => void; name: string }) {
  const { t } = useT();
  return (
    <fieldset>
      <legend className="mb-1 text-small font-medium text-ink-muted">{t("checkin_priority")}</legend>
      <div className="flex flex-wrap gap-2">
        {(["normal", "priority", "urgent"] as const).map((p) => (
          <label key={p}
            className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-md border px-4 font-medium transition-colors has-focus-visible:ring-3 has-focus-visible:ring-brand/30 ${
              value !== p ? "border-line-strong bg-surface hover:border-ink-muted"
              : p === "urgent" ? "border-urgent bg-red-tint text-red"
              : "border-brand bg-brand-tint text-brand"}`}>
            <input type="radio" name={name} checked={value === p} onChange={() => onChange(p)} className="accent-current" />
            <span className={p === "urgent" ? "font-semibold" : ""}>{t(`prio_${p}`)}</span>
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
    <div className="max-w-3xl space-y-5">
      <h1 className="text-title font-bold">{t("checkin_title")}</h1>
      <div role="tablist" className="inline-flex gap-1 rounded-lg bg-sunken p-1 ring-1 ring-line">
        {(["booked", "walkin"] as const).map((k) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={`min-h-10 rounded-md px-5 font-semibold transition-colors ${tab === k ? "bg-surface text-brand shadow-panel" : "text-ink-muted hover:text-ink"}`}>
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
        : bookings.data?.length === 0 ? <p className="rounded-lg border border-dashed border-line-strong bg-surface/60 px-4 py-4 text-ink-muted">{t("checkin_none")}</p>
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
        <span className="text-section font-bold">{booking.parsed?.patient_name}</span>
        <span className="rounded-full bg-brand-tint px-2.5 py-0.5 text-small font-semibold text-brand">{clinic && t(`clinic_${clinic}` as LabelKey)}</span>
        <span className="font-ticket font-bold tabular-nums">{when}</span>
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
    <div className="grid max-w-5xl gap-8 md:grid-cols-[1fr_auto]">
      <div className="space-y-5">
        <TicketStub tone="brand" size="lg" codeTestId="ticket-code" className="motion-safe:animate-ticket-in"
          label={t("ticket_issued")}
          code={ticket.display_code}
          footer={
            <div className="flex w-full flex-wrap items-center gap-x-4 gap-y-1">
              <span className="text-section font-semibold">{laneName(lang)}</span>
              {ticket.priority !== "normal" && <span className={`rounded-full px-2.5 py-0.5 text-small font-bold ${ticket.priority === "urgent" ? "bg-urgent text-white" : "bg-brand-dark"}`}>{t(`prio_${ticket.priority}`)}</span>}
            </div>
          } />
        {(ticket.position != null || ticket.wait_estimate_minutes != null) && (
          <div className="flex flex-wrap gap-x-8 gap-y-1 text-section">
            {ticket.position != null && <div>{t("ticket_position", { n: ticket.position })}</div>}
            {ticket.wait_estimate_minutes != null && <div>{t("ticket_wait", { n: ticket.wait_estimate_minutes })}</div>}
          </div>
        )}
        <p className="rounded-md border-l-4 border-brand bg-brand-tint px-4 py-2.5 text-small font-medium text-brand">{t("ticket_read_aloud")}</p>
        <div className="flex flex-wrap gap-3">
          <Button onClick={() => window.print()}>{t("ticket_print")}</Button>
          <Button variant="secondary" onClick={onNext}>{t("ticket_next")}</Button>
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex flex-wrap items-center gap-4 text-small">
          <label className="flex items-center gap-2">{t("ticket_paper")}
            <select value={paper} onChange={(e) => { const p = e.target.value as "58" | "80"; setPaper(p); localStorage.setItem(PAPER_KEY, p); }}
              className="min-h-9 rounded-md border border-line-strong bg-surface px-2">
              <option value="80">80 mm</option><option value="58">58 mm</option>
            </select>
          </label>
          <label className="flex items-center gap-2">{t("ticket_lang")}
            <select value={issued.lang} onChange={(e) => onLang(e.target.value as Lang)} className="min-h-9 rounded-md border border-line-strong bg-surface px-2">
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
