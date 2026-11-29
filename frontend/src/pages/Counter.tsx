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
import Icon from "../components/Icon";
import PriorityPill from "../components/PriorityPill";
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
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-center gap-3 sm:gap-4">
        <h1 className="text-title font-semibold">{room ? `${room.name} · ${t(`clinic_${room.lane}` as LabelKey)}` : t("counter_title")}</h1>
        <label className="flex w-full items-center gap-2 sm:ml-auto sm:w-auto">
          <span className="shrink-0 text-small font-medium text-ink-muted">{t("counter_room")}</span>
          <select value={roomId ?? ""} onChange={(e) => chooseRoom(Number(e.target.value))}
            className="min-h-11 w-full rounded-md border border-line bg-surface px-3 sm:w-auto">
            <option value="" disabled>{t("opt_choose")}</option>
            {rooms.data?.map((r) => (
              <option key={r.id} value={r.id} disabled={!r.is_open}>
                {r.name} · {t(`clinic_${r.lane}` as LabelKey)}{r.is_open ? "" : ` (${t("counter_closed")})`}
              </option>
            ))}
          </select>
        </label>
      </div>

      {!room ? <EmptyState message={t("counter_pick")} /> : (
        <>
          {lane.isError && <p role="alert" className="text-red">{t("counter_load_failed")}</p>}
          <div className="grid gap-4 md:grid-cols-[1fr_18rem]">
            <Card className="space-y-3 border-t-4 border-t-petrol p-6" aria-live="polite" data-testid="current-ticket">
              <div className="flex items-center gap-2 text-small font-semibold uppercase tracking-wide text-ink-muted">
                <Icon name="bell" size={16} />{t("counter_current")}
              </div>
              {current ? (
                <>
                  <div className="flex flex-wrap items-center gap-4">
                    <span className="rounded-md bg-petrol-tint px-4 py-2.5 font-mono text-[3.5rem] leading-none font-bold text-petrol sm:px-5 sm:py-3 sm:text-[5rem]">{current.display_code}</span>
                    <PriorityPill priority={current.priority} />
                  </div>
                  <div className="text-section">
                    {t(current.status === "serving" ? "counter_serving" : "counter_called")} · {t(`counter_kind_${current.kind}` as LabelKey)}
                  </div>
                  {current.status === "called" && (
                    <div className={recalls >= MAX_RECALLS ? "font-semibold text-red" : "text-ink-muted"}>
                      {t("counter_recalls", { n: recalls, max: MAX_RECALLS })}
                    </div>
                  )}
                </>
              ) : (
                <p className="text-section text-ink-muted">{empty ? t("counter_empty") : t("counter_none")}</p>
              )}
            </Card>

            <Card>
              <h2 className="mb-2 font-semibold">{t("counter_next_list")}</h2>
              {waiting.length === 0 ? <p className="text-ink-muted">{t("counter_empty")}</p> : (
                <ol className="divide-y divide-line" data-testid="next-list">
                  {waiting.slice(0, 8).map((x: Ticket, i) => (
                    <li key={x.id} className="flex items-center gap-3 py-2">
                      <span aria-hidden className="grid size-6 shrink-0 place-items-center rounded-full bg-paper text-small font-semibold text-ink-muted">{i + 1}</span>
                      <span className="font-mono font-semibold">{x.display_code}</span>
                      <PriorityPill priority={x.priority} />
                      <span className="text-small text-ink-muted">{t(`counter_kind_${x.kind}` as LabelKey)}</span>
                      {x.wait_estimate_minutes != null && <span className="ml-auto font-mono text-small text-ink-muted">~{x.wait_estimate_minutes} {t("minutes")}</span>}
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </div>

          <div className="grid grid-cols-2 gap-2.5 sm:flex sm:flex-wrap sm:gap-3">
            {/* The expected next step is the one petrol button; the rest stay plain and fade when unavailable. */}
            {([
              ["callNext", "act_call_next", "N", () => callNext.mutate()],
              ["recall", "act_recall", "R", recall],
              ["skip", "act_skip", "S", () => run("skip")],
              ["start", "act_start", "⏎", () => run("start")],
              ["done", "act_done", "D", () => run("done")],
            ] as const).map(([key, label, sc, onClick]) => (
              <Button key={key} variant={key === nextStep ? "primary" : "secondary"} shortcut={sc} onClick={onClick}
                disabled={!can[key]} className="min-h-12 px-4 text-body disabled:opacity-40 sm:min-h-14 sm:px-6 sm:text-section">
                {t(label)}
              </Button>
            ))}
          </div>
          <p className="hidden text-small text-ink-muted sm:block">{t("shortcuts_hint")}</p>
        </>
      )}

      <ConfirmDialog open={noShowOpen} danger title={t("noshow_title")} confirmLabel={t("noshow_confirm")} busy={act.isPending}
        onCancel={() => setNoShowOpen(false)} onConfirm={() => current && act.mutate({ id: current.id, action: "recall" })}>
        <p>{t("noshow_body", { code: current?.display_code ?? "", max: MAX_RECALLS })}</p>
      </ConfirmDialog>
    </div>
  );
}
