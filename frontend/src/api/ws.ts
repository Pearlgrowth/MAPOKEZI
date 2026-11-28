// Live queue updates. Owner: Pearl. Fallback per README 29: poll every 3 s if WS fails.
export function connectQueue(onEvent: (e: unknown) => void): () => void {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}/ws/queue`);
  ws.onmessage = (m) => onEvent(JSON.parse(m.data));
  // TODO(pearl): reconnect with backoff; on repeated failure switch to polling.
  return () => ws.close();
}
