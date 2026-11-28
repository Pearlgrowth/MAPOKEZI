// Request detail (README 7.3): the patient's message, Claude's draft for staff to check, free slots,
// and the staff-only Confirm / Decline actions. Nothing is booked until a person confirms in the dialog.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "../api/client";
import type { ParsedFields, RequestDetail as Detail, Slot } from "../api/types";
import Button from "../components/Button";
import Card from "../components/Card";
import ConfirmDialog from "../components/ConfirmDialog";
import Field from "../components/Field";
import PriorityPill from "../components/PriorityPill";
import SlotPicker from "../components/SlotPicker";
import StatusTag from "../components/StatusTag";
import TimerBadge from "../components/TimerBadge";
import { useToast } from "../components/Toast";
import { useT, type LabelKey } from "../i18n";
import { isKePhone, normalizeKePhone } from "../phone";

const OPEN = ["new", "urgent", "drafted", "needs_manual"];
const CLINICS = ["GOPD", "DIAB", "HTN", "ANC", "PAED", "DENTAL", "EYE"] as const;
/** Below this, a parsed field is highlighted for staff to check. */
const CONFIDENCE_THRESHOLD = 0.8;

interface Draft {
  patient_name: string;
  phone: string;
  service: string;
  preferred_date: string;
  preferred_time_window: "" | "morning" | "afternoon" | "evening";
  is_returning: "" | "yes" | "no";
}
type Key = keyof Draft;

const fromParsed = (p: ParsedFields | null): Draft => ({
  patient_name: p?.patient_name ?? "",
  phone: p?.phone ?? "",
  service: p?.service ?? "",
  preferred_date: p?.preferred_date ?? "",
  preferred_time_window: p?.preferred_time_window ?? "",
  is_returning: p?.is_returning_patient == null ? "" : p.is_returning_patient ? "yes" : "no",
});

const toParsed = (d: Draft, base: ParsedFields | null): ParsedFields => ({
  language: base?.language ?? "en",
  reason_summary: base?.reason_summary ?? "",
  urgency_hint: base?.urgency_hint ?? "none",
  field_confidence: base?.field_confidence ?? {},
  missing_fields: base?.missing_fields ?? [],
  patient_name: d.patient_name.trim() || null,
  phone: d.phone || null,
  service: d.service || null,
  preferred_date: d.preferred_date || null,
  preferred_time_window: d.preferred_time_window || null,
  is_returning_patient: d.is_returning === "" ? null : d.is_returning === "yes",
});

export default function RequestDetail() {
  const { t } = useT();
  const id = Number(useParams().id);
  const { data, isLoading, error } = useQuery({
    queryKey: ["request", id],
    queryFn: () => api.getRequest(id),
    retry: (n, e) => !(e instanceof ApiError && e.status === 404) && n < 2,
  });

  if (isLoading) return <p className="text-ink-muted">{t("loading")}</p>;
  if (error || !data) {
    return (
      <div className="space-y-3">
        <Link to="/inbox" className="text-petrol underline">{t("detail_back")}</Link>
        <p role="alert">{error instanceof ApiError && error.status === 404 ? t("not_found") : t("action_failed")}</p>
      </div>
    );
  }
  // Re-mount the form when a draft appears (e.g. after re-parsing) so fields start from it.
  return <DetailForm key={`${data.id}-${data.parsed ? "draft" : "manual"}`} detail={data} />;
}

