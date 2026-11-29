import { forwardRef, type ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger";

const variants: Record<Variant, string> = {
  primary: "bg-brand text-white shadow-[inset_0_-2px_0_rgb(0_0_0/0.18)] hover:bg-brand-dark active:translate-y-px disabled:bg-ink-muted/40 disabled:shadow-none",
  secondary: "border border-line-strong bg-surface text-ink hover:border-brand hover:text-brand active:translate-y-px disabled:border-line disabled:text-ink-muted",
  danger: "border border-red bg-surface text-red hover:bg-red-tint active:translate-y-px disabled:border-line disabled:text-ink-muted",
};

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  /** Keyboard shortcut shown on the button, e.g. "N". The page wires the actual key. */
  shortcut?: string;
}

const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { variant = "primary", shortcut, className = "", type = "button", children, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 font-semibold transition-[background-color,border-color,color,transform] disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...rest}
    >
      {children}
      {shortcut && <kbd className="rounded-[4px] border border-current/30 px-1.5 font-mono text-small font-medium opacity-75">{shortcut}</kbd>}
    </button>
  );
});

export default Button;
