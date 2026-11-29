// Demo-only: inject a fake inbound SMS so the demo never depends on venue Wi-Fi (README 16).
// Only rendered when the backend reports demo_mode; the backend also refuses it otherwise.
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import { useT } from "../i18n";
import Button from "./Button";
import Card from "./Card";
import { useToast } from "./Toast";

// Fictional messages and numbers only.
const SAMPLES = [
  { key: "sim_sample_booking", phone: "+254712345678", text: "Habari, nataka kuona daktari wa sukari Jumanne asubuhi, ni Wanjiru 0712 345 678" },
  { key: "sim_sample_danger", phone: "+254700000201", text: "Mama yangu ana maumivu ya kifua na siwezi kupumua vizuri" },
  { key: "sim_sample_negated", phone: "+254700000202", text: "Sina maumivu ya kifua, nataka tu kliniki ya presha wiki ijayo" },
] as const;

export default function SimulateSms() {
  const { t } = useT();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [phone, setPhone] = useState("+254700000200");
  const [text, setText] = useState("");

  const send = useMutation({
    mutationFn: () => api.simulateSms(phone.trim(), text.trim()),
    onSuccess: () => {
      toast(t("sim_sent"));
      setText("");
      void queryClient.invalidateQueries({ queryKey: ["requests"] });
    },
    onError: () => toast(t("sim_failed"), "error"),
  });

  if (!open) return <Button variant="secondary" className="ml-auto" onClick={() => setOpen(true)}>{t("sim_open")}</Button>;

  return (
    <Card className="basis-full space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">{t("sim_title")}</h2>
        <button type="button" className="text-small text-ink-muted underline" onClick={() => setOpen(false)}>{t("close")}</button>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-small text-ink-muted">{t("sim_samples")}:</span>
        {SAMPLES.map((s) => (
          <button key={s.key} type="button" className="rounded-md border border-line px-3 py-1 text-small hover:bg-brand-tint"
            onClick={() => { setPhone(s.phone); setText(s.text); }}>
            {t(s.key)}
          </button>
        ))}
      </div>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); if (text.trim()) send.mutate(); }}>
        <label className="block">
          <span className="text-small font-medium text-ink-muted">{t("sim_from")}</span>
          <input value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="tel" maxLength={16}
            className="mt-1 block min-h-11 w-56 rounded-md border border-line-strong px-3 font-mono" />
        </label>
        <label className="block">
          <span className="text-small font-medium text-ink-muted">{t("sim_text")}</span>
          <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} maxLength={480}
            className="mt-1 block w-full rounded-md border border-line px-3 py-2" />
        </label>
        <Button type="submit" disabled={!text.trim() || send.isPending}>{t("sim_send")}</Button>
      </form>
    </Card>
  );
}