function DetailForm({ detail }: { detail: Detail }) {
  const { t, lang } = useT();
  const toast = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const locale = lang === "sw" ? "sw-KE" : "en-KE";

  const parsed = detail.parsed;
  const isOpen = OPEN.includes(detail.status);
  const [draft, setDraft] = useState<Draft>(() => fromParsed(parsed));
  const [saved, setSaved] = useState<Draft>(draft);
  const [edited, setEdited] = useState<Set<Key>>(new Set());
  const [slotId, setSlotId] = useState<number | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [declineOpen, setDeclineOpen] = useState(false);
  const [declineReason, setDeclineReason] = useState("");
  const [declineText, setDeclineText] = useState("");

  const dirty = JSON.stringify(draft) !== JSON.stringify(saved);
  const set = (k: Key) => (v: string) => {
    setDraft((d) => ({ ...d, [k]: v }));
    setEdited((e) => new Set(e).add(k)); // staff touched it = staff checked it
    if (k === "service") setSlotId(null);
  };

  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.health, staleTime: 60_000 });
  const smsOn = health?.sms === "enabled";
  const slotsQuery = useQuery({
    queryKey: ["slots", draft.service],
    queryFn: () => api.freeSlots(draft.service),
    enabled: isOpen && !!draft.service,
  });
  const slot: Slot | undefined = slotsQuery.data?.find((s) => s.id === slotId);

  /** OK / CHECK marker for one field, from Claude's confidence and missing list. */
  function marker(k: Key, parsedKey: keyof ParsedFields): { state: "ok" | "check" | "none"; reason?: string } {
    if (k === "phone" && draft.phone && !isKePhone(draft.phone)) return { state: "check", reason: t("reason_phone") };
    if (!parsed) return { state: "none" };
    if (edited.has(k) && draft[k]) return { state: "ok" };
    if (k === "patient_name" && parsed.missing_fields.includes("surname")) return { state: "check", reason: t("reason_surname") };
    if (!draft[k] || parsed.missing_fields.includes(parsedKey)) return { state: "check", reason: t("reason_missing") };
    const c = parsed.field_confidence[parsedKey];
    if (c !== undefined && c < CONFIDENCE_THRESHOLD) return { state: "check", reason: t("reason_unsure") };
    return { state: "ok" };
  }

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["requests"] });
    void queryClient.invalidateQueries({ queryKey: ["request", detail.id] });
  };

  const save = useMutation({
    mutationFn: () => api.updateRequest(detail.id, toParsed(draft, parsed)),
    onSuccess: () => { setSaved(draft); toast(t("saved")); refresh(); },
    onError: () => toast(t("action_failed"), "error"),
  });

  const reparse = useMutation({
    mutationFn: () => api.reparse(detail.id),
    onSuccess: (r) => {
      if (r.parsed) queryClient.setQueryData(["request", detail.id], r);
      else toast(t("detail_reparse_none"));
    },
    onError: () => toast(t("action_failed"), "error"),
  });

  const when = slot
    ? new Date(slot.start_at).toLocaleString(locale, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false })
    : "";
  const clinicName = draft.service ? t(`clinic_${draft.service}` as LabelKey) : "";

  const confirm = useMutation({
    mutationFn: async () => {
      if (dirty) await api.updateRequest(detail.id, toParsed(draft, parsed)); // staff edits go in before booking
      return api.confirm(detail.id, slotId!);
    },
    onSuccess: () => {
      setConfirmOpen(false);
      // No patient name in the toast: other people can see the screen.
      toast(t(smsOn ? "booked_toast" : "booked_toast_nosms", { when, clinic: clinicName }));
      refresh();
      void queryClient.invalidateQueries({ queryKey: ["slots"] });
      navigate("/inbox");
    },
    onError: (e) => {
      setConfirmOpen(false);
      if (e instanceof ApiError && e.status === 409) {
        toast(t("slot_taken"), "error");
        setSlotId(null);
        void slotsQuery.refetch();
      } else toast(t("action_failed"), "error");
    },
  });

  const decline = useMutation({
    mutationFn: () => api.decline(detail.id, declineReason === "other" ? `other: ${declineText.trim()}` : declineReason),
    onSuccess: () => { setDeclineOpen(false); toast(t("declined_toast")); refresh(); navigate("/inbox"); },
    onError: () => { setDeclineOpen(false); toast(t("action_failed"), "error"); },
  });

  const canBook = isOpen && !!draft.patient_name.trim() && isKePhone(draft.phone) && !!draft.service && !!slot;
  const declineReady = declineReason !== "" && (declineReason !== "other" || declineText.trim() !== "");

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <Link to="/inbox" className="text-petrol underline">{t("detail_back")}</Link>

      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-title font-semibold">{t("detail_title", { id: detail.id })}</h1>
        <PriorityPill priority={detail.priority} />
        <TimerBadge minutes={detail.age_minutes} colour={detail.sla_colour} />
        <span className="text-small uppercase text-ink-muted">{t(`channel_${detail.channel}` as LabelKey)}</span>
        <StatusTag status={detail.status} />
      </div>

      {detail.priority === "urgent" && isOpen && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-4 rounded-md bg-urgent px-5 py-4 text-white">
          <div>
            <div className="text-section font-semibold">{t("urgent_banner_title")}</div>
            <div className="text-small opacity-90">{t("urgent_banner_hint")}</div>
          </div>
          {draft.phone
            ? <a href={`tel:${draft.phone}`} className="font-mono text-title font-bold underline">{draft.phone}</a>
            : <span className="text-small">{t("urgent_no_phone")}</span>}
        </div>
      )}

      {!isOpen && (
        <p className="rounded-md border border-line bg-surface px-4 py-3 text-ink-muted">
          {t("detail_closed", { status: t(`status_${detail.status}` as LabelKey) })}
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-4">
          <Card>
            <h2 className="mb-2 text-small font-semibold uppercase tracking-wide text-ink-muted">{t("detail_message")}</h2>
            {/* Exactly as received. Plain text: React escapes it. */}
            <p className="whitespace-pre-wrap text-section leading-relaxed">{detail.raw_text}</p>
          </Card>

          <Card className="space-y-1">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-section font-semibold">{t("detail_draft")}</h2>
              {!parsed && isOpen && (
                <Button variant="secondary" onClick={() => reparse.mutate()} disabled={reparse.isPending}>{t("detail_reparse")}</Button>
              )}
            </div>
            <p className="mb-2 text-small text-ink-muted">{parsed ? t("detail_draft_hint") : t("detail_manual")}</p>

            <Field label={t("field_name")} value={draft.patient_name} onChange={set("patient_name")}
              readOnly={!isOpen} {...marker("patient_name", "patient_name")} />
            <Field label={t("field_phone")} type="tel" value={draft.phone} onChange={set("phone")} placeholder="07… / +2547…"
              onBlur={() => setDraft((d) => ({ ...d, phone: normalizeKePhone(d.phone) }))}
              readOnly={!isOpen} {...marker("phone", "phone")} />
            <Field label={t("field_service")} value={draft.service} onChange={set("service")} readOnly={!isOpen}
              options={[{ value: "", label: t("opt_choose") }, ...CLINICS.map((c) => ({ value: c, label: t(`clinic_${c}` as LabelKey) }))]}
              {...marker("service", "service")} />
            <Field label={t("field_date")} type="date" value={draft.preferred_date} onChange={set("preferred_date")}
              readOnly={!isOpen} {...marker("preferred_date", "preferred_date")} />
            <Field label={t("field_time")} value={draft.preferred_time_window} onChange={set("preferred_time_window")} readOnly={!isOpen}
              options={[{ value: "", label: t("opt_unknown") }, ...(["morning", "afternoon", "evening"] as const).map((w) => ({ value: w, label: t(`time_${w}`) }))]}
              {...marker("preferred_time_window", "preferred_time_window")} />
            <Field label={t("field_returning")} value={draft.is_returning} onChange={set("is_returning")} readOnly={!isOpen}
              options={[{ value: "", label: t("opt_unknown") }, { value: "yes", label: t("opt_yes") }, { value: "no", label: t("opt_no") }]}
              {...marker("is_returning", "is_returning_patient")} />

            {isOpen && dirty && (
              <div className="pt-2">
                <Button variant="secondary" onClick={() => save.mutate()} disabled={save.isPending}>{t("save_changes")}</Button>
              </div>
            )}
          </Card>
        </div>

        {isOpen && (
          <div className="space-y-4">
            <Card className="space-y-3">
              <div>
                <h2 className="text-section font-semibold">{t("slots_title")}{clinicName && ` · ${clinicName}`}</h2>
                <p className="text-small text-ink-muted">{t("slots_hint")}</p>
              </div>
              {!draft.service ? <p className="text-ink-muted">{t("slots_pick_clinic")}</p>
                : slotsQuery.isLoading ? <p className="text-ink-muted">{t("loading")}</p>
                : !slotsQuery.data?.length ? <p className="text-ink-muted">{t("slots_none")}</p>
                : (
                  <SlotPicker slots={slotsQuery.data} selected={slotId} onSelect={setSlotId}
                    preferredDate={draft.preferred_date || null} preferredWindow={draft.preferred_time_window || null} />
                )}
            </Card>

            <div className="space-y-2">
              <Button className="w-full" onClick={() => setConfirmOpen(true)} disabled={!canBook}>
                {t(smsOn ? "confirm_send" : "confirm_only")}
              </Button>
              {!canBook && <p className="text-small text-ink-muted">{t("required_hint")}</p>}
              <Button variant="danger" className="w-full" onClick={() => setDeclineOpen(true)}>{t("decline")}</Button>
            </div>
          </div>
        )}
      </div>

      <ConfirmDialog open={confirmOpen} title={t("confirm_title")} busy={confirm.isPending}
        confirmLabel={t(smsOn ? "confirm_send" : "confirm_only")}
        onCancel={() => setConfirmOpen(false)} onConfirm={() => confirm.mutate()}>
        {slot && (
          <dl className="grid grid-cols-[7rem_1fr] gap-x-3 gap-y-1">
            <dt className="text-ink-muted">{t("field_name")}</dt><dd className="font-medium">{draft.patient_name}</dd>
            <dt className="text-ink-muted">{t("field_service")}</dt><dd>{clinicName}</dd>
            <dt className="text-ink-muted">{t("field_slot")}</dt><dd className="font-mono">{when}</dd>
            <dt className="text-ink-muted">{t("field_phone")}</dt><dd className="font-mono">{draft.phone}</dd>
          </dl>
        )}
        <p className="mt-3 text-small text-ink-muted">{smsOn ? t("confirm_sms_to", { phone: draft.phone }) : t("confirm_sms_off")}</p>
      </ConfirmDialog>

      <ConfirmDialog open={declineOpen} title={t("decline_title")} danger busy={decline.isPending}
        confirmLabel={t("decline")} confirmDisabled={!declineReady}
        onCancel={() => setDeclineOpen(false)} onConfirm={() => decline.mutate()}>
        <fieldset className="space-y-2">
          <legend className="mb-1 font-medium">{t("decline_reason")}</legend>
          {(["duplicate", "not_booking", "other"] as const).map((r) => (
            <label key={r} className="flex items-center gap-2">
              <input type="radio" name="decline" value={r} checked={declineReason === r} onChange={() => setDeclineReason(r)} />
              {t(`decline_${r}`)}
            </label>
          ))}
          {declineReason === "other" && (
            <input aria-label={t("decline_other_text")} placeholder={t("decline_other_text")} value={declineText}
              onChange={(e) => setDeclineText(e.target.value)} maxLength={200}
              className="mt-1 block min-h-11 w-full rounded-md border border-line px-3" />
          )}
        </fieldset>
      </ConfirmDialog>
    </div>
  );
}
