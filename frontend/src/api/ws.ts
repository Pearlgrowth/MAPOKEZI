// Live queue updates over /ws/queue. Owner: Pearl.
// Any message just means "the queue changed": screens then refetch their own data, so nothing
// shown on screen ever comes from the socket itself.
// Reconnects with backoff (1, 2, 4 … 30 s). After 3 failures in a row the state is "polling" and
// callers poll every 3 s (README 29) while reconnect attempts carry on in the background.
import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

export type LiveState = "connecting" | "live" | "polling";

const FAILS_BEFORE_POLLING = 3;
const MAX_BACKOFF_MS = 30_000;

export function connectQueue(onChange: () => void, onState: (s: LiveState) => void): () => void {
  let ws: WebSocket | null = null;
  let fails = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let stopped = false;

  const open = () => {
    if (stopped) return;
    if (fails < FAILS_BEFORE_POLLING) onState("connecting");
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws/queue`);
    ws.onopen = () => { fails = 0; onState("live"); onChange(); }; // refetch: we may have missed events
    ws.onmessage = () => onChange();
    ws.onclose = () => {
      if (stopped) return;
      fails++;
      if (fails >= FAILS_BEFORE_POLLING) onState("polling");
      timer = setTimeout(open, Math.min(MAX_BACKOFF_MS, 1000 * 2 ** (fails - 1)));
    };
  };

  open();
  return () => { stopped = true; clearTimeout(timer); ws?.close(); };
}

/** Subscribe a screen to live queue changes. Returns the state and the refetch interval to use. */
export function useQueueLive() {
  const queryClient = useQueryClient();
  const [state, setState] = useState<LiveState>("connecting");
  useEffect(() => connectQueue(() => {
    void queryClient.invalidateQueries({ queryKey: ["display"] });
    void queryClient.invalidateQueries({ queryKey: ["queue"] });
  }, setState), [queryClient]);
  // Live: a slow safety refetch. Otherwise: poll every 3 s.
  return { state, refetchInterval: state === "live" ? 30_000 : 3_000 };
}
