import { FormEvent, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Ticket } from "../api/types";
import TicketPrint from "../components/TicketPrint";

export default function CheckIn() {
  const [phone, setPhone] = useState(""); const [name, setName] = useState(""); const [lane, setLane] = useState("DIAB"); const [bookingId, setBookingId] = useState<number | null>(null); const [ticket, setTicket] = useState<Ticket | null>(null); const [error, setError] = useState("");
  const find = useMutation({ mutationFn: () => api.queueBookings(phone), onError: (e) => setError(String(e)) });
  const issue = useMutation({ mutationFn: () => api.checkin(bookingId ? { lane, booking_request_id: bookingId } : { lane, phone, walk_in_name: name }), onSuccess: (value) => { setTicket(value); setError(""); }, onError: (e) => setError(String(e)) });
  function search(e: FormEvent) { e.preventDefault(); setBookingId(null); setError(""); find.mutate(); }
  return <section className="mx-auto max-w-3xl space-y-5"><h1 className="text-2xl font-semibold">Patient check-in</h1>
    <form onSubmit={search} className="flex gap-2"><input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Booking phone number" className="min-w-0 flex-1 rounded border p-3" /><button className="rounded bg-slate-800 px-4 text-white">Find booking</button></form>
    {find.data?.map((r) => <button key={r.id} onClick={() => { setBookingId(r.id); setLane(r.parsed?.service || "GOPD"); }} className={`block w-full rounded border bg-white p-3 text-left ${bookingId === r.id ? "border-blue-700 ring-2 ring-blue-200" : ""}`}><b>Request #{r.id}</b> · {r.parsed?.patient_name || "Patient"} · {r.parsed?.service} · {r.parsed?.preferred_date}</button>)}
    <div className="grid gap-3 rounded border bg-white p-4 md:grid-cols-3"><label>Lane<select value={lane} onChange={(e) => setLane(e.target.value)} className="mt-1 w-full rounded border p-2">{["GOPD", "DIAB", "HTN", "ANC"].map((x) => <option key={x}>{x}</option>)}</select></label><label>Walk-in name<input value={name} onChange={(e) => setName(e.target.value)} className="mt-1 w-full rounded border p-2" /></label><div className="flex items-end"><button disabled={issue.isPending || (!bookingId && !name)} onClick={() => issue.mutate()} className="rounded bg-emerald-800 px-4 py-2 text-white disabled:opacity-40">Issue ticket</button></div></div>
    {error && <p role="alert" className="text-red-700">{error}</p>}{ticket && <div className="rounded border bg-white p-4"><p className="mb-3">Ticket issued · {ticket.lane}</p><TicketPrint ticket={ticket} /><button onClick={() => window.print()} className="mt-3 rounded border px-3 py-2">Print ticket</button></div>}
  </section>;
}
