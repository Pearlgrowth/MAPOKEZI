import type { HTMLAttributes } from "react";

// Flat white panel with a thin border. No shadow, no gradient.
export default function Card({ className = "", ...rest }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`rounded-md border border-line bg-surface p-4 ${className}`} {...rest} />;
}
