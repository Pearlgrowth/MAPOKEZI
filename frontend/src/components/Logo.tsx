// Seva Desk brand mark: a reception figure in the two brand colours (teal tile, gold figure).
// Used in the header, on the login screen and on the TV board. `tone="light"` is for dark backgrounds.
export default function Logo({ size = 36, wordmark = true, tone = "dark", className = "" }: { size?: number; wordmark?: boolean; tone?: "dark" | "light"; className?: string }) {
  const light = tone === "light";
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label="Seva Desk" className="shrink-0">
        <rect width="40" height="40" rx="10" fill="var(--color-petrol)" />
        {light && <rect x="0.75" y="0.75" width="38.5" height="38.5" rx="9.25" fill="none" stroke="rgb(255 255 255 / 0.18)" strokeWidth="1.5" />}
        <circle cx="20" cy="15" r="5.2" fill={light ? "var(--color-board-code)" : "var(--color-accent)"} />
        <path d="M10 31a10 10 0 0 1 20 0" fill="none" stroke={light ? "var(--color-board-code)" : "var(--color-accent)"} strokeWidth="3.2" strokeLinecap="round" />
      </svg>
      {wordmark && (
        <span className={`text-[1.15rem] font-semibold leading-none tracking-tight ${light ? "text-white" : "text-ink"}`} aria-hidden>
          Seva Desk
        </span>
      )}
    </span>
  );
}
