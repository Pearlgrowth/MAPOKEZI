// Hospital-to-hospital transfer (Module E, stretch). README 11. Consented, signed, encrypted.
// Nothing is imported automatically: staff verify the sender, then match a patient and import.
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "../api/client";
import type { Transfer, TransferInbound } from "../api/types";
import Button from "../components/Button";
import Card from "../components/Card";
import { useToast } from "../components/Toast";
import { useT } from "../i18n";

const INPUT = "min-h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-body transition-colors hover:border-ink-muted focus:border-brand focus:outline-none focus:ring-3 focus:ring-brand/20";

export default function Transfers() {
  const { t } = useT();
  const toast = useToast();

  // outbound
  const [facility, setFacility] = useState("");
  const [patientId, setPatientId] = useState("");
  const [consent, setConsent] = useState("");
  const [reason, setReason] = useState("");
  const [created, setCreated] = useState<Transfer | null>(null);
  const [pkg, setPkg] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: () => api.createTransfer(facility.trim(), Number(patientId), consent.trim(), reason.trim() || undefined),
    onSuccess: (tr) => { setCreated(tr); setPkg(null); toast(t("transfers_built")); },
    onError: () => toast(t("transfers_failed"), "error"),
  });
  const download = useMutation({
    mutationFn: () => api.transferFile(created!.id),
    onSuccess: (f) => {
      setPkg(f.package);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([f.package], { type: "text/plain" }));
      a.download = `transfer-${f.id}.txt`;
      a.click();
    },
    onError: () => toast(t("transfers_failed"), "error"),
  });

  // inbound
  const [paste, setPaste] = useState("");
  const [inbound, setInbound] = useState<TransferInbound | null>(null);
  const [matchId, setMatchId] = useState("");
  const receive = useMutation({
    mutationFn: () => api.inboundTransfer(paste.trim()),
    onSuccess: (r) => { setInbound(r); toast(t("transfers_verified", { sender: r.sender })); },
    onError: () => { setInbound(null); toast(t("transfers_rejected"), "error"); },
  });
  const doImport = useMutation({
    mutationFn: () => api.importTransfer(inbound!.id, Number(matchId)),
    onSuccess: () => { toast(t("transfers_imported")); setInbound(null); setPaste(""); setMatchId(""); },
    onError: () => toast(t("transfers_failed"), "error"),
  });

  return (
    <div className="max-w-4xl space-y-4">
      <h1 className="text-title font-bold">{t("transfers_title")}</h1>
      <p className="text-small text-ink-muted">{t("transfers_hint")}</p>

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="font-semibold">{t("transfers_send")}</h2>
          <label className="block text-small text-ink-muted">{t("transfers_facility")}
            <input className={INPUT} value={facility} onChange={(e) => setFacility(e.target.value)} placeholder="PARTNER" />
          </label>
          <label className="block text-small text-ink-muted">{t("transfers_patient")}
            <input className={INPUT} value={patientId} onChange={(e) => setPatientId(e.target.value)} inputMode="numeric" />
          </label>
          <label className="block text-small text-ink-muted">{t("transfers_consent")}
            <input className={INPUT} value={consent} onChange={(e) => setConsent(e.target.value)} />
          </label>
          <label className="block text-small text-ink-muted">{t("transfers_reason")}
            <input className={INPUT} value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <Button disabled={!facility.trim() || !patientId || !consent.trim() || create.isPending} onClick={() => create.mutate()}>
            {t("transfers_build")}
          </Button>
          {created && (
            <div className="space-y-2 border-t border-line pt-2 text-small">
              <p className="text-ink-muted">#{created.id.slice(0, 8)} · {created.status} · {created.facility}</p>
              <Button variant="secondary" onClick={() => download.mutate()} disabled={download.isPending}>{t("transfers_download")}</Button>
              {pkg && <textarea readOnly value={pkg} className="h-24 w-full rounded-md border border-line bg-paper p-2 font-mono text-xs" />}
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <h2 className="font-semibold">{t("transfers_receive")}</h2>
          <textarea className="h-28 w-full rounded-md border border-line-strong bg-surface p-2 font-mono text-xs"
            value={paste} onChange={(e) => setPaste(e.target.value)} placeholder={t("transfers_paste")} />
          <Button disabled={!paste.trim() || receive.isPending} onClick={() => receive.mutate()}>{t("transfers_verify")}</Button>
          {inbound?.verified && (
            <div className="space-y-2 border-t border-line pt-2 text-small">
              <p className="font-medium text-ok">✓ {t("transfers_verified", { sender: inbound.sender })}</p>
              <label className="block text-ink-muted">{t("transfers_match")}
                <input className={INPUT} value={matchId} onChange={(e) => setMatchId(e.target.value)} inputMode="numeric" />
              </label>
              <Button disabled={!matchId || doImport.isPending} onClick={() => doImport.mutate()}>{t("transfers_import")}</Button>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
