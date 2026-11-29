import { useId } from "react";
import { useT } from "../i18n";

interface Props {
  label: string;
  value: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  /** "check" = low confidence or missing: amber background and the reason beside it. */
  state?: "ok" | "check" | "none";
  reason?: string;
  type?: "text" | "tel" | "date";
  /** Renders a dropdown instead of a text box. */
  options?: { value: string; label: string }[];
  placeholder?: string;
  readOnly?: boolean;
  className?: string;
}

// One labelled, editable field with an OK / CHECK marker (README 7.3).
export default function Field({ label, value, onChange, onBlur, state = "none", reason, type = "text", options, placeholder, readOnly, className = "" }: Props) {
  const { t } = useT();
  const id = useId();
  const noteId = `${id}-note`;
  const needsCheck = state === "check";
  const control = {
    id,
    value,
    onBlur,
    disabled: readOnly,
    "aria-describedby": state !== "none" ? noteId : undefined,
    "aria-invalid": needsCheck || undefined,
    className: "min-h-11 w-full rounded-md border border-line-strong bg-surface px-3 text-body transition-colors hover:border-ink-muted focus:border-brand focus:outline-none focus:ring-3 focus:ring-brand/20 disabled:bg-sunken disabled:text-ink-muted",
  };
  return (
    <div className={`grid grid-cols-[9rem_1fr_13rem] items-center gap-3 rounded-md px-3 py-2 ${needsCheck ? "bg-amber-tint ring-1 ring-amber/25" : ""} ${className}`}>
      <label htmlFor={id} className="text-small font-medium text-ink-muted">{label}</label>
      {options ? (
        <select {...control} onChange={(e) => onChange(e.target.value)}>
          {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      ) : (
        <input {...control} type={type} placeholder={placeholder} onChange={(e) => onChange(e.target.value)}
          inputMode={type === "tel" ? "tel" : undefined} />
      )}
      {state !== "none" && (
        <span id={noteId} className={`text-small font-semibold ${needsCheck ? "text-amber" : "text-ok"}`}>
          {needsCheck ? `${t("check").toUpperCase()}${reason ? ` · ${reason}` : ""}` : t("ok").toUpperCase()}
        </span>
      )}
    </div>
  );
}
