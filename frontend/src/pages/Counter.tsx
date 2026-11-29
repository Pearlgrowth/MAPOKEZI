// Counter screen (README 8.1 #4): a doctor or nurse runs one room with five buttons.
// Every call is a staff action: nothing is called automatically. Patients are shown by ticket code only.
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../api/client";
import { useQueueLive } from "../api/ws";
import type { Counter as Room, Ticket } from "../api/types";
import Button from "../components/Button";
import Card from "../components/Card";
import ConfirmDialog from "../components/ConfirmDialog";
import EmptyState from "../components/EmptyState";
import PriorityPill from "../components/PriorityPill";
import TicketStub from "../components/TicketStub";
import { useToast } from "../components/Toast";
import { useT, type LabelKey } from "../i18n";

// TODO(pearl): read from the backend once config/queue.yaml is exposed (max_recalls).
const MAX_RECALLS = 3;
const ROOM_KEY = "mapokezi.room"; // which room this PC sits in: a device setting, not patient data

type Action = "recall" | "skip" | "start" | "done";

export default function Counter() {
  const { t } = useT();
  const toast = useToast();
  const queryClient = useQueryClient();
  const [roomId, setRoomId] = useState<number | null>(() => Number(localStorage.getItem(ROOM_KEY)) || null);
  const [noShowOpen, setNoShowOpen] = useState(false);
  const [empty, setEmpty] = useState(false);

  const live = useQueueLive();
  const rooms = useQuery({ queryKey: ["counters"], queryFn: api.counters, staleTime: 5 * 60_000 });
  const room: Room | undefined = rooms.data?.find((r) => r.id === roomId);
  const lane = useQuery({
    queryKey: ["queue", room?.lane],
    queryFn: () => api.queue(room!.lane),
    enabled: !!room,
    refetchInterval: live.refetchInterval, // live over WebSocket, polling every 3 s if it is down
  });

  const current = lane.data?.find((x) => x.counter === room?.name && (x.status === "called" || x.status === "serving"));
  const waiting = (lane.data ?? []).filter((x) => x.status === "waiting").sort((a, b) => (a.position ?? 99) - (b.position ?? 99));
  const recalls = current?.recall_count ?? 0;

  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["queue"] });
  const onError = (e: unknown) => {
    toast(e instanceof ApiError && e.status === 409 ? t("counter_conflict") : t("action_failed"), "error");
    refresh();
  };

  const callNext = useMutation({
    mutationFn: () => api.callNext(room!.id),
    onSuccess: (tk) => { setEmpty(tk === null); refresh(); },
    onError,
  });
  const act = useMutation({
    mutationFn: ({ id, action }: { id: number; action: Action }) => api.ticketAction(id, action),
    onSuccess: (tk) => {
      if (tk.status === "no_show") toast(t("noshow_toast", { code: tk.display_code }));
      setNoShowOpen(false);
      refresh();
    },
    onError: (e) => { setNoShowOpen(false); onError(e); },
  });
  const busy = callNext.isPending || act.isPending;

  const can = {
    callNext: !!room && !current && !busy,
    recall: current?.status === "called" && !busy,
    skip: current?.status === "called" && !busy,
    start: current?.status === "called" && !busy,
    done: current?.status === "serving" && !busy,
  };

  const nextStep = !current ? "callNext" : current.status === "called" ? "start" : "done";

  const recall = () => {
    if (!current) return;
    // The next recall would be over the limit: ask before it turns into a no-show.
    if (recalls >= MAX_RECALLS) setNoShowOpen(true);
    else act.mutate({ id: current.id, action: "recall" });
  };
  const run = (action: Action) => current && act.mutate({ id: current.id, action });

  // Shortcuts: N R S Enter D. Ignored while typing in a field or when a dialog is open.
  // Enter on a focused button/link is left to the browser (it clicks it), so it never fires twice.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (e.ctrlKey || e.altKey || e.metaKey || e.repeat || el.closest("input, select, textarea, dialog")) return;
      const k = e.key.toLowerCase();
      if (k === "enter" && el.closest("button, a")) return;
      if (k === "n" && can.callNext) callNext.mutate();
      else if (k === "r" && can.recall) recall();
      else if (k === "s" && can.skip) run("skip");
      else if (k === "enter" && can.start) run("start");
      else if (k === "d" && can.done) run("done");
      else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const chooseRoom = (id: number) => { setRoomId(id); setEmpty(false); localStorage.setItem(ROOM_KEY, String(id)); };

  return (
    <div className="max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="text-title font-bold">{room ? `${room.name} · ${t(`clinic_${room.lane}` as LabelKey)}` : t("counter_title")}</h1>
        <label className="ml-auto flex items-center gap-2">
          <span className="text-small font-medium text-ink-muted">{t("counter_room")}</span>
          <select value={roomId ?? ""} onChange={(e) => chooseRoom(Number(e.target.value))}
            className="min-h-11 rounded-md border border-line-strong bg-surface px-3 font-medium">
            <option value="" disabled>{t("opt_choose")}</option>
            {rooms.data?.map((r) => (
              <option key={r.id} value={r.id} disabled={!r.is_open}>
                {r.name} · {t(`clinic_${r.lane}` as LabelKey)}{r.is_open ? "" : ` (${t("counter_closed")})`}
              </option>
            ))}
          </select>
        </label>
      </div>

      {!room ? (
        <EmptyState message={t("counter_pick")} action={
          <div className="mt-2 flex flex-wrap justify-center gap-3">
            {rooms.data?.filter((r) => r.is_open).map((r) => (
              <button key={r.id} type="button" onClick={() => chooseRoom(r.id)}
                className="min-h-14 rounded-lg border border-line-strong bg-surface px-5 text-left text-ink shadow-panel transition-colors hover:border-brand hover:bg-brand-tint">
                <div className="font-semibold">{r.name}</div>
                <div className="text-small text-ink-muted">{t(`clinic_${r.lane}` as LabelKey)}</div>
              </button>
            ))}
          </div>
        } />
      ) : (
        <>
          {lane.isError && <p role="alert" className="text-red">{t("counter_load_failed")}</p>}
          <div className="grid gap-4 md:grid-cols-[1fr_18rem]">
            <div aria-live="polite" data-testid="current-ticket" className="flex flex-col gap-4">
              {current ? (
                <TicketStub tone="brand" size="lg" className="min-h-64"
                  label={t("counter_current")}
                  code={current.display_code}
                  footer={
                    <div className="flex w-full flex-wrap items-center gap-x-4 gap-y-1">
                      <span className="text-section font-semibold">{t(current.status === "serving" ? "counter_serving" : "counter_called")}</span>
                      <span className="text-on-brand-muted">{t(`counter_kind_${current.kind}` as LabelKey)}</span>
                      <PriorityPill priority={current.priority} />
                      {current.status === "called" && (
                        <span className={`ml-auto rounded-full px-2.5 py-0.5 text-small font-semibold ${recalls >= MAX_RECALLS ? "bg-red-tint text-red" : "bg-brand-dark text-white"}`}>
                          {t("counter_recalls", { n: recalls, max: MAX_RECALLS })}
                        </span>
                      )}
                    </div>
                  } />
              ) : (
                <div className="flex min-h-64 flex-col justify-center rounded-xl border-2 border-dashed border-line-strong bg-surface/60 px-7">
                  <div className="text-small font-medium text-ink-muted">{t("counter_current")}</div>
                  <p className="mt-2 text-section text-ink-muted">{empty ? t("counter_empty") : t("counter_none")}</p>
                </div>
              )}
            </div>

            <Card>
              <h2 className="mb-3 flex items-center justify-between font-bold">{t("counter_next_list")}<span className="rounded-full bg-sunken px-2.5 text-small font-semibold text-ink-muted tabular-nums">{waiting.length}</span></h2>
              {waiting.length === 0 ? <p className="text-ink-muted">{t("counter_empty")}</p> : (
                <ol className="divide-y divide-line" data-testid="next-list">
                  {waiting.slice(0, 8).map((x: Ticket) => (
                    <li key={x.id} className="flex items-center gap-3 py-2.5">
                      <span className="font-ticket text-section font-extrabold tabular-nums text-brand">{x.display_code}</span>
                      <PriorityPill priority={x.priority} />
                      <span className="text-small text-ink-muted">{t(`counter_kind_${x.kind}` as LabelKey)}</span>
                      {x.wait_estimate_minutes != null && <span className="ml-auto font-mono text-small text-ink-muted">~{x.wait_estimate_minutes} {t("minutes")}</span>}
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </div>

          <div className="flex flex-wrap gap-3 rounded-xl border border-line bg-surface p-3 shadow-panel">
            {/* The expected next step is the one brand button; the rest stay plain and fade when unavailable. */}
            {([
              ["callNext", "act_call_next", "N", () => callNext.mutate()],
              ["recall", "act_recall", "R", recall],
              ["skip", "act_skip", "S", () => run("skip")],
              ["start", "act_start", "⏎", () => run("start")],
              ["done", "act_done", "D", () => run("done")],
            ] as const).map(([key, label, sc, onClick]) => (
              <Button key={key} variant={key === nextStep ? "primary" : "secondary"} shortcut={sc} onClick={onClick}
                disabled={!can[key]} className="min-h-14 px-6 text-section disabled:opacity-40">
                {t(label)}
              </Button>
            ))}
          </div>
          <p className="-mt-3 text-small text-ink-muted">{t("shortcuts_hint")}</p>
        </>
      )}

      <ConfirmDialog open={noShowOpen} danger title={t("noshow_title")} confirmLabel={t("noshow_confirm")} busy={act.isPending}
        onCancel={() => setNoShowOpen(false)} onConfirm={() => current && act.mutate({ id: current.id, action: "recall" })}>
        <p>{t("noshow_body", { code: current?.display_code ?? "", max: MAX_RECALLS })}</p>
      </ConfirmDialog>
    </div>
  );
}
