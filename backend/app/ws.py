"""WebSocket hub for live queue updates (/ws/queue). Owner: Phidel."""
from fastapi import WebSocket, WebSocketDisconnect


class Hub:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, event: dict) -> None:
        # TODO(phidel): call this after every queue change (checkin, call-next, recall, ...).
        for ws in list(self.clients):
            try:
                await ws.send_json(event)
            except Exception:
                self.disconnect(ws)


hub = Hub()


async def queue_socket(ws: WebSocket) -> None:
    await hub.connect(ws)
    try:
        while True:
            await ws.receive_text()  # keepalive / ignore client messages
    except WebSocketDisconnect:
        hub.disconnect(ws)
