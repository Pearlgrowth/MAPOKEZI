import { useEffect, useId, useRef, type ReactNode } from "react";
import Button from "./Button";
import { useT } from "../i18n";

interface Props {
  open: boolean;
  title: string;
  /** Summary of exactly what will happen, e.g. patient, clinic and slot. */
  children: ReactNode;
  confirmLabel?: string;
  danger?: boolean;
  busy?: boolean;
  /** Keep Confirm disabled until the dialog's own form is complete (e.g. a decline reason). */
  confirmDisabled?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

// The "staff decide" step: nothing is booked, called off or sent until a person presses Confirm here.
// Native <dialog>: focus is trapped, Esc cancels, no library needed.
export default function ConfirmDialog({ open, title, children, confirmLabel, danger, busy, confirmDisabled, onConfirm, onCancel }: Props) {
  const { t } = useT();
  const titleId = useId(); // unique per dialog: two dialogs on one page must not share a title id
  const ref = useRef<HTMLDialogElement>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      d.showModal();
      // Danger actions start on Cancel, so a stray Enter can't trigger them.
      (danger ? cancelRef : confirmRef).current?.focus();
    }
    if (!open && d.open) d.close();
  }, [open, danger]);

  return (
    <dialog
      ref={ref}
      onCancel={(e) => { e.preventDefault(); onCancel(); }}
      className="m-auto w-full max-w-md rounded-lg border border-line bg-surface p-0 text-ink shadow-lift backdrop:bg-ink/45 backdrop:backdrop-blur-[2px]"
      aria-labelledby={titleId}
    >
      <div className="space-y-4 p-6">
        <h2 id={titleId} className="text-section font-semibold">{title}</h2>
        <div className="text-body">{children}</div>
        <div className="-mx-6 -mb-6 mt-2 flex justify-end gap-3 rounded-b-lg border-t border-line bg-sunken px-6 py-4">
          <Button ref={cancelRef} variant="secondary" onClick={onCancel} disabled={busy}>{t("cancel")}</Button>
          <Button variant={danger ? "danger" : "primary"} onClick={onConfirm} disabled={busy || confirmDisabled} ref={confirmRef}>
            {confirmLabel ?? t("confirm")}
          </Button>
        </div>
      </div>
    </dialog>
  );
}
