import type { HTMLAttributes } from "react";

// White panel with a thin border and a soft shadow. No gradient.
export default function Card({ className = "", ...rest }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`rounded-md border border-line bg-surface p-4 shadow-card ${className}`} {...rest} />;
}
