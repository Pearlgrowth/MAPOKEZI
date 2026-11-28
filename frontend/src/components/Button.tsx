import { forwardRef, type ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger";

const variants: Record<Variant, string> = {
  primary: "bg-petrol text-white hover:bg-petrol-dark disabled:bg-ink-muted/40",
  secondary: "border border-line bg-surface text-ink hover:bg-petrol-tint disabled:text-ink-muted",
  danger: "border border-red bg-surface text-red hover:bg-red-tint disabled:border-line disabled:text-ink-muted",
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
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 font-medium transition-colors disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...rest}
    >
      {children}
      {shortcut && <kbd className="rounded border border-current/30 px-1.5 font-mono text-small opacity-70">{shortcut}</kbd>}
    </button>
  );
});

export default Button;
