// Phase 2 check: every building block in every state. Only routed in dev builds (see App.tsx).
import { useState } from "react";
import Button from "../components/Button";
import Card from "../components/Card";
import ConfirmDialog from "../components/ConfirmDialog";
import EmptyState from "../components/EmptyState";
import Field from "../components/Field";
import LangToggle from "../components/LangToggle";
import PriorityPill from "../components/PriorityPill";
import StatusTag from "../components/StatusTag";
import TimerBadge from "../components/TimerBadge";
import { useToast } from "../components/Toast";

const Section = ({ title, children }: { title: string; children: React.ReactNode }) => (
  <Card className="space-y-3">
    <h2 className="text-section font-semibold">{title}</h2>
    <div className="flex flex-wrap items-center gap-3">{children}</div>
  </Card>
);

export default function ComponentsPreview() {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("Wanjiru");
  const [phone, setPhone] = useState("+254 712 345 678");
  const [notes, setNotes] = useState("");
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <h1 className="text-title font-semibold">Building blocks</h1>
      <Section title="LangToggle"><LangToggle /></Section>
      <Section title="Button">
        <Button>Primary</Button>
        <Button variant="secondary">Secondary</Button>
        <Button variant="danger">Decline</Button>
        <Button shortcut="N">Call next</Button>
        <Button disabled>Disabled</Button>
      </Section>
      <Section title="PriorityPill">
        <PriorityPill priority="urgent" /><PriorityPill priority="check" /><PriorityPill priority="priority" />
        <span className="text-small text-ink-muted">(normal renders nothing)</span>
      </Section>
      <Section title="TimerBadge">
        <TimerBadge minutes={12} colour="green" /><TimerBadge minutes={74} colour="amber" /><TimerBadge minutes={131} colour="red" />
      </Section>
      <Section title="StatusTag">
        <StatusTag status="drafted" /><StatusTag status="needs_manual" /><StatusTag status="confirmed" /><StatusTag status="waiting" />
      </Section>
      <Card className="space-y-1">
        <h2 className="text-section font-semibold">Field</h2>
        <Field label="Name" value={name} onChange={setName} state="check" reason="surname missing" />
        <Field label="Phone" value={phone} onChange={setPhone} state="ok" />
        <Field label="Notes" value={notes} onChange={setNotes} placeholder="Optional" />
      </Card>
      <Section title="EmptyState">
        <div className="w-full"><EmptyState message="No requests waiting." action={<Button variant="secondary">Simulate SMS</Button>} /></div>
      </Section>
      <Section title="Toast + ConfirmDialog">
        <Button variant="secondary" onClick={() => toast("Booked: Tue 09:00, Diabetes clinic. SMS sent")}>Show toast</Button>
        <Button variant="secondary" onClick={() => toast("Slot already taken. Pick another.", "error")}>Show error toast</Button>
        <Button onClick={() => setOpen(true)}>Open confirm</Button>
      </Section>
      <ConfirmDialog
        open={open}
        title="Book this slot?"
        confirmLabel="Confirm and send SMS"
        onCancel={() => setOpen(false)}
        onConfirm={() => { setOpen(false); toast("Booked (preview only)"); }}
      >
        <p>{name} · Diabetes clinic · Tue 1 Dec, 09:00</p>
      </ConfirmDialog>
    </div>
  );
}
