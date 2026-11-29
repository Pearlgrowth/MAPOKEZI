import type { HTMLAttributes } from "react";

// White panel: hairline border, barely-there shadow, no gradient.
export default function Card({ className = "", ...rest }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`rounded-lg border border-line bg-surface p-5 shadow-panel ${className}`} {...rest} />;
}
