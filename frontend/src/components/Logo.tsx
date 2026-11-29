// Seva Desk brand mark: a reception figure in the two brand colours (teal tile, gold figure).
// Used in the header and on the login screen. Wordmark stays one ink colour on purpose.
export default function Logo({ size = 36, wordmark = true }: { size?: number; wordmark?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label="Seva Desk" className="shrink-0">
        <rect width="40" height="40" rx="10" fill="var(--color-petrol)" />
        <circle cx="20" cy="15" r="5.2" fill="var(--color-accent)" />
        <path d="M10 31a10 10 0 0 1 20 0" fill="none" stroke="var(--color-accent)" strokeWidth="3.2" strokeLinecap="round" />
      </svg>
      {wordmark && <span className="text-[1.15rem] font-semibold leading-none tracking-tight text-ink">Seva Desk</span>}
    </span>
  );
}
