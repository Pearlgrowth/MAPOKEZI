// Ticket codes only - never names. TODO(pearl): chime + speech (EN/SW) on change.
export default function NowServing({ code, counter }: { code: string; counter: string }) {
  return (
    <div className="rounded-xl bg-white/10 p-8 text-center">
      <div className="text-2xl uppercase tracking-wide">Now serving / Sasa ni zamu ya</div>
      <div className="text-8xl font-bold">{code}</div>
      <div className="text-4xl">{counter}</div>
    </div>
  );
}
