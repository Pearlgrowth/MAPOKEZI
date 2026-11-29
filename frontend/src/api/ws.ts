// Live queue updates. Owner: Pearl. Fallback per README 29: poll every 3 s if WS fails.
export function connectQueue(onEvent: (e: unknown) => void): () => void {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  let ws: WebSocket | null = null; let timer = 0; let stopped = false; let delay = 1000;
  const connect = () => {
    if (stopped) return;
    try {
      ws = new WebSocket(`${proto}://${location.host}/ws/queue`);
      ws.onopen = () => { delay = 1000; };
      ws.onmessage = (m) => { try { onEvent(JSON.parse(m.data)); } catch { /* ignore malformed broadcast */ } };
      ws.onclose = () => { if (!stopped) { timer = window.setTimeout(connect, delay); delay = Math.min(delay * 2, 15000); } };
      ws.onerror = () => ws?.close();
    } catch { timer = window.setTimeout(connect, delay); delay = Math.min(delay * 2, 15000); }
  };
  connect();
  return () => { stopped = true; window.clearTimeout(timer); ws?.close(); };
}
