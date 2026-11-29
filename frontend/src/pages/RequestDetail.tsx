import { FormEvent, useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api/client";
import type { ParsedFields } from "../api/types";
import SlotPicker from "../components/SlotPicker";

const empty: ParsedFields = { patient_name: null, phone: null, language: "en", service: null, preferred_date: null, preferred_time_window: null, is_returning_patient: null, reason_summary: "", urgency_hint: "none", field_confidence: {}, missing_fields: [] };
export default function RequestDetail() {
  const { id } = useParams(); const requestId = Number(id); const navigate = useNavigate(); const client = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["request", requestId], queryFn: () => api.getRequest(requestId) });
  const [fields, setFields] = useState<ParsedFields>(empty); const [slotId, setSlotId] = useState<number | null>(null); const [declineReason, setDeclineReason] = useState(""); const [message, setMessage] = useState("");
  useEffect(() => { if (data?.parsed) setFields(data.parsed); }, [data]);
  const slots = useQuery({ queryKey: ["slots", fields.service], queryFn: () => api.freeSlots(fields.service || ""), enabled: !!fields.service });
  const save = useMutation({ mutationFn: () => api.patchRequest(requestId, fields), onSuccess: (value) => { setFields(value.parsed || empty); setMessage("Draft saved."); void client.invalidateQueries({ queryKey: ["requests"] }); } });
  const confirm = useMutation({ mutationFn: () => api.confirm(requestId, slotId!), onSuccess: () => { void client.invalidateQueries(); navigate("/inbox"); }, onError: (e) => setMessage(String(e)) });
  const decline = useMutation({ mutationFn: () => api.decline(requestId, declineReason), onSuccess: () => navigate("/inbox"), onError: (e) => setMessage(String(e)) });
  if (isLoading) return <p>Loading request…</p>; if (error || !data) return <p role="alert">{String(error || "Request not found")}</p>;
  function update<K extends keyof ParsedFields>(key: K, value: ParsedFields[K]) { setFields((old) => ({ ...old, [key]: value })); }
  function fieldClass(key: string) { return `w-full rounded border p-2 ${((fields.field_confidence[key] ?? 1) < 0.7) ? "border-amber-500 bg-amber-50" : ""}`; }
  function onSave(e: FormEvent) { e.preventDefault(); save.mutate(); }
  return <section className="mx-auto max-w-4xl space-y-5">
    <Link to="/inbox" className="text-blue-800">← Inbox</Link>
    <header><h1 className="text-2xl font-semibold">Request #{data.id}</h1><p className="mt-1">{data.priority.toUpperCase()} · {data.status} · {data.age_minutes} minutes old</p></header>
    <article className="rounded border bg-white p-4"><h2 className="font-semibold">Original message</h2><p className="mt-2 whitespace-pre-wrap">{data.raw_text}</p></article>
    <form onSubmit={onSave} className="grid gap-4 rounded border bg-white p-4 md:grid-cols-2">
      <label>Name<input className={fieldClass("patient_name")} value={fields.patient_name || ""} onChange={(e) => update("patient_name", e.target.value || null)} /></label>
      <label>Phone<input className={fieldClass("phone")} value={fields.phone || ""} onChange={(e) => update("phone", e.target.value || null)} /></label>
      <label>Service<input className={fieldClass("service")} list="clinics" value={fields.service || ""} onChange={(e) => update("service", e.target.value.toUpperCase() || null)} /><datalist id="clinics">{["GOPD", "DIAB", "HTN", "ANC"].map((x) => <option key={x} />)}</datalist></label>
      <label>Preferred date<input type="date" className={fieldClass("preferred_date")} value={fields.preferred_date || ""} onChange={(e) => update("preferred_date", e.target.value || null)} /></label>
      <label>Time window<select className={fieldClass("preferred_time_window")} value={fields.preferred_time_window || ""} onChange={(e) => update("preferred_time_window", (e.target.value || null) as ParsedFields["preferred_time_window"])}><option value="">Choose</option><option value="morning">Morning</option><option value="afternoon">Afternoon</option><option value="evening">Evening</option></select></label>
      <label>Returning patient<select className={fieldClass("is_returning_patient")} value={fields.is_returning_patient == null ? "" : String(fields.is_returning_patient)} onChange={(e) => update("is_returning_patient", e.target.value === "" ? null : e.target.value === "true")}><option value="">Unknown</option><option value="true">Yes</option><option value="false">No</option></select></label>
      <label className="md:col-span-2">Reason summary<textarea className="w-full rounded border p-2" value={fields.reason_summary} onChange={(e) => update("reason_summary", e.target.value)} /></label>
      <div className="md:col-span-2"><button className="rounded border px-4 py-2" disabled={save.isPending}>Save staff edits</button></div>
    </form>
    <section className="space-y-3 rounded border bg-white p-4"><h2 className="font-semibold">Choose a free slot</h2>{slots.error && <p role="alert">{String(slots.error)}</p>}{slots.data && <SlotPicker slots={slots.data} onPick={setSlotId} selectedId={slotId} />}</section>
    <div className="flex flex-wrap gap-3"><button disabled={!slotId || confirm.isPending} onClick={() => { setMessage(""); confirm.mutate(); }} className="rounded bg-emerald-800 px-5 py-3 font-semibold text-white disabled:opacity-40">Confirm selected slot</button>
      <input aria-label="Decline reason" placeholder="Reason for declining" value={declineReason} onChange={(e) => setDeclineReason(e.target.value)} className="rounded border p-2" />
      <button disabled={!declineReason.trim()} onClick={() => decline.mutate()} className="rounded border border-red-700 px-5 py-3 text-red-800">Decline</button></div>
    {message && <p role="status">{message}</p>}
  </section>;
}
